import pytest
from fastapi.testclient import TestClient

from historian.app.main import app, get_player_id
import services.historian.tests.db_fake as db_fake
from historian.app.tokens import InvalidToken

from uuid import UUID

def _inv_tok(_):
    raise InvalidToken

def use_unknown_player():
    app.dependency_overrides[get_player_id] = lambda _: db_fake.UNKONWN_PLAYER_ID

def use_known_player():
    app.dependency_overrides[get_player_id] = lambda _: db_fake.KNOWN_PLAYER_ID

def use_bad_token():
    app.dependency_overrides[get_player_id] = _inv_tok


@pytest.fixture
def client():
    app.state.db      = db_fake.FakeDB()
    app.state.querier = db_fake.FakeQuerier()
    yield TestClient(app)
    app.dependency_overrides.clear()
