"""
Unit tests for the desktop tools and the shared project scanner.

    python -m unittest discover tests
"""
import os
import shutil
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hubkit import roster  # noqa: E402
from hubkit.repos import parse_repo_url  # noqa: E402
from hubkit.shared import scan  # noqa: E402


class RepoUrlTests(unittest.TestCase):
    def test_forms(self):
        for text in ("https://github.com/Owner/Repo.git", "github.com/Owner/Repo",
                     "git@github.com:Owner/Repo.git", "Owner/Repo", "https://github.com/Owner/Repo/tree/main"):
            ref = parse_repo_url(text)
            self.assertIsNotNone(ref, text)
            self.assertEqual((ref.owner, ref.name), ("Owner", "Repo"), text)
            self.assertEqual(ref.web_url, "https://github.com/Owner/Repo")
            self.assertEqual(ref.folder_name, "Owner-Repo")

    def test_rejects_garbage(self):
        self.assertIsNone(parse_repo_url("not a url"))
        self.assertIsNone(parse_repo_url(""))


class RosterTests(unittest.TestCase):
    def test_round_trip_keeps_extra_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "students.csv")
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write("name,github_url,demo_video,walkthrough_video,section\n"
                        "Ada,https://github.com/ada/calc,https://youtu.be/x,,A\n")
            students = roster.load_roster(path)
            self.assertEqual(students[0].name, "Ada")
            self.assertEqual(students[0].repo.folder_name, "ada-calc")
            self.assertEqual(students[0].extra, {"section": "A"})
            roster.save_roster(students, path)
            self.assertEqual(roster.load_roster(path)[0].extra, {"section": "A"})


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(text))

    def test_project(self):
        self.write("main.py", """
            import os, numpy as np
            from helpers import greet
            import tkinter
            if __name__ == "__main__":
                greet(input("name? "))
        """)
        self.write("helpers.py", "def greet(n): print(n)\n")
        self.write("tests/test_main.py", "import pytest\n")
        self.write("requirements.txt", "numpy==1.26  # pinned\nrandom\n-r other.txt\n")
        self.write(".git/config", "ignored")
        info = scan.scan_project(self.dir)
        self.assertEqual(info["entry"], "main.py")
        self.assertEqual(info["imports"], ["numpy", "pytest"])      # helpers is local, os/tkinter stdlib
        self.assertEqual(info["requirements"], ["numpy==1.26", "random"])
        self.assertEqual([w["module"] for w in info["warnings"]], ["tkinter"])
        self.assertTrue(info["usesInput"])
        self.assertNotIn(".git/config", [f["path"] for f in info["files"]])

    def test_new_syntax_falls_back_to_regex(self):
        self.write("app.py", "import requests\nmatch = (\n")      # unparseable
        self.assertEqual(scan.scan_project(self.dir)["imports"], ["requests"])

    def test_notebook_magics(self):
        cells = scan.notebook_cells('{"cells": [{"cell_type": "code", "source": ["%matplotlib inline\\n", "x = 1"]}]}')
        self.assertEqual(cells, ["pass  # %matplotlib inline\nx = 1"])


if __name__ == "__main__":
    unittest.main()
