"""
BOOB Player - Session Store
Persists saved play queues (kept for 3 days), recently watched items with their
positions, and the state to resume after the app is closed.
"""

import json
import os
import time
from typing import Any, Dict, List, Optional

PLAYLIST_RETENTION_SECS = 3 * 24 * 60 * 60
MAX_PLAYLISTS = 30
MAX_RECENT = 30
# A position is only worth resuming if it is past the first seconds and not at the end
MIN_RESUME_SECS = 5.0
END_MARGIN_SECS = 10.0
END_FRACTION = 0.95


def default_data_dir() -> str:
    """Per-user data folder (BOOB_PLAYER_DATA_DIR overrides it, e.g. for tests)."""
    override = os.environ.get("BOOB_PLAYER_DATA_DIR")
    if override:
        return override
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "BOOBPlayer")


def resumable_position(position: float, duration: float) -> float:
    """Return the position to resume from, or 0.0 to start from the beginning."""
    if duration <= 0 or position < MIN_RESUME_SECS:
        return 0.0
    if position >= duration - END_MARGIN_SECS or position >= duration * END_FRACTION:
        return 0.0
    return float(position)


class SessionStore:
    """
    Small JSON store. Every operation re-reads the file, so two running players do not
    wipe each other's history, and writes are atomic. Storage errors never reach playback.
    """

    def __init__(self, path: Optional[str] = None, clock=time.time):
        self.path = path or os.path.join(default_data_dir(), "session.json")
        self._clock = clock

    # ------------------------------------------------------------------ file I/O
    def _load(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        try:
            with open(self.path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, ValueError):
            pass
        for key in ("playlists", "recent"):
            if not isinstance(data.get(key), list):
                data[key] = []
        if not isinstance(data.get("last"), dict):
            data["last"] = None
        cutoff = self._clock() - PLAYLIST_RETENTION_SECS
        data["playlists"] = [p for p in data["playlists"] if p.get("saved_at", 0) >= cutoff]
        if data["last"] and data["last"].get("saved_at", 0) < cutoff:
            data["last"]["items"] = []  # the queue expires; the resume position does not
        return data

    def _write(self, data: Dict[str, Any]) -> bool:
        tmp = f"{self.path}.{os.getpid()}.tmp"
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False

    # ------------------------------------------------------------------ saved play queues
    def save_playlist(self, playlist_id: str, items: List[dict], current_index: int):
        """Create or update one saved queue. Unchanged queues keep their original time."""
        if not items:
            return
        data = self._load()
        existing = next((p for p in data["playlists"] if p.get("id") == playlist_id), None)
        if existing and existing.get("items") == items and existing.get("current_index") == current_index:
            return
        entry = {"id": playlist_id, "saved_at": self._clock(), "items": items, "current_index": current_index}
        others = [p for p in data["playlists"] if p.get("id") != playlist_id and p.get("items") != items]
        data["playlists"] = [entry] + others[: MAX_PLAYLISTS - 1]
        self._write(data)

    def playlists(self) -> List[dict]:
        """Saved queues from the last 3 days, newest first."""
        return sorted(self._load()["playlists"], key=lambda p: p.get("saved_at", 0), reverse=True)

    def clear_playlists(self):
        data = self._load()
        data["playlists"] = []
        self._write(data)

    # ------------------------------------------------------------------ recently watched / resume
    def record_watch(self, uri: str, title: str, item_type: str, position: float, duration: float,
                     queue: Optional[List[dict]] = None, current_index: int = -1):
        """Move `uri` to the top of Recently Watched and make it the thing to resume."""
        if not uri:
            return
        data = self._load()
        entry = {
            "uri": uri, "title": title, "type": item_type,
            "position": round(float(position), 2), "duration": round(float(duration), 2),
            "saved_at": self._clock(),
        }
        data["recent"] = [entry] + [r for r in data["recent"] if r.get("uri") != uri]
        del data["recent"][MAX_RECENT:]
        data["last"] = dict(entry, items=list(queue or []), current_index=current_index)
        self._write(data)

    def recent(self) -> List[dict]:
        return self._load()["recent"]

    def last_session(self) -> Optional[dict]:
        return self._load()["last"]

    def clear_recent(self):
        data = self._load()
        data["recent"] = []
        data["last"] = None
        self._write(data)
