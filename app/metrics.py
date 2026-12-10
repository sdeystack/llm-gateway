from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter(
    "llm_gateway_requests_total",
    "Chat completion requests by team, provider and status",
    ["team", "provider", "status"],
)
TOKENS = Counter(
    "llm_gateway_tokens_total",
    "Tokens consumed by team, provider and kind",
    ["team", "provider", "kind"],
)
FALLBACKS = Counter(
    "llm_gateway_fallbacks_total",
    "Requests served by a fallback provider after an earlier provider failed",
    ["provider"],
)
LATENCY = Histogram(
    "llm_gateway_request_latency_seconds",
    "Chat completion latency in seconds by provider",
    ["provider"],
)


def record_success(team, result, elapsed_seconds):
    provider = result["provider"]
    REQUESTS.labels(team=team, provider=provider, status="200").inc()
    TOKENS.labels(team=team, provider=provider, kind="prompt").inc(
        result["prompt_tokens"]
    )
    TOKENS.labels(team=team, provider=provider, kind="completion").inc(
        result["completion_tokens"]
    )
    if result["attempts"] > 1:
        FALLBACKS.labels(provider=provider).inc()
    LATENCY.labels(provider=provider).observe(elapsed_seconds)


def record_rejection(team, status):
    REQUESTS.labels(team=team, provider="none", status=str(status)).inc()


def metrics_payload():
    return generate_latest(), CONTENT_TYPE_LATEST