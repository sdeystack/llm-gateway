import math
import time
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from redis.exceptions import RedisError

from app.config import API_KEYS, RATE_LIMIT_CAPACITY, RATE_LIMIT_REFILL_PER_SECOND
from app.providers import mock_completion
from app.ratelimit import allow_request

app = FastAPI(title="LLM Gateway")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[Message]


def require_team(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    team = API_KEYS.get(authorization.removeprefix("Bearer ").strip())
    if team is None:
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    return team


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat/completions")
def chat_completions(request: ChatRequest, team: str = Depends(require_team)):
    try:
        decision = allow_request(
            team,
            capacity=RATE_LIMIT_CAPACITY,
            refill_per_second=RATE_LIMIT_REFILL_PER_SECOND,
        )
    except RedisError:
        raise HTTPException(status_code=503, detail="Rate limiter unavailable")

    if not decision["allowed"]:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(math.ceil(decision["retry_after"]))},
        )

    result = mock_completion([m.model_dump() for m in request.messages])
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": request.model,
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
            "total_tokens": result["prompt_tokens"] + result["completion_tokens"],
        },
    }