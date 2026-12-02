"""
Tests for the play queue: navigation, folder queueing and drag reordering.
"""

import os
import shutil
import sys
import tempfile
import unittest

from PyQt6.QtWidgets import QApplication

from core.playlist_manager import PlaylistManager, natural_key
from ui.playlist_drawer import PlaylistDrawer

app = QApplication.instance() or QApplication(sys.argv)


def titles(mgr):
    return [item.title for item in mgr.items]


class TestNavigation(unittest.TestCase):
    def setUp(self):
        self.mgr = PlaylistManager()
        for name in ("E1.mkv", "E2.mkv", "E3.mkv"):
            self.mgr.add_item("C:/show/" + name)

    def test_playing_a_queued_item_does_not_duplicate_it(self):
        self.mgr.set_current(1)
        self.assertEqual(self.mgr.open_item("C:/show/E2.mkv"), 1)
        # Same file with the other slash style, as drag-and-drop and dialogs differ
        self.assertEqual(self.mgr.open_item(os.path.normpath("C:/show/E3.mkv")), 2)
        self.assertEqual(len(self.mgr.items), 3)

    def test_opening_a_new_file_appends_it_and_makes_it_current(self):
        self.assertEqual(self.mgr.open_item("C:/other/Movie.mkv"), 3)
        self.assertEqual(self.mgr.get_current().title, "Movie.mkv")

    def test_next_and_previous_walk_the_queue(self):
        self.mgr.set_current(0)
        self.assertEqual(self.mgr.next().title, "E2.mkv")
        self.assertEqual(self.mgr.next().title, "E3.mkv")
        self.assertIsNone(self.mgr.next())
        self.assertEqual(self.mgr.previous().title, "E2.mkv")

    def test_manual_skip_ignores_repeat_one(self):
        self.mgr.set_current(0)
        self.mgr.repeat_mode = PlaylistManager.REPEAT_ONE
        self.assertEqual(self.mgr.next().title, "E1.mkv")
        self.assertEqual(self.mgr.next(manual=True).title, "E2.mkv")

    def test_reorder_keeps_the_playing_item_current(self):
        self.mgr.set_current(0)
        self.mgr.reorder([self.mgr.items[2], self.mgr.items[0], self.mgr.items[1]])
        self.assertEqual(self.mgr.current_index, 1)
        self.assertEqual(self.mgr.next().title, "E2.mkv")


class TestFolderQueueing(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        for rel in ("Season 1/E10.mkv", "Season 1/E2.mkv", "Season 1/E1.mkv",
                    "Season 10/E1.mkv", "Season 2/E1.mkv", "Season 1/notes.txt", "Season 1/._E1.mkv"):
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").close()
        self.mgr = PlaylistManager()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def relative(self):
        return [os.path.relpath(i.uri, self.root).replace("\\", "/") for i in self.mgr.items]

    def test_natural_order(self):
        self.assertEqual(sorted(["E10", "e2", "E1"], key=natural_key), ["E1", "e2", "E10"])

    def test_folder_is_queued_in_episode_order(self):
        self.mgr.add_folder(self.root)
        self.assertEqual(self.relative(), [
            "Season 1/E1.mkv", "Season 1/E2.mkv", "Season 1/E10.mkv",
            "Season 2/E1.mkv", "Season 10/E1.mkv",
        ])

    def test_already_queued_files_join_the_block_without_duplicates(self):
        self.mgr.open_item(os.path.join(self.root, "Season 1", "E2.mkv"))
        self.mgr.add_folder(self.root)
        self.assertEqual(len(self.mgr.items), 5)
        self.assertEqual(self.mgr.current_index, 1)  # still E2, now in its place

    def test_insert_position(self):
        self.mgr.add_item("C:/x/Crossover.mkv")
        self.mgr.add_folder(os.path.join(self.root, "Season 2"), position=0)
        self.assertEqual(titles(self.mgr), ["E1.mkv", "Crossover.mkv"])


class TestDrawerReordering(unittest.TestCase):
    def setUp(self):
        self.mgr = PlaylistManager()
        for name in ("A1", "A2", "B1", "A3"):
            self.mgr.add_item(f"C:/tv/{name}.mkv")
        self.mgr.set_current(0)
        self.drawer = PlaylistDrawer(self.mgr)

    def move_row(self, source, dest):
        widget = self.drawer.list_widget
        widget.insertItem(dest, widget.takeItem(source))

    def test_moved_rows_stay_moved_after_a_refresh(self):
        self.move_row(2, 1)  # slot the crossover B1 between A1 and A2
        self.drawer._apply_widget_order()
        self.drawer.refresh_list()
        self.assertEqual(titles(self.mgr), ["A1.mkv", "B1.mkv", "A2.mkv", "A3.mkv"])
        self.assertIn("B1.mkv", self.drawer.list_widget.item(1).text())
        self.assertEqual(self.mgr.next().title, "B1.mkv")

    def test_files_dropped_from_explorer_land_at_the_drop_row(self):
        self.drawer._add_dropped_paths(["C:/tv/X2.mkv", "C:/tv/X1.mkv"], 1)
        self.assertEqual(titles(self.mgr), ["A1.mkv", "X1.mkv", "X2.mkv", "A2.mkv", "B1.mkv", "A3.mkv"])
        self.assertEqual(self.mgr.current_index, 0)


if __name__ == "__main__":
    unittest.main()
