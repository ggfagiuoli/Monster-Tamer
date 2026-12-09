"""Historian service: the record of every finished run.

The API it should end up with is docs/historian.yaml.
"""
from typing import Annotated
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer
from pydantic import ValidationError

from helpers import env_or_raise, read_secret
from history_db import DB, BasicConnectionProvider
from querier import HistoryQuerier, PlayerIdMismatchException, ExistingEntryException, BadEntryException
from tokens import verify_token, InvalidToken

Token = Annotated[str, Depends(OAuth2PasswordBearer())]

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pub_jwt_key  = read_secret(env_or_raise("JWT_PUBLIC_KEY_FILE"))
    app.state.jwt_issuer   = env_or_raise("JWT_ISSUER")
    app.state.jwt_audience = env_or_raise("JWT_AUDIENCE")
    app.state.db           = DB()
    app.state.querier      = HistoryQuerier(BasicConnectionProvider(app.state.db))
    yield
    pass

app = FastAPI(title="Monster Tamers - Historian", version="0.1.0", lifespan=lifespan)

def get_player_id(token: Token) -> UUID:
    try:
        player_id = verify_token(token)
    except InvalidToken:
        raise HTTPException(
            status_code = 401,
            detail = {"error": "unauthorized", "message": "Please log in again."}
        )
    return player_id

@app.get("/health")
def health() -> dict:
    """Used by docker compose to know the service is up."""
    return {"status": "ok"}

@app.get("/history")
def history(player_id: Annotated[UUID, Depends(get_player_id)], limit: int | None = None, offset: int = 0) -> dict:
    try:
        res = app.state.querier.get_history(player_id, limit, offset)
    except ValidationError:
        raise HTTPException(
                status_code = 400,
                detail = {"error": "invalid_request", "message": "Query parameters are invalid"}
            )
    return res.model_dump(mode="json")

@app.get("/history/{run_id}")
def history_item(player_id: Annotated[UUID, Depends(get_player_id)], run_id: UUID) -> dict:
    try:
        res = app.state.querier.get_history_item(player_id, run_id)
    except ValidationError:
        raise HTTPException(
                status_code = 400,
                detail      = {"error": "invalid_request", "message": "Query parameters are invalid"}
            )
    except PlayerIdMismatchException:
        raise HTTPException(
            status_code = 403,
            detail      = {"error": "forbidden", "message": "This encounter is not yours."}
        )
    if res is None:
        raise HTTPException(
            status_code = 404,
            detail      = {"error": "not_found", "message": "This encounter does not exist."}
        )
    return res.model_dump(mode="json")

@app.post("/internal/history")
async def insert_history_item(request: Request):
    try:
        inserted, entry = app.state.querier.insert_history_item((await request.body()).decode("utf-8"))
    except (ValidationError, UnicodeDecodeError, BadEntryException):
        raise HTTPException(
            status_code = 400,
            detail = {"error": "invalid_request", "message": "Missing or invalid fields"}
        )
    except ExistingEntryException:
        raise HTTPException(
            status_code = 409,
            detail = {"error": "conflict", "message": "A different result is already recorded for this run"}
        )
    if inserted:
        return JSONResponse(
            status_code = 201,
            content = entry.model_dump(mode="json")
        )
    return entry.model_dump(mode="json")