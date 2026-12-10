import math
import time
import uuid

import redis
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.budgets import check_budget, record_usage
from app.config import (
    API_KEYS,
    RATE_LIMIT_CAPACITY,
    RATE_LIMIT_REFILL_PER_SECOND,
    build_providers,
)
from app.providers import ProviderError, route_completion
from app.ratelimit import allow_request

app = FastAPI(title="llm-gateway")
PROVIDERS = build_providers()


class ChatRequest(BaseModel):
    model: str
    messages: list[dict]


def require_team(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing API key")
    team = API_KEYS.get(authorization.removeprefix("Bearer ").strip())
    if team is None:
        raise HTTPException(status_code=401, detail="invalid API key")
    return team


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat/completions")
def chat_completions(request: ChatRequest, team: str = Depends(require_team)):
    try:
        budget = check_budget(team)
        if not budget["allowed"]:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "team budget exceeded",
                    "spent": budget["spent"],
                    "budget": budget["budget"],
                },
            )
        limit = allow_request(
            team,
            capacity=RATE_LIMIT_CAPACITY,
            refill_per_second=RATE_LIMIT_REFILL_PER_SECOND,
        )
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=503, detail="rate limit store unavailable"
        ) from exc
    if not limit["allowed"]:
        raise HTTPException(
            status_code=429,
            detail="rate limit exceeded",
            headers={"Retry-After": str(math.ceil(limit["retry_after"]))},
        )

    try:
        result = route_completion(PROVIDERS, request.messages, model=request.model)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    total_tokens = result["prompt_tokens"] + result["completion_tokens"]
    try:
        record_usage(team, total_tokens)
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=503, detail="usage store unavailable"
        ) from exc

    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": request.model,
        "provider": result["provider"],
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": result["text"]},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": result["prompt_tokens"],
            "completion_tokens": result["completion_tokens"],
            "total_tokens": total_tokens,
        },
    }