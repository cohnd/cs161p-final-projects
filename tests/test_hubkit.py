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

from hubkit import manifest, progress, roster, uploads, videos  # noqa: E402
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

    def test_web_server_warning(self):
        self.write("api.py", "from fastapi import FastAPI\napp = FastAPI()\n")
        self.assertEqual([w["module"] for w in scan.scan_project(self.dir)["warnings"]], ["fastapi"])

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



class VideoTests(unittest.TestCase):
    ID = "dQw4w9WgXcQ"
    URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    def test_canonical_forms(self):
        for form in (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "http://youtube.com/watch?v=dQw4w9WgXcQ&t=42s",
            "https://www.youtube.com/watch?feature=shared&v=dQw4w9WgXcQ",
            "https://m.youtube.com/watch?v=dQw4w9WgXcQ&list=PL123",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ?si=AbCdEf123",
            "youtu.be/dQw4w9WgXcQ",
            "https://www.youtube.com/shorts/dQw4w9WgXcQ",
            "https://www.youtube.com/live/dQw4w9WgXcQ?feature=share",
            "https://www.youtube.com/embed/dQw4w9WgXcQ",
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
            "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        ):
            self.assertEqual(videos.canonical(form), self.URL, form)
        for other in ("https://vimeo.com/123456789", "https://www.youtube.com/@channel",
                      "https://youtu.be/short", "https://drive.google.com/file/d/abc/view"):
            self.assertIsNone(videos.canonical(other), other)

    def find(self, text):
        return videos.find_videos(textwrap.dedent(text))

    def test_markdown_link_text(self):
        found = self.find("""
            ## Videos
            - [Code Demo](https://youtu.be/AAAAAAAAAAA)
            - [Code Walkthrough](https://www.youtube.com/watch?v=BBBBBBBBBBB)
        """)
        self.assertEqual(found.videos, {"demoVideo": "https://www.youtube.com/watch?v=AAAAAAAAAAA",
                                        "walkthroughVideo": "https://www.youtube.com/watch?v=BBBBBBBBBBB"})
        self.assertEqual(found.notes, [])

    def test_label_on_line_above_and_headings(self):
        found = self.find("""
            #Code Demo:
            https://youtu.be/AAAAAAAAAAA
            ## Walk-through
            Here I explain my code.
            https://youtu.be/BBBBBBBBBBB?si=x
        """)
        self.assertEqual(found.videos["demoVideo"][-11:], "AAAAAAAAAAA")
        self.assertEqual(found.videos["walkthroughVideo"][-11:], "BBBBBBBBBBB")

    def test_two_on_one_line(self):
        found = self.find("Demo: https://youtu.be/AAAAAAAAAAA | Walkthrough: https://youtu.be/BBBBBBBBBBB")
        self.assertEqual(found.videos["demoVideo"][-11:], "AAAAAAAAAAA")
        self.assertEqual(found.videos["walkthroughVideo"][-11:], "BBBBBBBBBBB")

    def test_unlabelled(self):
        two = self.find("Videos:\nhttps://youtu.be/AAAAAAAAAAA\nhttps://youtu.be/BBBBBBBBBBB\n")
        self.assertEqual(two.videos["demoVideo"][-11:], "AAAAAAAAAAA")
        self.assertEqual(len(two.notes), 1)
        one = self.find("My video: https://youtu.be/AAAAAAAAAAA\n")
        self.assertEqual(one.videos, {})
        self.assertEqual(len(one.notes), 1)

    def test_placeholders_find_nothing(self):
        found = self.find("## Videos\n- [Code Demo Not avalible yet](TBD)\n- Code Walkthrough (coming soon)\n")
        self.assertEqual((found.videos, found.notes), ({}, []))


class SharedVideoTests(unittest.TestCase):
    def student(self, demo="", walkthrough="same"):
        return roster.Student(name="Ada L.", github_url="", demo_video=demo, walkthrough_video=walkthrough)

    def test_demo_counts_as_walkthrough_until_readme_has_one(self):
        demo = "https://youtu.be/AAAAAAAAAAA"
        links, sources, _ = manifest.student_videos(self.student(), "Code Demo: %s\n" % demo)
        self.assertEqual(links["walkthroughVideo"], links["demoVideo"])
        self.assertEqual(sources["walkthroughVideo"], "demo")
        both = "Code Demo: %s\nCode Walkthrough: https://youtu.be/BBBBBBBBBBB\n" % demo
        links, sources, _ = manifest.student_videos(self.student(), both)
        self.assertIn("BBBBBBBBBBB", links["walkthroughVideo"])
        self.assertEqual(sources["walkthroughVideo"], "readme")

    def test_no_demo_means_no_walkthrough(self):
        links, _, _ = manifest.student_videos(self.student(), "")
        self.assertIsNone(links["walkthroughVideo"])


class FindReadmeTests(unittest.TestCase):
    def test_other_markdown_files_count(self):
        files = lambda *names: [(n, 1) for n in names]
        self.assertEqual(scan.find_readme(files("main.py", "README.md", "notes.md")), "README.md")
        self.assertEqual(scan.find_readme(files("main.py", "PROJECTREADME.md", "notes.md")), "PROJECTREADME.md")
        self.assertEqual(scan.find_readme(files("main.py", "CIS161 Final Project.md")), "CIS161 Final Project.md")
        self.assertEqual(scan.find_readme(files("a/README.md", "PROJECTREADME.md")), "a/README.md")
        self.assertIsNone(scan.find_readme(files("main.py", "requirements.txt")))


class NewestProjectTests(unittest.TestCase):
    def test_newer_wins_and_repository_wins_ties(self):
        by_id = {"repo": {"updated": "2026-12-02T10:00:00-08:00"},
                 "zip-a": {"updated": "2026-12-08T10:00:00-08:00"},
                 "old-zip": {"updated": "2026-12-01T10:00:00-08:00"},
                 "none": {"updated": None}}
        self.assertEqual(manifest.newest(by_id, ["repo", "zip-a"]), "zip-a")
        self.assertEqual(manifest.newest(by_id, ["repo", "old-zip"]), "repo")
        self.assertEqual(manifest.newest(by_id, ["none", "old-zip"]), "old-zip")
        self.assertEqual(manifest.newest(by_id, ["none"]), "none")
        self.assertIsNone(manifest.newest(by_id, []))


class ProgressTests(unittest.TestCase):
    def test_readme_status_lines(self):
        for text, state in (
            ("Status: Ready for review", "ready"),
            ("**Status:** ready to review", "ready"),
            ("## Project status - In progress", "in-progress"),
            ("Status: not ready yet", "in-progress"),
            ("## Status\n\nReady for Review!", "ready"),
            ("# My Game\nThis game has a status bar.", None),
            ("Status: (fill this in)", None),
        ):
            self.assertEqual(progress.readme_state(text), state, text)

    def test_code_state(self):
        stats = lambda **kw: dict({"statements": 0, "branches": 0, "functions": 0, "inputs": 0, "placeholders": 0}, **kw)
        self.assertEqual(progress.code_state(stats()), "just-started")
        self.assertEqual(progress.code_state(stats(statements=3)), "just-started")           # welcome banner
        self.assertEqual(progress.code_state(stats(statements=6, inputs=2)), "in-progress")
        self.assertEqual(progress.code_state(stats(statements=30)), "in-progress")

    def test_scanner_counts_real_work(self):
        stub = scan.code_stats('"""Docs."""\nimport os\ndef main():\n    print("Welcome!")\nif __name__ == "__main__":\n    main()\n')
        self.assertEqual((stub["statements"], stub["branches"], stub["inputs"]), (3, 0, 0))
        real = scan.code_stats("while True:\n    x = input('> ')\n    if x == 'q':\n        break\n")
        self.assertEqual((real["branches"], real["inputs"]), (2, 1))

    def test_precedence(self):
        project = {"codeStats": {"statements": 0, "branches": 0, "functions": 0, "inputs": 0, "placeholders": 0}}
        self.assertEqual(progress.project_status("", "", project), {"state": "just-started", "source": "code"})
        self.assertEqual(progress.project_status("", "Status: Ready for review", project)["source"], "readme")
        self.assertEqual(progress.project_status("in progress", "Status: Ready for review", project),
                         {"state": "in-progress", "source": "roster"})
        self.assertIsNone(progress.project_status("", "", None))


if __name__ == "__main__":
    unittest.main()
