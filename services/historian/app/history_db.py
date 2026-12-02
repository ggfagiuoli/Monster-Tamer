from pathlib import Path
import os
import ssl
import time

from contextlib import contextmanager
import pg8000.dbapi as db

def _env_or_raise(var: str) -> str:
    v = os.environ.get(var)
    if v is None:
        raise RuntimeError(f"The environment variable {var} was not set")
    return v

SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    run_id            TEXT                     PRIMARY KEY,
    player_id         TEXT                     NOT NULL,
    encounter_id      TEXT                     NOT NULL,
    encounter_name    TEXT                     NOT NULL,
    status            TEXT                     CHECK (status IN ('success', 'failure', 'expired', 'abandoned')),
    team              JSON                     NOT NULL,
    team_score        INT,
    encounter_score   INT,
    seed              INT,
    reward_monster_id TEXT,
    started_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    ended_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    CHECK(
        (team_score IS NOT NULL AND encounter_score IS NOT NULL AND seed IS NOT NULL)
        OR
        (team_score IS NULL AND encounter_score IS NULL AND seed IS NULL) 
    )
)
"""

class HistoryDB:

    def __init__(self):
        self._host         = _env_or_raise("DB_HOST")
        self._port         = _env_or_raise("DB_PORT")
        self._db_name      = _env_or_raise("DB_NAME")
        self._user         = _env_or_raise("DB_USER")
        self._pwd_file_pth = _env_or_raise("DB_PASSWORD_FILE")
        self._ca_file_pth  = _env_or_raise("CA_FILE")

        with BasicProvider(self).get_connection() as connection:
            with auto_cursor(connection) as cursor:
                cursor.execute(SCHEMA)

    def connect(self, attempts: int = 1, delay: float = 2.0) -> db.Connection:
        pwd = Path(self._pwd_file_pth).read_text(encoding = "utf-8").strip()
        for attempt in range(attempts):
            try:
                return db.connect(
                    user        = self._user,
                    host        = self._host,
                    port        = self._port,
                    database    = self._db_name,
                    password    = pwd,
                    ssl_context = ssl.create_default_context(cafile=self._ca_file_pth),
                    timeout     = 5
                )
            except (OSError, db.InterfaceError, db.DatabaseError):
                if attempt == attempts - 1:
                    break
                time.sleep(delay)
        raise RuntimeError("Connection to DB failed")

@contextmanager
def auto_cursor(connection: db.Connection):
    cursor = connection.cursor()
    try:
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

class ConnectionProvider:
    def __init__(self):
        pass

    def open(self) -> db.Connection:
        pass

    def close(self, connection: db.Connection):
        pass

    @contextmanager
    def get_connection(self):
        connection = self.open()
        try:
            yield connection
        finally:
            self.close(connection)

class BasicProvider(ConnectionProvider):
    def __init__(self, db: HistoryDB):
        self._db = db

    def open(self) -> db.Connection:
        return self._db.connect()

    def close(self, connection: db.Connection):
        connection.close()