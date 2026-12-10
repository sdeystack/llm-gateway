import time

import redis

from app.config import REDIS_URL

client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

BUCKET_SCRIPT = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])

local data = redis.call('HMGET', key, 'tokens', 'updated_at')
local tokens = tonumber(data[1])
local updated = tonumber(data[2])
if tokens == nil then
    tokens = capacity
    updated = now
end

local elapsed = math.max(0, now - updated)
tokens = math.min(capacity, tokens + elapsed * refill)

local allowed = 0
local retry_after = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retry_after = (cost - tokens) / refill
end

redis.call('HMSET', key, 'tokens', tokens, 'updated_at', now)
redis.call('EXPIRE', key, math.ceil(capacity / refill) + 60)
return {allowed, tostring(tokens), tostring(retry_after)}
"""


def allow_request(team, capacity=5, refill_per_second=1.0, cost=1):
    result = client.eval(
        BUCKET_SCRIPT,
        1,
        f"ratelimit:{team}",
        capacity,
        refill_per_second,
        time.time(),
        cost,
    )
    return {
        "allowed": bool(int(result[0])),
        "remaining": float(result[1]),
        "retry_after": float(result[2]),
    }