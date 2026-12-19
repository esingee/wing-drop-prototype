"""Prototype state in SQLite: one table per entity, rows stored as JSON."""
import json
import sqlite3

TABLES = ("hostel", "persona", "historical_order", "drop_", "drop_order", "friends_group",
          "rider_batch", "economics_snapshot", "mcp_call_log", "meta")


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        for t in TABLES:
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY, json TEXT)")

    def put(self, table: str, key, value):
        self.db.execute(f"INSERT OR REPLACE INTO {table} VALUES (?, ?)", (str(key), json.dumps(value)))
        self.db.commit()

    def all(self, table: str) -> list:
        return [json.loads(r[0]) for r in self.db.execute(f"SELECT json FROM {table} ORDER BY rowid")]

    def get(self, table: str, key):
        row = self.db.execute(f"SELECT json FROM {table} WHERE id=?", (str(key),)).fetchone()
        return json.loads(row[0]) if row else None

    def clear(self, *tables):
        for t in tables or TABLES:
            self.db.execute(f"DELETE FROM {t}")
        self.db.commit()
