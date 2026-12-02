from app.main.token_usage import parse_token_usage, usage_from_message, unavailable_usage


class FakeCallback:
    def __init__(self, prompt=0, completion=0, total=0, successful=0, embedding=None):
        self.prompt_tokens = prompt
        self.completion_tokens = completion
        self.total_tokens = total
        self.successful_requests = successful
        self.embedding_tokens = embedding


class FakeMessage:
    def __init__(self, usage_metadata=None, response_metadata=None):
        self.usage_metadata = usage_metadata
        self.response_metadata = response_metadata or {}


def test_missing_usage_is_null_not_an_estimate():
    usage = parse_token_usage(None)
    assert usage == unavailable_usage()
    assert usage["prompt_tokens"] is None
    assert usage["completion_tokens"] is None
    assert usage["total_tokens"] is None
    assert usage["embedding_tokens"] is None


def test_openai_usage_dict():
    usage = parse_token_usage({
        "prompt_tokens": 10,
        "completion_tokens": 3,
        "total_tokens": 13,
    })
    assert usage["prompt_tokens"] == 10
    assert usage["completion_tokens"] == 3
    assert usage["total_tokens"] == 13
    assert usage["embedding_tokens"] is None


def test_langchain_usage_metadata_keys():
    usage = parse_token_usage({
        "input_tokens": 8,
        "output_tokens": 2,
        "total_tokens": 10,
    })
    assert usage["prompt_tokens"] == 8
    assert usage["completion_tokens"] == 2
    assert usage["total_tokens"] == 10


def test_total_filled_from_parts_when_api_omits_total():
    usage = parse_token_usage({
        "prompt_tokens": 4,
        "completion_tokens": 6,
    })
    assert usage["total_tokens"] == 10


def test_zeroed_callback_is_unavailable():
    usage = parse_token_usage(FakeCallback())
    assert usage == unavailable_usage()


def test_callback_zero_tokens_after_a_request_are_zeros():
    usage = parse_token_usage(FakeCallback(prompt=0, completion=0, total=0, successful=1))
    assert usage["prompt_tokens"] == 0
    assert usage["completion_tokens"] == 0
    assert usage["total_tokens"] == 0


def test_callback_with_real_counts():
    usage = parse_token_usage(FakeCallback(prompt=12, completion=4, total=16, successful=1))
    assert usage["prompt_tokens"] == 12
    assert usage["completion_tokens"] == 4
    assert usage["total_tokens"] == 16


def test_usage_from_stubbed_llm_message():
    message = FakeMessage(
        usage_metadata={"input_tokens": 20, "output_tokens": 5, "total_tokens": 25},
        response_metadata={"model_name": "gpt-3.5-turbo-0125"},
    )
    usage = usage_from_message(message)
    assert usage["prompt_tokens"] == 20
    assert usage["completion_tokens"] == 5
    assert usage["total_tokens"] == 25


def test_usage_from_response_metadata_token_usage():
    message = FakeMessage(
        usage_metadata=None,
        response_metadata={
            "token_usage": {
                "prompt_tokens": 7,
                "completion_tokens": 1,
                "total_tokens": 8,
            }
        },
    )
    usage = usage_from_message(message)
    assert usage["prompt_tokens"] == 7
    assert usage["total_tokens"] == 8


def test_message_without_usage_is_null():
    usage = usage_from_message(FakeMessage())
    assert usage == unavailable_usage()
