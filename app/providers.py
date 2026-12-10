def mock_completion(messages):
    last_user = ""
    for message in messages:
        if message["role"] == "user":
            last_user = message["content"]

    text = f"mock response: {last_user}"
    prompt_tokens = sum(len(m["content"].split()) for m in messages)
    completion_tokens = len(text.split())

    return {
        "text": text,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
    }