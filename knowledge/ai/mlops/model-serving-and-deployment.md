---
id: ai.mlops.model-serving-and-deployment
title: Model Serving, Batch vs Real-time Inference, APIs, Containers and Deployment Safety
domain: ai-engineering
subdomain: mlops
topics: [model-serving, batch-inference, real-time-inference, fastapi, docker, deployment, shadow-mode, canary, rollback, latency]
markets: [IN]
asset_classes: [multi]
tech_stack: [fastapi, pydantic, docker, redis, postgresql, onnx]
doc_type: how-to
sources: [lib-fastapi, doc-prometheus, std-owasp-llm-top10, doc-mlflow3]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [data-pipelines-tracking-and-registry.md, monitoring-drift-retraining-governance.md, ../architecture/system-architecture.md, ../llms/provider-abstraction-routing-reliability.md, ../trading-systems/execution-costs-paper-and-live-safety.md]
tags: [eod-batch, intraday, latency-budget, model-artifact, health-check, readiness, shadow, champion-challenger, feature-parity, timeouts, rate-limit]
---

# Model Serving and Deployment

## Summary
Most Retcom predictions are **batch**: computed at EOD or pre-market for a known universe and stored with
`snapshot_id`. Real-time inference is needed only for intraday checks on a small candidate list. Batch-first keeps
costs low on the free-tier VM, makes results reproducible, and lets the risk engine and reports read precomputed
values **[Strategy]**. Any model reaches users only through the existing advisor flow and risk engine — never directly.

## Batch vs real-time
| Aspect | Batch (EOD / pre-market) | Real-time (intraday) |
|---|---|---|
| Trigger | Timer / run step | Run step or event |
| Input | Full universe, finished bars | Few symbols, live quotes (SmartAPI feed) |
| Latency need | Minutes | Seconds |
| Storage | Predictions table keyed by `(model_version, symbol, as_of)` | Same table + short Redis cache |
| Failure handling | Retry job; report missing data | Skip symbol; mark stale; no guessing |
| Models | Any (GBM, statistical, small NN) | Light models (linear, GBM via native/ONNX), precomputed features |

## Serving patterns
1. **In-process library call** inside the advisor/scan code (simplest; recommended now).
2. **Internal FastAPI service** (`fastapi` 0.167.0) when models need separate dependencies/hardware (e.g. PyTorch):
   Pydantic request/response models with `extra="forbid"`, auth (service token from env), timeouts, payload limits,
   health (`/healthz`) and readiness (`/readyz`, model loaded) endpoints, structured logs without PII,
   Prometheus metrics (`doc-prometheus`).
3. **LLM calls** go through the provider abstraction (`../llms/provider-abstraction-routing-reliability.md`).

## Model artefacts
Load by registry id + version; verify checksum; safe formats (ONNX, native GBM formats, `safetensors`, `skops`); keep
the feature-set version with the model and **refuse to serve** if the live feature version differs (training/serving
skew guard).

## Containers and deployment
- Docker images with pinned base images and lockfiles; non-root user; read-only filesystem where possible; no secrets
  in images (env at runtime).
- The approved deployment is a free-tier VM + Cloudflare + Tailscale + GitHub Actions (internal plan); services run as
  systemd units today. Keep heavy ML dependencies optional (extras) so the base install stays small.
- Resource limits (memory/CPU) per service; the VM is small — test peak memory of model loading.

## Release safety
| Technique | How | Use |
|---|---|---|
| **Shadow mode** | New model runs alongside; outputs logged, not used | First step for any new model |
| **Champion–challenger** | Both run in paper; compare after costs over n ≥ 30 trades | Before promotion |
| Canary | Small share of traffic | Multi-user phase later |
| Rollback | Registry switch back to previous version; one command; logged | Always available |
Promotion needs user approval (strategy lifecycle). A model never moves from experimental to active automatically.

## Python: FastAPI inference endpoint sketch (internal service)
```python
from datetime import datetime
from decimal import Decimal
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbols: list[str] = Field(min_length=1, max_length=200)
    as_of: datetime  # tz-aware, validated in a validator in real code


class Score(BaseModel):
    symbol: str
    prob_up: Decimal
    model_version: str
    feature_set_version: str


app = FastAPI()


@app.post("/v1/score", response_model=list[Score])
def score(req: ScoreRequest, _: None = Depends(require_service_token)) -> list[Score]:
    if registry.active_feature_version() != features.VERSION:
        raise HTTPException(
            status_code=503, detail="model unavailable"
        )  # generic message; details in server log
    return predictor.score(req.symbols, req.as_of)
```

## Failure modes
Serving a model with mismatched features; no timeout on model calls; loading large models per request; exposing an
internal model endpoint publicly; secrets baked into images; no rollback path.

## References
FastAPI (`lib-fastapi`), Prometheus (`doc-prometheus`), MLflow 3 registry (`doc-mlflow3`), OWASP LLM Top 10.

## Related
[Pipelines & registry](data-pipelines-tracking-and-registry.md) · [Monitoring & retraining](monitoring-drift-retraining-governance.md) · [System architecture](../architecture/system-architecture.md) ·
[LLM reliability](../llms/provider-abstraction-routing-reliability.md) · [Paper & live safety](../trading-systems/execution-costs-paper-and-live-safety.md)
