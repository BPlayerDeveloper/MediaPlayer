"""Test package: keep test runs out of the user's real playlists and watch history."""

import os
import tempfile

os.environ.setdefault("BOOB_PLAYER_DATA_DIR", tempfile.mkdtemp(prefix="boob_tests_"))
