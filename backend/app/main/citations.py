def format_citations(source_docs):
    citations = []
    seen_chunks = set()

    for doc in source_docs:
        source_type = doc.metadata.get('source_type', 'pdf')

        if source_type == 'url':
            chunk_key = (doc.metadata.get('url', ''), doc.metadata.get('chunk_id', 'N/A'))
        else:
            chunk_key = (doc.metadata.get('page', 'N/A'), doc.metadata.get('chunk_id', 'N/A'))

        if chunk_key not in seen_chunks:
            citation = {
                'chunk_id': doc.metadata.get('chunk_id', 'N/A'),
                'text': doc.page_content[:200] + '...' if len(doc.page_content) > 200 else doc.page_content,
                'source': doc.metadata.get('source', 'Unknown'),
                'source_type': source_type
            }

            if source_type == 'url':
                citation['url'] = doc.metadata.get('url', 'Unknown')
                citation['title'] = doc.metadata.get('title', 'Untitled')
                citation['page'] = None
            else:
                citation['page'] = doc.metadata.get('page', 'N/A')
                citation['url'] = None
                citation['title'] = None

            citations.append(citation)
            seen_chunks.add(chunk_key)

    return citations
