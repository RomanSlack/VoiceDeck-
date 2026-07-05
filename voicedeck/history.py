"""Persistent transcript history.

Every completed transcript is appended to a JSONL file as soon as it is
produced, before it can be overwritten in the UI. This is the recovery
safety net: even if a transcript is never copied, it is on disk.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import platformdirs


@dataclass
class HistoryEntry:
    """A single stored transcript."""

    timestamp: str  # ISO 8601, seconds precision
    source: str  # "record" or "hotmic"
    text: str


class TranscriptHistory:
    """Append-only-ish store of past transcripts backed by a JSONL file.

    Each line is one JSON object: {"timestamp", "source", "text"}.
    Reads tolerate malformed/partial lines so a single bad write never
    makes the whole history unreadable.
    """

    def __init__(self, path: Optional[Path] = None):
        if path is None:
            path = Path(platformdirs.user_data_dir("VoiceDeck")) / "history.jsonl"
        self.path = path

    def append(self, text: str, source: str = "record") -> None:
        """Append a transcript. Never raises; failures are swallowed so the
        UI flow is never interrupted by a logging problem."""
        text = (text or "").strip()
        if not text:
            return
        entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "source": source,
            "text": text,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def load(self) -> list[HistoryEntry]:
        """Return all entries, newest first. Missing file yields []."""
        if not self.path.exists():
            return []
        entries: list[HistoryEntry] = []
        try:
            with self.path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    entries.append(
                        HistoryEntry(
                            timestamp=obj.get("timestamp", ""),
                            source=obj.get("source", ""),
                            text=obj.get("text", ""),
                        )
                    )
        except Exception:
            pass
        entries.reverse()
        return entries

    def delete(self, entry: HistoryEntry) -> None:
        """Remove the first stored entry matching this one (by all fields)."""
        remaining = [e for e in self.load()]  # newest first
        target_key = (entry.timestamp, entry.source, entry.text)
        kept = []
        removed = False
        for e in reversed(remaining):  # back to on-disk (oldest first) order
            if not removed and (e.timestamp, e.source, e.text) == target_key:
                removed = True
                continue
            kept.append(e)
        self._rewrite(kept)

    def clear(self) -> None:
        """Delete the entire history file."""
        try:
            self.path.unlink(missing_ok=True)
        except Exception:
            pass

    def _rewrite(self, entries_oldest_first: list[HistoryEntry]) -> None:
        """Rewrite the file atomically from a list in on-disk (oldest first) order."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".jsonl.tmp")
            with tmp.open("w", encoding="utf-8") as f:
                for e in entries_oldest_first:
                    f.write(
                        json.dumps(
                            {
                                "timestamp": e.timestamp,
                                "source": e.source,
                                "text": e.text,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            tmp.replace(self.path)
        except Exception:
            pass
