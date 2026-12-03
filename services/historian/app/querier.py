import pg8000.dbapi as db
import history_db
from typing import Annotated, Optional

from pydantic import validate_call, Field
import uuid

Natural = Annotated[int, Field(ge=0)]

class PlayerIdMismatchException(Exception):
    pass

class HistoryQuerier:

    def __init__(self, provider: history_db.ConnectionProvider):
        self._provider = provider

    @validate_call
    def get_history(self, player_id: uuid.UUID, limit: Optional[Natural] = None, offset: Natural = 0) -> list[tuple]:
        with self._provider.connection() as connection:
            with history_db.auto_cursor(connection) as cursor:
                cursor.execute(
                    "SELECT * FROM history WHERE player_id = %s LIMIT %s OFFSET %s",
                    (
                        player_id,
                        "ALL" if limit is None else limit,
                        offset
                    )
                )
                return cursor.fetchall()

    @validate_call
    def get_history_item(self, player_id: uuid.UUID, run_id: uuid.UUID) -> Optional[tuple]:
        with self._provider.connection() as connection:
            with history_db.auto_cursor(connection) as cursor:
                cursor.execute(
                    "SELECT * FROM history WHERE run_id = %s",
                    (run_id,)
                )
                res = cursor.fetchone()
        if res is not None and res[1] != str(player_id):
            raise PlayerIdMismatchException("Mismatching player ids, user unauthorized.")
        return res
