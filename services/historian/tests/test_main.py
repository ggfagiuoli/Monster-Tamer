"""Unit tests that run in CI without docker or certificates.

The Bruno collections (component and integration tests) come later and live in
docs/. These are just a quick safety net so CI catches broken code.
"""

from fastapi.testclient import TestClient
from conftest import use_known_player, use_unknown_player, use_bad_token
from db_fake import run_id, generate_entry, KNOWN_PLAYER_ID, MISSING_RUN_ID, TEST_ENTRIES, UNKONWN_PLAYER_ID
from services.historian.app.querier import HistoryEntry
from services.historian.app.queries import COL_IDX

from uuid import UUID

HTTP_OK           = 200
HTTP_CREATED      = 201
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN    = 403
HTTP_NOT_FOUND    = 404
HTTP_CONFLICT     = 409

def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == HTTP_OK
    assert response.json() == {"status": "ok"}

# Only the player's entries must be returned
def test_history_known_user(client):
    use_known_player()
    response = client.get("/history")
    js       = response.json()
    assert response.status_code == HTTP_OK
    for entry in js:
        assert UUID(entry["player_id"]) == KNOWN_PLAYER_ID

# A player with no entries gets an empty list
def test_history_unkown_user(client):
    use_unknown_player()
    response = client.get("/history")
    js       = response.json()
    assert response.status_code == HTTP_OK
    assert js == []

# Bad tokens return a 401 unauthorized
def test_history_bad_token(client):
    use_bad_token()
    response = client.get("/history")
    assert response.status_code == HTTP_UNAUTHORIZED

# When parameters are all correct, the correct entry is returned
def test_history_item_known_run_id(client):
    use_known_player()
    response = client.get(f"/history/{run_id(0)}")
    respjs   = response.json()
    js       = HistoryEntry.from_db_tuple(TEST_ENTRIES[0]).model_dump_json()
    assert response.status_code == HTTP_OK
    assert respjs == js

# 403 forbidden on trying to get an entry that doesn't belong to the player
def test_history_item_player_id_mismatch(client):
    use_unknown_player()
    response = client.get(f"/history/{run_id(0)}")
    assert response.status == HTTP_FORBIDDEN

# 404 not found on a missing run_id
def test_history_item_missing_run_id(client):
    use_known_player()
    response = client.get(f"/history/{MISSING_RUN_ID}")
    assert response.status_code == HTTP_NOT_FOUND

# Bad tokens return a 401 unauthorized
def test_history_bad_token(client):
    use_bad_token()
    response = client.get(f"/history/{run_id(0)}")
    assert response.status_code == HTTP_UNAUTHORIZED

def test_insert_history_item_no_conflict(client):
    entry    = HistoryEntry.from_db_tuple(generate_entry(len(TEST_ENTRIES)))
    response = client.post("/internal/history", json = entry.model_dump(mode = "json"))
    respjs   = response.json()
    assert response.status_code == HTTP_CREATED
    assert respjs == entry.model_dump_json()

def test_insert_history_item_already_present(client):
    entry    = HistoryEntry.from_db_tuple(TEST_ENTRIES[0])
    response = client.post("/internal/history", json = entry.model_dump(mode = "json"))
    respjs   = response.json()
    assert response.status_code == HTTP_OK
    assert respjs == entry.model_dump_json()

def test_insert_history_item_conflict(client):
    entry                          = list(TEST_ENTRIES[0])
    entry[COL_IDX.player_id.value] = UNKONWN_PLAYER_ID
    entry                          = HistoryEntry.from_db_tuple(tuple(entry))
    response                       = client.post("/internal/history", json = entry.model_dump(mode = "json"))
    respjs                         = response.json()
    assert response.status_code == HTTP_CONFLICT
    assert entry == HistoryEntry.model_validate_json(respjs)