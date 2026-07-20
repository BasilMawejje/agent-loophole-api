# Production LangGraph API

Production-Ready FastAPI + LangGraph Application built for secure, resilient, and observable agent deployments.

## What this template gives you

- A deployable FastAPI entrypoint at `main.py` using modern async lifecycle management.
- Integrated security pipeline (input sanitization, PII masking, output validation).
- Response caching layer with automated TTL management to reduce LLM costs.
- Rate limiting protection (`slowapi`) configured per endpoint.
- Production agent invocation wrapper with structured logging, request timing profiling, and custom telemetry metrics (`/system-diagnostics`).
- Native LangSmith tracing support via `@traceable` hooks.
- Container infrastructure controls wired into a local `Makefile`.

## Quickstart

1. Sync the project with `uv`:

```bash
uv sync
```

2. Configure environment:

```bash
cp .env.example .env
```

3. Run locally:

```bash
make up
```

Optional `make` wrappers for infrastructure management:

```bash
make down
```

## Tests

```bash
make test
```

## Deploy to LangSmith

1. Push this template to a Git repository.
2. In LangSmith, create a new Deployment from that repo.
3. Set required environment variables (`ANTHROPIC_API_KEY`, `LANGSMITH_API_KEY`, etc.).

## Reference docs

- FastAPI Documentation: https://fastapi.tiangolo.com/
- LangChain quickstart: https://docs.langchain.com/oss/python/langchain/quickstart
- LangChain deployment: https://docs.langchain.com/oss/python/langchain/deploy