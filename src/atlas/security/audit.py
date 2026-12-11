"""Single-writer audit chain for local Atlas deployments."""

from __future__ import annotations

import hashlib
import hmac
import json
import os

from datetime import datetime, timezone
from pathlib import Path
from threading import RLock


GENESIS = "0" * 64


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest(body):
    return hashlib.sha256(
        canonical(body).encode("utf-8")
    ).hexdigest()


class AuditLog:

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else None
        self.events = []
        self._last_hash = GENESIS
        self._lock = RLock()

        if self.path is not None and self.path.exists():
            rows = self._read_file()
            head = self._verify_rows(rows)

            if head is None:
                raise ValueError("Invalid persisted audit chain")

            self.events = rows
            self._last_hash = head

    def _read_file(self):
        with self.path.open(encoding="utf-8") as source:
            return [json.loads(line) for line in source]

    @staticmethod
    def _verify_rows(rows):
        previous = GENESIS

        try:
            for index, item in enumerate(rows, 1):

                if not isinstance(item, dict):
                    return None

                body = {
                    k: v for k, v in item.items()
                    if k != "hash"
                }

                if (
                    body.get("previous_hash") != previous
                    or body.get("seq") != index
                ):
                    return None

                expected = digest(body)
                actual = item.get("hash")

                if not isinstance(actual, str):
                    return None

                if not hmac.compare_digest(expected, actual):
                    return None

                previous = actual

        except (ValueError, TypeError, KeyError):
            return None

        return previous

    def record(self, **event):

        if {"at", "seq", "previous_hash", "hash"} & event.keys():
            raise ValueError("Reserved audit field")

        with self._lock:

            body = {
                "at": datetime.now(timezone.utc).isoformat(),
                "seq": len(self.events) + 1,
                "previous_hash": self._last_hash,
                **event,
            }

            item = {**body, "hash": digest(body)}

            # Validate serialization before writing.
            serialized = canonical(item)
            item = json.loads(serialized)

            if self.path is not None:

                self.path.parent.mkdir(
                    parents=True, exist_ok=True
                )

                with self.path.open(
                    "a", encoding="utf-8"
                ) as target:

                    target.write(serialized + "\n")
                    target.flush()
                    os.fsync(target.fileno())

            self.events.append(item)
            self._last_hash = item["hash"]

            return json.loads(serialized)

    def verify(self):

        with self._lock:
            return (
                self._verify_rows(self.events)
                == self._last_hash
            )

    def verify_file(self):

        if self.path is None:
            raise ValueError("Audit path not configured")

        with self._lock:
            try:
                rows = self._read_file()

                return (
                    len(rows) == len(self.events)
                    and self._verify_rows(rows)
                    == self._last_hash
                )

            except (OSError, ValueError, TypeError):
                return False
