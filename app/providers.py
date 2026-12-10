import httpx


class ProviderError(Exception):
    """One provider failed; the router may try the next one."""


class MockProvider:
    def __init__(self, name, fail=False):
        self.name = name
        self.fail = fail

    def complete(self, messages, model=None):
        if self.fail:
            raise ProviderError(f"{self.name} is unavailable (mock failure)")
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"),
            "",
        )
        text = f"mock response: {last_user}"
        return {
            "text": text,
            "prompt_tokens": len(last_user.split()),
            "completion_tokens": len(text.split()),
        }


class OpenAICompatibleProvider:
    """Any endpoint speaking the OpenAI chat API: OpenAI, Ollama, others."""

    def __init__(self, name, base_url, api_key="", model=""):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def complete(self, messages, model=None):
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json={"model": model or self.model, "messages": messages},
                timeout=30,
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name} unreachable: {exc}") from exc
        if response.status_code >= 400:
            raise ProviderError(
                f"{self.name} returned HTTP {response.status_code}"
            )
        data = response.json()
        usage = data.get("usage", {})
        return {
            "text": data["choices"][0]["message"]["content"],
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        }


def route_completion(providers, messages, model=None):
    """Try providers in order; first success wins."""
    errors = []
    for attempt, provider in enumerate(providers, start=1):
        try:
            result = provider.complete(messages, model=model)
        except ProviderError as exc:
            errors.append(str(exc))
            continue
        return {**result, "provider": provider.name, "attempts": attempt}
    raise ProviderError("all providers failed: " + "; ".join(errors))


def mock_completion(messages):
    return MockProvider("mock").complete(messages)