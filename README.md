\# LLM Gateway



\[LLM Gateway

\[!CI](https://github.com/sdeystack/llm-gateway/actions/workflows/ci.yml)

A self-hosted LLM gateway with provider fallback routing, per-team API

keys, Redis token-bucket rate limits, per-team token budgets, and

Prometheus/Grafana observability. FastAPI + Redis, one Docker Compose

command to run the whole stack.

Every LLM request runs through one OpenAI-compatible endpoint. The

gateway identifies the team, checks its budget and rate limit, calls

providers in order until one answers, records actual token usage, and

exports metrics for every outcome.

Quickstart (no API key needed)

Requires Docker with Compose.

git clone https://github.com/sdeystack/llm-gateway.git

cd llm-gateway

docker compose up -d --build

This starts four services:

Service

URL

Purpose

Gateway

http://localhost:8000

OpenAI-compatible chat endpoint

Prometheus

http://localhost:9090

Metrics storage and queries

Grafana

http://localhost:3000

Provisioned "LLM Gateway" dashboard

Redis

internal only

Rate-limit buckets and budget ledger

Send a demo request (mock providers answer by default, so no provider

key is needed):

curl http://localhost:8000/v1/chat/completions \\

&#x20; -H "Authorization: Bearer demo-key" \\

&#x20; -H "Content-Type: application/json" \\

&#x20; -d '{"model":"mock-1","messages":\[{"role":"user","content":"hello gateway"}]}'

Expected: a chat completion with "provider": "mock-primary" and

content mock response: hello gateway.

On Windows PowerShell, use curl.exe instead of curl.

See fallback routing

Force the primary mock provider to fail and watch the backup serve:

\# bash / zsh

MOCK\_FAILING\_PROVIDERS=mock-primary docker compose up -d --force-recreate gateway

\# PowerShell

$env:MOCK\_FAILING\_PROVIDERS = "mock-primary"

docker compose up -d --force-recreate gateway

Repeat the request: "provider" is now "mock-backup", and the

Grafana dashboard's "Fallbacks served" panel counts it.

How a request flows

API key — Authorization: Bearer <key> identifies the team.

&#x20;  Missing or invalid key: 401.

Budget — if the team's recorded token spend has reached its

&#x20;  budget, the request is rejected before any provider call: 402.

Rate limit — a per-team Redis token bucket (atomic Lua

&#x20;  check-and-spend). Empty bucket: 429 with a Retry-After header.

&#x20;  If Redis is unreachable the gateway fails closed: 503.

Fallback routing — providers are tried in PROVIDER\_CHAIN

&#x20;  order; the first success wins. If every provider fails: 502.

Accounting — actual prompt + completion tokens are added to

&#x20;  the team's budget ledger, and Prometheus counters/histograms are

&#x20;  updated for requests, tokens, fallbacks, and latency.

Budget semantics: the wallet is checked before the call and spend is

recorded after, because true token cost is known only once the

provider answers. The request that crosses the budget completes; the

next one is refused.

Configuration

Copy .env.example to .env and edit, or set environment variables

directly. Defaults run the no-key demo.

Variable

Default

Meaning

GATEWAY\_API\_KEYS

demo:demo-key

team:key pairs, comma-separated

PROVIDER\_CHAIN

mock-primary,mock-backup

Providers tried left to right

MOCK\_FAILING\_PROVIDERS

empty

Mock providers that always fail (demo/testing)

TEAM\_BUDGETS

demo:100000

team:tokens pairs, comma-separated

DEFAULT\_TEAM\_BUDGET\_TOKENS

100000

Budget for teams not listed above

RATE\_LIMIT\_CAPACITY

5

Token-bucket burst size per team

RATE\_LIMIT\_REFILL\_PER\_SECOND

1

Token-bucket refill rate per team

OPENAI\_COMPATIBLE\_BASE\_URL

empty

Base URL for a real provider

OPENAI\_COMPATIBLE\_API\_KEY

empty

API key for that provider

OPENAI\_COMPATIBLE\_MODEL

empty

Default model for that provider

REDIS\_URL

redis://localhost:6379/0

Redis location (Compose sets this)

Use a real provider

Any endpoint speaking the OpenAI chat API works — OpenAI itself, a

local Ollama (http://host.docker.internal:11434/v1), or another

compatible service:

\# bash / zsh

PROVIDER\_CHAIN=openai-compatible,mock-backup \\

OPENAI\_COMPATIBLE\_BASE\_URL=https://api.openai.com/v1 \\

OPENAI\_COMPATIBLE\_API\_KEY=sk-... \\

OPENAI\_COMPATIBLE\_MODEL=gpt-4o-mini \\

docker compose up -d --force-recreate gateway

\# PowerShell

$env:PROVIDER\_CHAIN = "openai-compatible,mock-backup"

$env:OPENAI\_COMPATIBLE\_BASE\_URL = "https://api.openai.com/v1"

$env:OPENAI\_COMPATIBLE\_API\_KEY = "sk-..."

$env:OPENAI\_COMPATIBLE\_MODEL = "gpt-4o-mini"

docker compose up -d --force-recreate gateway

The mock backup stays in the chain as a last-resort fallback; remove

it if you prefer a hard failure over a mock answer.

Endpoints

Endpoint

Description

POST /v1/chat/completions

OpenAI-shaped chat completion; response adds a provider field naming who served it

GET /health

Liveness check

GET /metrics

Prometheus metrics

Metrics exported: llm\_gateway\_requests\_total (by team, provider,

status), llm\_gateway\_tokens\_total (by team, provider, kind),

llm\_gateway\_fallbacks\_total, and

llm\_gateway\_request\_latency\_seconds.

Grafana is provisioned automatically: the Prometheus datasource and

the "LLM Gateway" dashboard (requests, tokens, fallbacks, p95

latency) appear on first start. Login admin / admin; anonymous

viewing is enabled for the demo — change or disable both before

exposing Grafana beyond your own machine.

Development

python -m venv .venv

\# activate the venv, then:

pip install -r requirements.txt

docker run -d --name llm-gateway-redis -p 6379:6379 redis:7-alpine

python -m pytest -q

uvicorn app.main:app --reload --port 8000

Tests cover health, chat completion shape, validation, auth, rate

limiting (5 allowed, then 429), fallback to backup, all-providers-fail

(502), budget exhaustion (402), and the metrics endpoint. CI runs the

same suite against a real Redis service container.

Limitations (v0.1)

No streaming responses; no native Anthropic adapter (use an

&#x20; OpenAI-compatible endpoint).

Mock providers estimate tokens by word count; real providers report

&#x20; their own usage.

Budgets are lifetime totals per team, not monthly windows.

API keys are static configuration, not managed user accounts.

Licence

MIT — see LICENSE.

