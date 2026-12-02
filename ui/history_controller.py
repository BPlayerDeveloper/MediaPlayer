"""
BOOB Player - History Controller
Connects the session store to the main window: autosaves the play queue and the
playback position, and provides the Restore Playlist / Recently Watched /
Resume Last Playback menu items.
"""

import os
import time
import uuid
from typing import Optional

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QAction, QKeySequence

from core.playlist_manager import PlaylistItem
from core.session_store import SessionStore, resumable_position

AUTOSAVE_MS = 5000


def format_time(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def menu_text(text: str, limit: int = 70) -> str:
    """Shorten long names and stop '&' being read as a menu mnemonic."""
    text = text if len(text) <= limit else text[: limit - 1] + "…"
    return text.replace("&", "&&")


class HistoryController(QObject):
    def __init__(self, window, store: Optional[SessionStore] = None):
        super().__init__(window)
        self.window = window
        self.store = store or SessionStore()
        self._playlist_id = uuid.uuid4().hex
        self._now_playing: Optional[tuple] = None  # (uri, title, item_type)
        self.timer = QTimer(self)
        self.timer.setInterval(AUTOSAVE_MS)
        self.timer.timeout.connect(self.autosave)
        self.timer.start()

    # ------------------------------------------------------------------ capture
    def _queue(self) -> list:
        return [{"uri": i.uri, "title": i.title, "type": i.item_type} for i in self.window.playlist_mgr.items]

    def started(self, uri: str, title: str, item_type: str):
        """Call when new media starts loading (after capture() of the previous one)."""
        self._now_playing = (uri, title or os.path.basename(uri.rstrip("\\/")) or uri, item_type)

    def stopped(self):
        """Call before playback is stopped, so the position survives the reset."""
        self.capture()
        self._now_playing = None

    def capture(self):
        """Record the current position of whatever is playing."""
        if not self._now_playing:
            return
        uri, title, item_type = self._now_playing
        engine = self.window.engine
        try:
            position = float(engine.get_current_pts() or 0.0)
            duration = float(engine.get_duration() or 0.0)
        except Exception:
            return
        live = item_type == "iptv" or (item_type == "url" and duration <= 0)
        if live:
            position = duration = 0.0
        elif duration <= 0 or position < 0.5:
            return  # still loading (or failed): keep what was saved before
        self.store.record_watch(uri, title, item_type, position, duration,
                                self._queue(), self.window.playlist_mgr.current_index)

    def save_playlist(self):
        """Save the queue under this session's entry (single files are not worth keeping)."""
        if len(self.window.playlist_mgr.items) >= 2:
            self.store.save_playlist(self._playlist_id, self._queue(), self.window.playlist_mgr.current_index)

    def new_playlist_session(self):
        """Keep the queue as it is now, then save later changes as a separate entry."""
        self.save_playlist()
        self._playlist_id = uuid.uuid4().hex

    def autosave(self):
        self.save_playlist()
        self.capture()

    # ------------------------------------------------------------------ menus
    def build_menus(self, file_menu, before_action):
        resume = QAction("▶ &Resume Last Playback", self.window)
        resume.setShortcut(QKeySequence("Ctrl+R"))
        resume.triggered.connect(self.resume_last)
        file_menu.insertAction(before_action, resume)
        self.window.addAction(resume)

        from PyQt6.QtWidgets import QMenu
        self.recent_menu = QMenu("🕘 Recently &Watched", self.window)
        self.recent_menu.aboutToShow.connect(self._fill_recent_menu)
        file_menu.insertMenu(before_action, self.recent_menu)

        self.restore_menu = QMenu("📑 Restore &Playlist", self.window)
        self.restore_menu.aboutToShow.connect(self._fill_restore_menu)
        file_menu.insertMenu(before_action, self.restore_menu)
        file_menu.insertSeparator(before_action)

    def _add(self, menu, text: str, slot=None):
        action = menu.addAction(text)
        if slot is None:
            action.setEnabled(False)
        else:
            action.triggered.connect(lambda _checked=False: slot())
        return action

    def _fill_recent_menu(self):
        menu = self.recent_menu
        menu.clear()
        entries = self.store.recent()
        if not entries:
            self._add(menu, "Nothing watched yet")
            return
        for entry in entries[:20]:
            label = menu_text(entry.get("title") or entry.get("uri", ""))
            position = resumable_position(entry.get("position", 0), entry.get("duration", 0))
            if position:
                label += f"   [{format_time(position)} / {format_time(entry.get('duration', 0))}]"
            self._add(menu, label, lambda e=entry: self.play_entry(e))
        menu.addSeparator()
        self._add(menu, "Clear Recently Watched", self.store.clear_recent)

    def _fill_restore_menu(self):
        menu = self.restore_menu
        menu.clear()
        self.save_playlist()
        saved = self.store.playlists()
        if not saved:
            self._add(menu, "No playlists saved in the last 3 days")
            return
        for playlist in saved:
            items = playlist.get("items", [])
            when = time.strftime("%a %d %b %H:%M", time.localtime(playlist.get("saved_at", 0)))
            first = items[0].get("title", "") if items else ""
            self._add(menu, f"{when} — {len(items)} items — {menu_text(first, 45)}",
                      lambda p=playlist: self.restore_playlist(p))
        menu.addSeparator()
        self._add(menu, "Delete Saved Playlists", self.store.clear_playlists)

    # ------------------------------------------------------------------ restore / resume
    def _load_queue(self, entries: list, current_index: int):
        mgr = self.window.playlist_mgr
        mgr.clear()
        mgr.items = [PlaylistItem(title=e.get("title", ""), uri=e["uri"], item_type=e.get("type", "file"))
                     for e in entries if e.get("uri")]
        mgr.current_index = current_index if 0 <= current_index < len(mgr.items) else -1
        self.window.playlist_drawer.refresh_list()

    def restore_playlist(self, playlist: dict):
        """Replace the queue with a saved one. The queue being replaced is saved first."""
        self.new_playlist_session()
        self._load_queue(playlist.get("items", []), playlist.get("current_index", -1))
        self.window.playlist_dock.show()
        self.window.show_toast(f"Restored playlist ({len(self.window.playlist_mgr.items)} items)")

    def play_entry(self, entry: dict):
        """Play a recently watched item from where it was left."""
        uri = entry.get("uri", "")
        if not uri:
            return
        if "://" not in uri and not os.path.exists(uri):
            self.window.show_toast(f"File not found: {os.path.basename(uri)}")
            return
        position = resumable_position(entry.get("position", 0), entry.get("duration", 0))
        self.window.resume_media(uri, entry.get("title", ""), entry.get("type", "file"), position)
        if position:
            self.window.show_toast(f"Resumed at {format_time(position)}")

    def resume_last(self):
        last = self.store.last_session()
        if not last:
            self.window.show_toast("Nothing to resume")
            return
        if len(last.get("items") or []) >= 2:
            self.new_playlist_session()
            self._load_queue(last["items"], last.get("current_index", -1))
        self.play_entry(last)

    def announce_resume(self):
        """On start-up, mention that the previous playback can be resumed."""
        last = self.store.last_session()
        if last and not self._now_playing:
            position = resumable_position(last.get("position", 0), last.get("duration", 0))
            at = f" at {format_time(position)}" if position else ""
            self.window.show_toast(f"Press Ctrl+R to resume {last.get('title', '')[:60]}{at}")
