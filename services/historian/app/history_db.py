from pathlib import Path
import os
import ssl
import time
from contextlib import contextmanager

import pg8000.dbapi as dbapi

from helpers import env_or_raise, read_secret

def env_or_raise(var: str) -> str:
    v = os.environ.get(var)
    if v is None:
        raise RuntimeError(f"The environment variable {var} was not set")
    return v

SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    run_id            UUID                     PRIMARY KEY,
    player_id         UUID                     NOT NULL,
    encounter_id      UUID                     NOT NULL,
    encounter_name    TEXT                     NOT NULL,
    status            TEXT                     NOT NULL CHECK (status IN ('success', 'failure', 'expired', 'abandoned')),
    team              JSON                     NOT NULL,
    team_score        INT,
    encounter_score   INT,
    seed              INT,
    reward_monster_id UUID,
    started_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    ended_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    CHECK(
        (team_score IS NOT NULL) = (encounter_score IS NOT NULL)
        AND
        (encounter_score IS NOT NULL) = (seed IS NOT NULL) 
    )
)
"""

DEFAULT_ATTEMPTS: int = 1
DEFAULT_DELAY:  float = 2.0

class DB:

    def __init__(self):
        self._host         = env_or_raise("DB_HOST")
        self._port         = env_or_raise("DB_PORT")
        self._db_name      = env_or_raise("DB_NAME")
        self._user         = env_or_raise("DB_USER")
        self._pwd_file_pth = env_or_raise("DB_PASSWORD_FILE")
        self._ca_file_pth  = env_or_raise("CA_FILE")

        with BasicConnectionProvider(self, 10).committing_connection() as connection:
            with auto_cursor(connection) as cursor:
                cursor.execute(SCHEMA)

    def connect(self, attempts: int = DEFAULT_ATTEMPTS, delay: float = DEFAULT_DELAY) -> dbapi.Connection:
        if attempts < 1:
            raise ValueError("Invalid number of attempts")
        if delay <= 0:
            raise ValueError("Invalid delay")
        pwd = read_secret(self._pwd_file_pth)
        for attempt in range(attempts):
            try:
                return dbapi.connect(
                    user        = self._user,
                    host        = self._host,
                    port        = self._port,
                    database    = self._db_name,
                    password    = pwd,
                    ssl_context = ssl.create_default_context(cafile=self._ca_file_pth),
                    timeout     = 5
                )
            except (OSError, dbapi.InterfaceError, dbapi.DatabaseError) as exc:
                if attempt == attempts - 1:
                    break
                time.sleep(delay)
        raise RuntimeError("Connection to DB failed")

@contextmanager
def auto_cursor(connection: dbapi.Connection):
    cursor = connection.cursor()
    try:
        yield cursor
    finally:
        cursor.close()

class ConnectionProvider:
    def __init__(self):
        pass

    def open(self) -> dbapi.Connection:
        pass

    def close(self, connection: dbapi.Connection):
        pass

    # Meant for read only queries
    @contextmanager
    def connection(self):
        connection = self.open()
        try:
            yield connection
        finally:
            self.close(connection)

    # Meant for write queries
    @contextmanager
    def committing_connection(self):
        connection = self.open()
        try:
            yield connection
        except Exception:
            try:
                connection.rollback()
            except Exception:
                pass
            raise
        else:
            connection.commit()
        finally:
            self.close(connection)

class BasicConnectionProvider(ConnectionProvider):
    def __init__(self, db: DB, attempts: int = DEFAULT_ATTEMPTS, delay: float = DEFAULT_DELAY):
        self._attempts = attempts
        self._db       = db
        self._delay    = delay

    def open(self) -> dbapi.Connection:
        return self._db.connect(self._attempts, self._delay)

    def close(self, connection: dbapi.Connection):
        connection.close()