import pg8000.dbapi as db
import history_db

class HistoryQuerier:

    def __init__(self, provider: history_db.ConnectionProvider):
        self._provider = provider