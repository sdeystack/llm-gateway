import redis

from app.config import DEFAULT_TEAM_BUDGET_TOKENS, REDIS_URL, TEAM_BUDGETS

_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def budget_for(team):
    return TEAM_BUDGETS.get(team, DEFAULT_TEAM_BUDGET_TOKENS)


def _spent_key(team):
    return f"budget:spent:{team}"


def check_budget(team):
    budget = budget_for(team)
    spent = int(_client.get(_spent_key(team)) or 0)
    return {
        "allowed": spent < budget,
        "spent": spent,
        "budget": budget,
        "remaining": max(budget - spent, 0),
    }


def record_usage(team, tokens):
    """Add actual usage after a completion; returns total spent."""
    return int(_client.incrby(_spent_key(team), int(tokens)))