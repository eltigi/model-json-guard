'''SQLite backed quarantine for rows that fail schema validation.'''

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

TABLE_SQL = '''
CREATE TABLE IF NOT EXISTS quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    line_no INTEGER NOT NULL,
    payload TEXT NOT NULL,
    errors TEXT NOT NULL,
    captured_at TEXT NOT NULL
)
'''


class Quarantine:
    '''Append-only store for rejected responses.'''

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.execute(TABLE_SQL)
        self.conn.commit()

    def add(self, line_no, payload, errors):
        captured = datetime.now(timezone.utc).isoformat(timespec='seconds')
        self.conn.execute(
            'INSERT INTO quarantine (line_no, payload, errors, captured_at) VALUES (?, ?, ?, ?)',
            (line_no, json.dumps(payload), json.dumps(errors), captured),
        )
        self.conn.commit()

    def count(self):
        row = self.conn.execute('SELECT COUNT(*) FROM quarantine').fetchone()
        return row[0] if row else 0

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
