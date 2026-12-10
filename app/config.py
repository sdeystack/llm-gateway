import os

from app.providers import MockProvider, OpenAICompatibleProvider


def _parse_api_keys(raw):
    keys = {}
    for pair in raw.split(","):
        pair = pair.strip()
        if not pair:
            continue
        team, _, key = pair.partition(":")
        keys[key.strip()] = team.strip()
    return keys


def _parse_budgets(raw):
    budgets = {}
    for pair in raw.split(","):
        pair = pair.strip()
        if not pair:
            continue
        team, _, amount = pair.partition(":")
        budgets[team.strip()] = int(amount)
    return budgets


# "team:key,team:key" — demo default so the tool runs out of the box.
API_KEYS = _parse_api_keys(os.getenv("GATEWAY_API_KEYS", "demo:demo-key"))

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

RATE_LIMIT_CAPACITY = float(os.getenv("RATE_LIMIT_CAPACITY", "5"))
RATE_LIMIT_REFILL_PER_SECOND = float(
    os.getenv("RATE_LIMIT_REFILL_PER_SECOND", "1")
)

# Provider fallback chain, tried left to right.
PROVIDER_CHAIN = [
    name.strip()
    for name in os.getenv("PROVIDER_CHAIN", "mock-primary,mock-backup").split(",")
    if name.strip()
]
# Demo/testing switch: mock providers named here always fail,
# so fallback can be seen without a real outage.
MOCK_FAILING_PROVIDERS = {
    name.strip()
    for name in os.getenv("MOCK_FAILING_PROVIDERS", "").split(",")
    if name.strip()
}
OPENAI_COMPATIBLE_BASE_URL = os.getenv("OPENAI_COMPATIBLE_BASE_URL", "")
OPENAI_COMPATIBLE_API_KEY = os.getenv("OPENAI_COMPATIBLE_API_KEY", "")
OPENAI_COMPATIBLE_MODEL = os.getenv("OPENAI_COMPATIBLE_MODEL", "")

# Per-team token budgets: "team:tokens,team:tokens".
TEAM_BUDGETS = _parse_budgets(os.getenv("TEAM_BUDGETS", "demo:100000"))
DEFAULT_TEAM_BUDGET_TOKENS = int(
    os.getenv("DEFAULT_TEAM_BUDGET_TOKENS", "100000")
)


def build_providers():
    providers = []
    for name in PROVIDER_CHAIN:
        if name.startswith("mock"):
            providers.append(
                MockProvider(name, fail=name in MOCK_FAILING_PROVIDERS)
            )
        elif name == "openai-compatible":
            if not OPENAI_COMPATIBLE_BASE_URL:
                raise ValueError(
                    "OPENAI_COMPATIBLE_BASE_URL must be set when "
                    "'openai-compatible' is in PROVIDER_CHAIN"
                )
            providers.append(
                OpenAICompatibleProvider(
                    name,
                    OPENAI_COMPATIBLE_BASE_URL,
                    api_key=OPENAI_COMPATIBLE_API_KEY,
                    model=OPENAI_COMPATIBLE_MODEL,
                )
            )
        else:
            raise ValueError(f"unknown provider in PROVIDER_CHAIN: {name}")
    return providers