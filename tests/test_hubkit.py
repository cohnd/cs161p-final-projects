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
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hubkit import roster, uploads  # noqa: E402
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
            self.assertEqual(roster.public_name("Ada Lovelace King"), "Ada K.")
            self.assertEqual(roster.public_name("Ada K."), "Ada K.")
            self.assertIs(roster.find_by_name([roster.Student("Ada L.")], "ada lovelace").name, "Ada L.")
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


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.projects = os.path.join(self.dir, "projects")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def make_zip(self, entries):
        path = os.path.join(self.dir, "My Project.zip")
        with zipfile.ZipFile(path, "w") as zf:
            for name, text in entries.items():
                zf.writestr(name, text)
        return path

    def test_import_strips_wrapper_and_clutter(self):
        path = self.make_zip({
            "My Project/main.py": "print('hi')\n",
            "My Project/data/words.txt": "a\n",
            "My Project/__pycache__/main.cpython-312.pyc": "x",
            "__MACOSX/My Project/._main.py": "x",
            "My Project/.DS_Store": "x",
        })
        result = uploads.import_zip(path, "Ada L.", projects_dir=self.projects)
        self.assertEqual(result.folder, "zip-ada-l")
        self.assertEqual((result.files, result.py_files, result.dropped), (2, 1, 3))
        root = os.path.join(self.projects, "zip-ada-l")
        self.assertTrue(os.path.isfile(os.path.join(root, "main.py")))
        self.assertTrue(os.path.isfile(os.path.join(root, "data", "words.txt")))
        self.assertEqual(uploads.read_info(root)["zipFile"], "My Project.zip")
        info = scan.scan_project(root)
        self.assertEqual(info["entry"], "main.py")
        self.assertNotIn(uploads.INFO_FILE, [f["path"] for f in info["files"]])

    def test_reimport_replaces(self):
        uploads.import_zip(self.make_zip({"old.py": ""}), "Ada", projects_dir=self.projects)
        result = uploads.import_zip(self.make_zip({"new.py": ""}), "Ada", projects_dir=self.projects)
        self.assertTrue(result.replaced)
        self.assertEqual(sorted(os.listdir(os.path.join(self.projects, "zip-ada"))), [uploads.INFO_FILE, "new.py"])
        self.assertEqual(os.listdir(self.projects), ["zip-ada"])          # no staging folders left behind

    def test_rejects_unsafe_paths(self):
        path = self.make_zip({"../evil.py": ""})
        with self.assertRaises(uploads.UploadError):
            uploads.import_zip(path, "Ada", projects_dir=self.projects)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "evil.py")))


if __name__ == "__main__":
    unittest.main()
