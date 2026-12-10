import os


def load_api_keys():
    raw = os.getenv("GATEWAY_API_KEYS", "demo:demo-key")
    keys = {}
    for pair in raw.split(","):
        team, key = pair.split(":", 1)
        keys[key.strip()] = team.strip()
    return keys


API_KEYS = load_api_keys()
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT_CAPACITY = int(os.getenv("RATE_LIMIT_CAPACITY", "5"))
RATE_LIMIT_REFILL_PER_SECOND = float(os.getenv("RATE_LIMIT_REFILL_PER_SECOND", "1"))