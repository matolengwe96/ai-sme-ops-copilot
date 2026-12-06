from __future__ import annotations

from fastapi import FastAPI

from app.routes import events, ops

app = FastAPI(title="SME Ops & Quote Triage Copilot", version="1.0.0")

app.include_router(events.router)
app.include_router(ops.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "SME Ops & Quote Triage Copilot"}