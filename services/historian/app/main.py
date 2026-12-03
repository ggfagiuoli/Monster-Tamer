"""Historian service: the record of every finished run.

The API it should end up with is docs/historian.yaml.
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from helpers import env_or_raise, read_secret
from history_db import DB, BasicConnectionProvider
from querier import HistoryQuerier
from tokens import verify_token

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pub_jwt_key  = read_secret(env_or_raise("JWT_PUBLIC_KEY_FILE"))
    app.state.jwt_issuer   = env_or_raise("JWT_ISSUER")
    app.state.jwt_audience = env_or_raise("JWT_AUDIENCE")
    app.state.history_db   = DB()
    app.state.querier      = HistoryQuerier(BasicConnectionProvider(app.state.db))
    yield
    pass

app = FastAPI(title="Monster Tamers - Historian", version="0.1.0", lifespan=lifespan)

@app.get("/health")
def health() -> dict:
    """Used by docker compose to know the service is up."""
    return {"status": "ok"}


@app.get("/history", status_code=501)
def placeholder() -> dict:
    # TODO: implement from docs/historian.yaml
    return {"error": "not_implemented", "message": "Coming soon."}
