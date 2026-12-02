"""
BOOB Player - Playlist & Queue Manager
Supports individual video/audio files, network URLs, IPTV channels, and multi-reel DCP packages.
"""

import os
import random
import re
from dataclasses import dataclass
from typing import List, Optional, Callable


@dataclass
class PlaylistItem:
    title: str
    uri: str
    item_type: str = "file"  # "file", "url", "dcp", "iptv"
    duration: float = 0.0
    extra_data: Optional[dict] = None


# Extensions picked up when a whole folder is queued
MEDIA_EXTENSIONS = (
    ".mp4", ".m4v", ".mkv", ".avi", ".mov", ".webm", ".ts", ".m2ts", ".mts", ".wmv", ".flv",
    ".mpg", ".mpeg", ".mxf", ".av2", ".obu", ".mp3", ".flac", ".wav", ".m4a",
)


def natural_key(text: str):
    """Sort key that orders embedded numbers numerically: E2 before E10."""
    return [(0, int(part), "") if part.isdecimal() else (1, 0, part.casefold())
            for part in re.split(r"(\d+)", text) if part]


def _uri_key(uri: str) -> str:
    """Comparison key so the same file matches whatever slash or case style it arrived with."""
    if "://" in uri:
        return uri
    return os.path.normcase(os.path.abspath(uri))


def scan_folder(folder: str) -> List[tuple]:
    """
    Return [(path, item_type), ...] for a folder in playback order: each directory's files in
    natural order, then its sub-folders in natural order. A DCP package is one "dcp" entry.
    """
    from core.dcp_parser import DCPParser
    found: List[tuple] = []
    for root, dirs, files in os.walk(folder):
        if DCPParser.is_dcp_folder(root):
            found.append((root, "dcp"))
            dirs[:] = []
            continue
        dirs.sort(key=natural_key)
        for name in sorted(files, key=natural_key):
            if name.lower().endswith(MEDIA_EXTENSIONS) and not name.startswith("._"):
                found.append((os.path.join(root, name), "file"))
    return found


class PlaylistManager:
    REPEAT_OFF = 0
    REPEAT_ALL = 1
    REPEAT_ONE = 2

    def __init__(self):
        self.items: List[PlaylistItem] = []
        self.current_index: int = -1
        self.repeat_mode: int = self.REPEAT_OFF
        self.shuffle_enabled: bool = False
        self._history: List[int] = []

    def add_item(self, uri: str, title: str = "", item_type: str = "file", extra: dict = None) -> PlaylistItem:
        if not title:
            if item_type == "dcp":
                title = f"[DCP] {os.path.basename(uri.rstrip(r'\/'))}"
            elif item_type == "url":
                title = uri
            else:
                title = os.path.basename(uri)

        item = PlaylistItem(title=title, uri=uri, item_type=item_type, extra_data=extra or {})
        self.items.append(item)
        return item

    def open_item(self, uri: str, title: str = "", item_type: str = "file") -> int:
        """
        Make `uri` the current item because it is being played. An item that is already
        queued is reused (never appended a second time); otherwise it is added at the end.
        """
        key = _uri_key(uri)
        current = self.get_current()
        if current is not None and _uri_key(current.uri) == key:
            return self.current_index
        for index, item in enumerate(self.items):
            if _uri_key(item.uri) == key:
                self.current_index = index
                break
        else:
            self.add_item(uri, title, item_type)
            self.current_index = len(self.items) - 1
        self._history.append(self.current_index)
        return self.current_index

    def add_folder(self, folder: str, position: Optional[int] = None) -> List[PlaylistItem]:
        """
        Queue every media file in `folder` as one block in natural order (at `position`, or at
        the end). Files that were already queued move into their place in the block.
        """
        entries = scan_folder(folder)
        if not entries:
            return []
        current = self.get_current()
        queued = {}
        for item in self.items:
            queued.setdefault(_uri_key(item.uri), item)

        block: List[PlaylistItem] = []
        for path, item_type in entries:
            item = queued.get(_uri_key(path))
            if item is None:
                item = self.add_item(path, "", item_type)
                self.items.pop()
            block.append(item)

        position = len(self.items) if position is None else max(0, min(position, len(self.items)))
        moved = {id(item) for item in block}
        before = [i for i in self.items[:position] if id(i) not in moved]
        after = [i for i in self.items[position:] if id(i) not in moved]
        self.items = before + block + after
        self._follow(current)
        return block

    def insert_item(self, position: int, uri: str, title: str = "", item_type: str = "file") -> PlaylistItem:
        """Add an item at a given row without losing track of the playing item."""
        current = self.get_current()
        item = self.add_item(uri, title, item_type)
        self.items.pop()
        self.items.insert(max(0, min(position, len(self.items))), item)
        self._follow(current)
        return item

    def reorder(self, new_items: List[PlaylistItem]):
        """Adopt a new ordering of the queue; the playing item stays the current one."""
        current = self.get_current()
        self.items = list(new_items)
        self._follow(current)

    def _follow(self, current: Optional[PlaylistItem]):
        # Identity, not equality: two entries for the same file are still distinct
        self.current_index = next((i for i, item in enumerate(self.items) if item is current), -1)
        self._history.clear()

    def remove_item(self, index: int):
        if 0 <= index < len(self.items):
            del self.items[index]
            if self.current_index >= len(self.items):
                self.current_index = len(self.items) - 1
            elif index < self.current_index:
                self.current_index -= 1

    def clear(self):
        self.items.clear()
        self.current_index = -1
        self._history.clear()

    def get_current(self) -> Optional[PlaylistItem]:
        if 0 <= self.current_index < len(self.items):
            return self.items[self.current_index]
        return None

    def set_current(self, index: int) -> Optional[PlaylistItem]:
        if 0 <= index < len(self.items):
            self.current_index = index
            self._history.append(index)
            return self.items[index]
        return None

    def next(self, manual: bool = False) -> Optional[PlaylistItem]:
        """Advance the queue. A manual skip moves on even when "Repeat: One" is set."""
        if not self.items:
            return None

        if self.repeat_mode == self.REPEAT_ONE and self.current_index != -1 and not manual:
            return self.items[self.current_index]

        if self.shuffle_enabled and len(self.items) > 1:
            idx = random.randint(0, len(self.items) - 1)
            # Try to avoid immediate repeat if possible
            if idx == self.current_index:
                idx = (idx + 1) % len(self.items)
            self.current_index = idx
            self._history.append(idx)
            return self.items[idx]

        next_idx = self.current_index + 1
        if next_idx >= len(self.items):
            if self.repeat_mode == self.REPEAT_ALL:
                next_idx = 0
            else:
                return None

        self.current_index = next_idx
        self._history.append(next_idx)
        return self.items[next_idx]

    def previous(self, manual: bool = False) -> Optional[PlaylistItem]:
        if not self.items:
            return None

        if self.repeat_mode == self.REPEAT_ONE and self.current_index != -1 and not manual:
            return self.items[self.current_index]

        prev_idx = self.current_index - 1
        if prev_idx < 0:
            if self.repeat_mode == self.REPEAT_ALL:
                prev_idx = len(self.items) - 1
            else:
                prev_idx = 0

        self.current_index = prev_idx
        self._history.append(prev_idx)
        return self.items[prev_idx]

    def cycle_repeat_mode(self) -> int:
        self.repeat_mode = (self.repeat_mode + 1) % 3
        return self.repeat_mode

    def toggle_shuffle(self) -> bool:
        self.shuffle_enabled = not self.shuffle_enabled
        return self.shuffle_enabled
