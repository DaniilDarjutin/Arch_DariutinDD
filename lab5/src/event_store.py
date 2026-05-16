import json
from datetime import datetime, UTC

from db import get_connection


class EventStoreRepository:
    def append_event(self, aggregate_id, aggregate_type, event_type, event_version, payload):
        created_at = datetime.now(UTC).isoformat()
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO event_store (
                    aggregate_id,
                    aggregate_type,
                    event_type,
                    event_version,
                    payload,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    aggregate_id,
                    aggregate_type,
                    event_type,
                    event_version,
                    json.dumps(payload, ensure_ascii=True),
                    created_at,
                ),
            )
            event_id = cursor.lastrowid
        return {
            "id": event_id,
            "aggregate_id": aggregate_id,
            "aggregate_type": aggregate_type,
            "event_type": event_type,
            "event_version": event_version,
            "payload": payload,
            "created_at": created_at,
        }

    def load_events_for_aggregate(self, aggregate_id):
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT id, aggregate_id, aggregate_type, event_type, event_version, payload, created_at
                FROM event_store
                WHERE aggregate_id = ?
                ORDER BY id ASC
                """,
                (aggregate_id,),
            ).fetchall()
        return [self._row_to_event(row) for row in rows]

    def load_all_events(self):
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT id, aggregate_id, aggregate_type, event_type, event_version, payload, created_at
                FROM event_store
                ORDER BY id ASC
                """
            ).fetchall()
        return [self._row_to_event(row) for row in rows]

    @staticmethod
    def _row_to_event(row):
        return {
            "id": row["id"],
            "aggregate_id": row["aggregate_id"],
            "aggregate_type": row["aggregate_type"],
            "event_type": row["event_type"],
            "event_version": row["event_version"],
            "payload": json.loads(row["payload"]),
            "created_at": row["created_at"],
        }
