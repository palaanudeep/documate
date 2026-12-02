from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.callbacks import get_openai_callback
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage, HumanMessage
import traceback
import time
import uuid
import json
import logging

from app.main.citations import format_citations
from app.main.token_usage import parse_token_usage

logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'
)
logger = logging.getLogger(__name__)

RAG_CHAIN = None
RETRIEVER = None
CHAT_MODEL_NAME = "gpt-3.5-turbo-0125"
_chat_model = None


def get_chat_model():
    global _chat_model
    if _chat_model is None:
        _chat_model = ChatOpenAI(
            model_name=CHAT_MODEL_NAME,
            temperature=0,
            stream_usage=True,
        )
    return _chat_model

def initialize_qa_rag_chain(docs):
    global RAG_CHAIN, RETRIEVER

    RETRIEVER, embedding_tokens = create_doc_retriever(docs)
    qa_system_prompt = """You are an assistant for question-answering tasks. \
Use the following pieces of retrieved context to answer the question. \
If you don't know the answer, just say that you don't know. \
Use three sentences maximum and keep the answer concise.\

{context}"""
    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", qa_system_prompt),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{question}"),
        ]
    )
    def get_contextualized_question(input: dict):
        if input.get("chat_history"):
            return create_contextualized_q_chain()
        else:
            return input["question"]
        
    def format_docs(rdocs):
        return "\n\n".join(rdoc.page_content for rdoc in rdocs)
    
    RAG_CHAIN = (
        RunnablePassthrough.assign(
            context=get_contextualized_question | RETRIEVER | format_docs,
            source_documents=get_contextualized_question | RETRIEVER
        )
        | qa_prompt
        | get_chat_model()
        | StrOutputParser()
    )
    return embedding_tokens

def create_doc_retriever(docs):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000, 
        chunk_overlap=200, 
        add_start_index=True,
        separators=["\n\n", "\n", " ", ""]
    )
    splits = text_splitter.split_documents(docs)
    
    for idx, split in enumerate(splits):
        split.metadata['chunk_id'] = idx

    embedding_tokens = None
    with get_openai_callback() as cb:
        vectorstore = Chroma.from_documents(
            documents=splits, 
            embedding=OpenAIEmbeddings(model="text-embedding-3-small")
        )
        embedding_usage = parse_token_usage(cb)
        embedding_tokens = embedding_usage.get("total_tokens")
        if embedding_tokens is None:
            embedding_tokens = embedding_usage.get("prompt_tokens")
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
    return retriever, embedding_tokens

def create_contextualized_q_chain():
    contextualize_q_system_prompt = """Given a chat history and the latest user question \
which might reference context in the chat history, formulate a standalone question \
which can be understood without the chat history. Do NOT answer the question, \
just reformulate it if needed and otherwise return it as is."""

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{question}"),
        ]
    )
    contextualize_q_chain = contextualize_q_prompt | get_chat_model() | StrOutputParser()
    return contextualize_q_chain

def create_rag_input_dict(question, chat_history):
    chat_history = [HumanMessage(content=msg_obj['message']) if len(msg_obj['user'])>0 else AIMessage(content=msg_obj['message']) for msg_obj in chat_history]
    rag_input_dict = {
        "question": question,
        "chat_history": chat_history,
    }
    return rag_input_dict



def log_request_trace(request_id, question, answer, citations, token_usage, latency_ms, retrieval_count, model=None):
    trace = {
        "request_id": request_id,
        "timestamp": time.time(),
        "question": question,
        "answer": answer,
        "citations": citations,
        "token_usage": token_usage,
        "latency_ms": latency_ms,
        "retrieval_count": retrieval_count,
        "model": model or CHAT_MODEL_NAME
    }
    logger.info(json.dumps(trace))
    return trace


def extract_and_load_document(file):
    return extract_and_load_source(file, source_type='file')


