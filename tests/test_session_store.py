"""
Tests for saved playlists, recently watched and resume positions.
"""

import os
import shutil
import tempfile
import unittest

from core.session_store import (
    MAX_RECENT, PLAYLIST_RETENTION_SECS, SessionStore, resumable_position,
)

QUEUE = [{"uri": "C:/tv/A1.mkv", "title": "A1", "type": "file"},
         {"uri": "C:/tv/B1.mkv", "title": "B1", "type": "file"}]


class TestSessionStore(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.now = 1_000_000.0
        self.path = os.path.join(self.dir, "session.json")
        self.store = SessionStore(self.path, clock=lambda: self.now)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_playlists_survive_a_restart_and_expire_after_three_days(self):
        self.store.save_playlist("one", QUEUE, 1)
        reopened = SessionStore(self.path, clock=lambda: self.now)
        self.assertEqual(reopened.playlists()[0]["items"], QUEUE)
        self.now += PLAYLIST_RETENTION_SECS - 60
        self.assertEqual(len(self.store.playlists()), 1)
        self.now += 120
        self.assertEqual(self.store.playlists(), [])

    def test_unchanged_playlist_does_not_renew_its_expiry(self):
        self.store.save_playlist("one", QUEUE, 0)
        self.now += PLAYLIST_RETENTION_SECS - 60
        self.store.save_playlist("one", QUEUE, 0)  # autosave of an untouched queue
        self.now += 120
        self.assertEqual(self.store.playlists(), [])

    def test_identical_queues_are_kept_once(self):
        self.store.save_playlist("one", QUEUE, 0)
        self.store.save_playlist("two", QUEUE, 1)
        self.assertEqual([p["id"] for p in self.store.playlists()], ["two"])

    def test_recently_watched_is_newest_first_without_duplicates(self):
        for name in ("a", "b", "a"):
            self.now += 1
            self.store.record_watch(name, name, "file", 100, 1000)
        self.assertEqual([r["uri"] for r in self.store.recent()], ["a", "b"])
        for n in range(MAX_RECENT + 5):
            self.store.record_watch(f"f{n}", "x", "file", 100, 1000)
        self.assertEqual(len(self.store.recent()), MAX_RECENT)

    def test_resume_position_outlives_the_saved_queue(self):
        self.store.record_watch("C:/tv/B1.mkv", "B1", "file", 600, 1400, QUEUE, 1)
        self.assertEqual(self.store.last_session()["items"], QUEUE)
        self.now += PLAYLIST_RETENTION_SECS + 1
        last = self.store.last_session()
        self.assertEqual((last["position"], last["items"]), (600, []))

    def test_start_over_near_the_beginning_or_end(self):
        self.assertEqual(resumable_position(600, 1400), 600)
        self.assertEqual(resumable_position(2, 1400), 0)
        self.assertEqual(resumable_position(1395, 1400), 0)
        self.assertEqual(resumable_position(600, 0), 0)

    def test_corrupt_file_is_ignored(self):
        with open(self.path, "w") as fh:
            fh.write("{not json")
        self.assertEqual(self.store.recent(), [])
        self.store.record_watch("a", "a", "file", 100, 1000)
        self.assertEqual(len(self.store.recent()), 1)

    def test_clearing_history_also_forgets_the_resume_point(self):
        self.store.record_watch("a", "a", "file", 100, 1000)
        self.store.clear_recent()
        self.assertIsNone(self.store.last_session())


if __name__ == "__main__":
    unittest.main()
