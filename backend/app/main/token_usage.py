UNAVAILABLE_USAGE = {
    "prompt_tokens": None,
    "completion_tokens": None,
    "total_tokens": None,
    "embedding_tokens": None,
}


def unavailable_usage():
    return dict(UNAVAILABLE_USAGE)


def _coerce_token(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return None


def _mapping(usage):
    if usage is None:
        return None
    if isinstance(usage, dict):
        return usage
    if hasattr(usage, "model_dump"):
        dumped = usage.model_dump()
        if isinstance(dumped, dict):
            return dumped
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "total_tokens": getattr(usage, "total_tokens", None),
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "embedding_tokens": getattr(usage, "embedding_tokens", None),
        "successful_requests": getattr(usage, "successful_requests", None),
    }


def _callback_reports_no_requests(usage):
    return getattr(usage, "successful_requests", None) == 0


def parse_token_usage(usage):
    empty = unavailable_usage()
    if usage is None or _callback_reports_no_requests(usage):
        return empty
    raw = _mapping(usage)
    if not raw:
        return empty

    prompt = _coerce_token(raw.get("prompt_tokens", raw.get("input_tokens")))
    completion = _coerce_token(raw.get("completion_tokens", raw.get("output_tokens")))
    total = _coerce_token(raw.get("total_tokens"))
    embedding = _coerce_token(raw.get("embedding_tokens"))

    if total is None and prompt is not None and completion is not None:
        total = prompt + completion

    if prompt is None and completion is None and total is None and embedding is None:
        return empty

    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
        "embedding_tokens": embedding,
    }


def usage_from_message(message):
    if message is None:
        return unavailable_usage()

    usage_metadata = getattr(message, "usage_metadata", None)
    parsed = parse_token_usage(usage_metadata)
    if parsed["prompt_tokens"] is not None or parsed["total_tokens"] is not None:
        return parsed

    response_metadata = getattr(message, "response_metadata", None) or {}
    if isinstance(response_metadata, dict):
        return parse_token_usage(
            response_metadata.get("token_usage") or response_metadata.get("usage")
        )
    return unavailable_usage()
