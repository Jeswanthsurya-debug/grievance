"""FastAPI app: security headers, rate limiting, validated API and static frontend."""
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine

RATE_LIMIT, WINDOW, MAX_BODY = 120, 60.0, 10_000
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}
app = FastAPI(title="Grievance Root-Cause Intelligence", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=500)
HITS: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413, headers=HEADERS)
    ip = request.client.host if request.client else "?"
    now = time.time()
    HITS[ip] = [t for t in HITS[ip] if now - t < WINDOW]
    if len(HITS[ip]) >= RATE_LIMIT:
        return JSONResponse({"error": "rate limit exceeded"}, status_code=429, headers=HEADERS)
    HITS[ip].append(now)
    response = await call_next(request)
    for k, v in HEADERS.items():
        response.headers[k] = v
    response.headers["X-Request-ID"] = uuid.uuid4().hex[:12]
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers.setdefault("Cache-Control", "public, max-age=300")
    return response


class AnalyzeIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)


class FeedbackIn(BaseModel):
    cluster_id: str = Field(pattern=r"^C\d{2}$")
    verdict: Literal["accept", "reject"]


class InterventionIn(BaseModel):
    cluster_id: str = Field(pattern=r"^C\d{2}$")
    action: str = Field(min_length=3, max_length=200)
    status: Literal["planned", "in_progress", "done"]
    effective_week: int = Field(default=5, ge=1, le=7)


class ShadowIn(BaseModel):
    enabled: bool


def _cluster(cid: str) -> dict:
    c = next((c for c in engine.CLUSTERS if c["id"] == cid), None)
    if not c:
        raise HTTPException(404, "cluster not found")
    return c


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/readyz")
def readyz():
    return {"ready": bool(engine.CLUSTERS)}


@app.get("/api/overview")
def overview():
    m = engine.metrics()
    return {"repeat_rate": m["repeat_complaint_rate"], "clusters": len(engine.CLUSTERS),
            "alerts": len(engine.alerts()), "tickets": m["tickets"],
            "shadow_mode": engine.STATE["shadow"], "synthetic": True}


@app.get("/api/clusters")
def clusters(district: str | None = None, department: str | None = None):
    out = engine.ranked()
    if district:
        out = [c for c in out if any(d == district for d, _ in c["districts"])]
    if department:
        out = [c for c in out if c["dept"] == department]
    return out


@app.get("/api/clusters/{cid}")
def cluster_detail(cid: str):
    return _cluster(cid)


@app.get("/api/map")
def geo():
    return engine.map_data()


@app.get("/api/alerts")
def alerts():
    return engine.alerts()


@app.get("/api/metrics")
def metrics():
    return engine.metrics()


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    return engine.analyse(body.text)


@app.post("/api/feedback")
def feedback(body: FeedbackIn):
    _cluster(body.cluster_id)
    engine.FEEDBACK.setdefault(body.cluster_id, []).append(body.verdict)
    engine.log("feedback", f"{body.cluster_id} {body.verdict}")
    return {"ok": True}


@app.get("/api/interventions")
def list_interventions():
    return engine.INTERVENTIONS


@app.post("/api/interventions")
def add_intervention(body: InterventionIn):
    _cluster(body.cluster_id)
    rec = body.model_dump() | engine.intervention_effect(body.cluster_id, body.effective_week)
    engine.INTERVENTIONS.append(rec)
    engine.log("intervention", f"{body.cluster_id} {body.status}")
    return rec


@app.post("/api/shadow-mode")
def shadow(body: ShadowIn):
    engine.STATE["shadow"] = body.enabled
    engine.log("shadow_mode", str(body.enabled))
    return {"shadow": body.enabled}


@app.get("/api/audit")
def audit():
    return engine.AUDIT


BASE = Path(__file__).resolve().parent.parent
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")
