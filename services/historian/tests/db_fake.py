from typing import Optional
from uuid import UUID
from uuid import uuid5
from random import randint

from pydantic import validate_call

from historian.app.querier import HistoryEntry, HistorySummary, Natural, PlayerIdMismatchException, ExistingEntryException

KNOWN_PLAYER_ID   = UUID("00000000-0000-0000-0000-000000000001")
ANOTHER_PLAYER_ID = UUID("00000000-0000-0000-0000-000000000003")
UNKONWN_PLAYER_ID = UUID("00000000-0000-0000-0000-000000000002")

TEST_TEAM = '[{"owned_id": "9b2e4c1a-0f3d-4a7e-8c55-1d2b3c4d5e6f","monster_id": "flamepup","stats": {"hp": 40,"attack": 55,"defense": 30,"speed": 70}}]'

MISSING_RUN_ID = UUID(f"{1:1^8}-{1:1^4}-{1:1^4}-{1:1^4}-{1:1^12}")

def run_id(i):
    return UUID(f"00000000-0000-0000-0000-{i:012}")

def generate_entry(i):
    sidx   = randint(0,3)
    outcvf = [randint, randint, lambda x, y: None, lambda x, y: None][sidx]
    ret    = (
        run_id(i),
        [KNOWN_PLAYER_ID, ANOTHER_PLAYER_ID][randint(0,1)] if i > 1 else (KNOWN_PLAYER_ID if i == 0 else ANOTHER_PLAYER_ID),
        uuid5(),
        "Some text",
        ["success", "failure", "expired", "abandoned"][sidx],
        TEST_TEAM,
        outcvf(0,10000),
        outcvf(0,10000),
        outcvf(0,10000),
        ["some_dude", "some_guy", None][randint(0,2)],
        "2026-11-05T11:00:00Z",
        "2026-11-05T11:00:30Z"
    )
    return ret


def test_entry_generator(amt):
    for i in range(amt):
        generate_entry(i)

TEST_ENTRIES = [x for x in test_entry_generator(50)]

class FakeQuerier:
    def __init__(self, _provider):
        self._plid_to_entries: dict[UUID, list[tuple]]  = {
            e[1]: [] for e in TEST_ENTRIES
        }
        self._runid_to_entry:  dict[UUID, tuple]        = {
            e[0]: e for e in TEST_ENTRIES
        }
        for e in TEST_ENTRIES:
            self._plid_to_entries[e[1]].append(e)

    @validate_call
    def get_history(self, player_id: UUID, limit: Optional[Natural] = None, offset: Natural = 0) -> list[HistorySummary]:
        try:
            res: list[tuple] = self._plid_to_entries[player_id]
        except KeyError:
            res = []
        return [HistorySummary.from_db_tuple(x) for x in res[offset:(offset+limit)]]

    @validate_call
    def get_history_item(self, player_id: UUID | None, run_id: UUID) -> Optional[HistoryEntry]:
        try:
            res: tuple = self._runid_to_entry[run_id]
        except KeyError:
            res = None
        if player_id is not None and res is not None and res[1] != player_id:
            raise PlayerIdMismatchException()
        return None if res is None else HistoryEntry.from_db_tuple(res)

    @validate_call
    def insert_history_item(self, obj_str: str) -> tuple[bool, HistoryEntry]:
        entry = HistoryEntry.model_validate_json(obj_str)
        if entry.run_id in self._runid_to_entry.keys():
            res = self._runid_to_entry[entry.run_id]
            if res != None and res == entry:
                return (False, entry)
            raise ExistingEntryException()
        # NO ACTUAL INSERTION IS PERFORMED, BUT WE PRETEND LIKE WE DO
        return (True, entry)

class FakeDB:
    pass