def extract_and_load_source(source, source_type='file'):
    request_id = str(uuid.uuid4())
    start_time = time.time()
    
    try:
        from app.main.utils import extract_lcdocs_from_source
        
        docs = list(extract_lcdocs_from_source(source, source_type))
        if not docs:
            raise ValueError(f"Failed to extract documents from {source_type}")
            
        embedding_tokens = initialize_qa_rag_chain(docs)
        
        question = 'Provide a detailed summary of the document'
        rag_input = create_rag_input_dict(question, [])
        
        with get_openai_callback() as cb:
            retrieved_docs = RETRIEVER.invoke(question)
            result = RAG_CHAIN.invoke(rag_input)
            token_usage = parse_token_usage(cb)

        token_usage["embedding_tokens"] = embedding_tokens
        
        latency_ms = (time.time() - start_time) * 1000
        citations = format_citations(retrieved_docs)
        
        log_request_trace(
            request_id=request_id,
            question=question,
            answer=result,
            citations=citations,
            token_usage=token_usage,
            latency_ms=latency_ms,
            retrieval_count=len(retrieved_docs),
            model=CHAT_MODEL_NAME
        )
        
        return {
            'answer': result,
            'citations': citations,
            'request_id': request_id,
            'latency_ms': latency_ms,
            'token_usage': token_usage
        }
        
    except Exception as e:
        logger.error(f"Request {request_id} failed: {str(e)}")
        logger.error(traceback.format_exc())
        raise e

def get_answer_from_rag(question, chat_history):
    request_id = str(uuid.uuid4())
    start_time = time.time()
    
    try:
        rag_input_dict = create_rag_input_dict(question, chat_history)

        with get_openai_callback() as cb:
            retrieved_docs = RETRIEVER.invoke(question)
            result = RAG_CHAIN.invoke(rag_input_dict)
            token_usage = parse_token_usage(cb)
        
        latency_ms = (time.time() - start_time) * 1000
        citations = format_citations(retrieved_docs)
        
        log_request_trace(
            request_id=request_id,
            question=question,
            answer=result,
            citations=citations,
            token_usage=token_usage,
            latency_ms=latency_ms,
            retrieval_count=len(retrieved_docs),
            model=CHAT_MODEL_NAME
        )
        
        return {
            'answer': result,
            'citations': citations,
            'request_id': request_id,
            'latency_ms': latency_ms,
            'token_usage': token_usage
        }
        
    except Exception as e:
        logger.error(f"Request {request_id} failed: {str(e)}")
        logger.error(traceback.format_exc())
        raise e

def get_answer_from_rag_stream(question, chat_history):
    request_id = str(uuid.uuid4())
    start_time = time.time()
    
    try:
        rag_input_dict = create_rag_input_dict(question, chat_history)

        with get_openai_callback() as cb:
            retrieved_docs = RETRIEVER.invoke(question)
            citations = format_citations(retrieved_docs)

            yield json.dumps({
                'type': 'citations',
                'data': citations,
                'request_id': request_id
            }) + '\n'

            full_answer = ""
            for chunk in RAG_CHAIN.stream(rag_input_dict):
                if chunk:
                    full_answer += chunk
                    yield json.dumps({
                        'type': 'token',
                        'data': chunk
                    }) + '\n'

            token_usage = parse_token_usage(cb)

        latency_ms = (time.time() - start_time) * 1000
        
        log_request_trace(
            request_id=request_id,
            question=question,
            answer=full_answer,
            citations=citations,
            token_usage=token_usage,
            latency_ms=latency_ms,
            retrieval_count=len(retrieved_docs),
            model=CHAT_MODEL_NAME
        )
        
        yield json.dumps({
            'type': 'metrics',
            'data': {
                'latency_ms': latency_ms,
                'token_usage': token_usage
            }
        }) + '\n'
        
    except Exception as e:
        logger.error(f"Stream request {request_id} failed: {str(e)}")
        logger.error(traceback.format_exc())
        yield json.dumps({
            'type': 'error',
            'data': str(e)
        }) + '\n'
