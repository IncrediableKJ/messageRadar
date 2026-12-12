"""Exercise real process death and the normal CLI in separate interpreters."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from radar.store import Store


class Restart(unittest.TestCase):
    def test_commit_survives_process_death(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "db"
            Store(path)
            for crash, expected in (("pre", 0), ("post", 1)):
                script = """
import os,sys
from radar.store import Store
store=Store(sys.argv[1])
with store.tx() as db:
    db.execute("INSERT OR REPLACE INTO meta VALUES('crash-check','saved')")
    if sys.argv[2]=='pre':os._exit(83)
os._exit(84)
"""
                run = subprocess.run([sys.executable, "-c", script, str(path), crash])
                self.assertEqual(run.returncode, 83 if crash == "pre" else 84)
                self.assertEqual(
                    len(Store(path).rows("select * from meta where k='crash-check'")),
                    expected,
                )

    def test_replay_inbox_cli(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "replay.db"
            for args in (
                ["replay", "--dest", str(path)],
                ["--db", str(path), "inbox", "list"],
            ):
                run = subprocess.run(
                    [sys.executable, "-m", "radar.cli", *args],
                    capture_output=True,
                    text=True,
                    check=True,
                )
            self.assertEqual(len(json.loads(run.stdout)), 6)
