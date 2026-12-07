"""Historian service: the record of every finished run.

The API it should end up with is docs/historian.yaml.
"""
from typing import Annotated
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends, Header, Query, HTTPException
from fastapi.security import OAuth2PasswordBearer

from pydantic import ValidationError

from helpers import env_or_raise, read_secret
from history_db import DB, BasicConnectionProvider
from querier import HistoryQuerier
from tokens import verify_token, InvalidToken

Token = Annotated[str, Depends(OAuth2PasswordBearer())]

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


@app.get("/history")
def history(token: Token, limit: int | None = None, offset: int = 0) -> dict:
    try:
        player_id = verify_token(token)
    except InvalidToken:
        raise HTTPException(
            status_code = 401,
            detail = {"error": "unauthorized", "message": "Please log in again."}
        )
    try:
        res = app.state.querier.get_history(player_id, limit, offset)
    except ValidationError:
        raise HTTPException(
                status_code = 400,
                detail = {"error": "Invalid request", "message": "Query parameters are invalid"}
            )
    return res.model_dump()