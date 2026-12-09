import pg8000.dbapi as db
from typing import Annotated, Optional, Literal
import json

from pydantic import validate_call, Field, BaseModel, TypeAdapter, field_validator, ValidationInfo
import uuid

from queries import COL_IDX, GET_HISTORY, GET_HISTORY_ITEM, INSERT_ITEM
import history_db
from rfc3339 import RFC3339DateTime

POSTGRESQL_DUPLICATE_KEY_PGCODE   = "23505"
POSTGRESQL_CHECK_VIOLATION_PGCODE = "23514"

Natural = Annotated[int, Field(ge=0)]

Status = Literal["success", "failure", "expired", "abandoned"]

class PlayerIdMismatchException(Exception):
    pass

class ExistingEntryException(Exception):
    pass

class BadEntryException(Exception):
    pass

class HistorySummary(BaseModel):
    run_id            : uuid.UUID
    encounter_id      : uuid.UUID
    encounter_name    : str
    status            : Status
    reward_monster_id : Optional[str]
    ended_at          : RFC3339DateTime

    @staticmethod
    def from_db_tuple(tup: tuple):
        return HistorySummary(
            run_id            = tup[COL_IDX.run_id.value],
            encounter_id      = tup[COL_IDX.encounter_id.value],
            encounter_name    = tup[COL_IDX.encounter_name.value],
            status            = tup[COL_IDX.status.value],
            reward_monster_id = tup[COL_IDX.reward_monster_id.value],
            ended_at          = tup[COL_IDX.ended_at.value]
        )

class Stats(BaseModel):
    hp      : int
    attack  : int
    defense : int
    speed   : int

class SnapshotMember(BaseModel):
    owned_id   : str
    monster_id : str
    stats      : Stats

    @staticmethod
    def lst_from_json(obj_str):
        return TypeAdapter(SnapshotMemberList).validate_json(obj_str)

SnapshotMemberList = Annotated[list[SnapshotMember], Field(min_length = 1, max_length = 4)]

class Outcome(BaseModel):
    team_score      : int
    encounter_score : int
    seed            : int

class HistoryEntry(BaseModel):
    run_id            : uuid.UUID
    player_id         : uuid.UUID
    encounter_id      : uuid.UUID
    encounter_name    : str
    status            : Status
    team              : SnapshotMemberList
    outcome           : Optional[Outcome]
    reward_monster_id : str
    started_at        : RFC3339DateTime
    ended_at          : RFC3339DateTime

    @classmethod
    @field_validator("ended_at")
    def ended_after_began(cls, v: RFC3339DateTime, info: ValidationInfo):
        if v < info.data.get("started_at"):
            raise ValueError("Encounter ended before it began!")
        return v

    @staticmethod
    def from_db_tuple(tup: tuple):
        return HistorySummary(
            run_id            = tup[COL_IDX.run_id.value],
            player_id         = tup[COL_IDX.player_id.value],
            encounter_id      = tup[COL_IDX.encounter_id.value],
            encounter_name    = tup[COL_IDX.encounter_name.value],
            status            = tup[COL_IDX.status.value],
            team              = SnapshotMember.lst_from_json(tup[COL_IDX.team.value]),
            outcome           = None if tup[COL_IDX.team_score.value] is None else Outcome(tup[COL_IDX.team_score.value], tup[COL_IDX.encounter_score.value], tup[COL_IDX.seed.value]),
            reward_monster_id = tup[COL_IDX.reward_monster_id.value],
            started_at        = tup[COL_IDX.started_at.value],
            ended_at          = tup[COL_IDX.ended_at.value]
        )

    def as_db_tuple(self):
        return (
            self.run_id,
            self.player_id,
            self.encounter_id,
            self.encounter_name,
            self.status,
            json.dumps([x.model_dump() for x in self.team]),
            None if self.outcome is None else self.outcome.team_score,
            None if self.outcome is None else self.outcome.encounter_score,
            None if self.outcome is None else self.outcome.seed,
            self.reward_monster_id,
            self.started_at,
            self.ended_at
        )


class HistoryQuerier:

    def __init__(self, provider: history_db.ConnectionProvider):
        self._provider = provider

    @validate_call
    def get_history(self, player_id: uuid.UUID, limit: Optional[Natural] = 20, offset: Natural = 0) -> list[HistorySummary]:
        with self._provider.connection() as connection:
            with history_db.auto_cursor(connection) as cursor:
                cursor.execute(
                    GET_HISTORY,
                    (
                        player_id,
                        "ALL" if limit is None else limit,
                        offset
                    )
                )
                return [HistorySummary.from_db_tuple(x) for x in cursor.fetchall()]

    @validate_call
    def get_history_item(self, player_id: uuid.UUID | None, run_id: uuid.UUID) -> Optional[HistoryEntry]:
        with self._provider.connection() as connection:
            with history_db.auto_cursor(connection) as cursor:
                cursor.execute(
                    GET_HISTORY_ITEM,
                    (run_id,)
                )
                res = cursor.fetchone()
        if res is not None and player_id is not None and res[1] != player_id:
            raise PlayerIdMismatchException("Mismatching player ids, user unauthorized.")
        return None if res is None else HistoryEntry.from_db_tuple(res)

    @validate_call
    def insert_history_item(self, obj_str: str) -> tuple[bool, HistoryEntry]:
        entry = HistoryEntry.model_validate_json(obj_str)
        duplicate = False
        with self._provider.committing_connection() as connection:
            with history_db.auto_cursor(connection) as cursor:
                try:
                    cursor.execute(
                        INSERT_ITEM,
                        entry.as_db_tuple()
                    )
                except db.IntegrityError as e:
                    if e.pgcode == POSTGRESQL_DUPLICATE_KEY_PGCODE:
                        duplicate = True
                    if e.pgcode == POSTGRESQL_CHECK_VIOLATION_PGCODE:
                        raise BadEntryException("Bad entry data")
        if duplicate:
            res = self.get_history_item(None, entry.run_id)
            if res != None and res == entry:
                return (False, entry)
            raise ExistingEntryException("Entry with run id {entry.run_id} already exists.")
        return (True, entry)