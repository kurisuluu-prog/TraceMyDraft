"""Offline tests for the separate public-source and private-author distributions."""
from io import BytesIO
import json
import shutil
import subprocess
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from support import Case, ROOT, Invalid, sys, tempfile, Path
from common import digest
from demo import example
from export_bundle import UPSTREAM_LICENSE, UPSTREAM_SHA256, contents
from package_release import NAME, archive, files_for_release, validate


class Attribution(Case):
    def test_upgrade_docs_are_portable_but_community_files_stay_in_source(self):
        guides = {"CHANGELOG.md", "workflows/升级与兼容.md"}
        community = {"CODE_OF_CONDUCT.md", ".github/PULL_REQUEST_TEMPLATE.md"}
        source = files_for_release()
        self.assertTrue((guides | community).issubset(source))
        for mode in ("toolkit", "handoff"):
            with self.subTest(mode=mode):
                files = contents(self.book, mode)
                self.assertTrue(guides.issubset(files))
                self.assertTrue(community.isdisjoint(files))

    def test_notices_travel_with_the_tools(self):
        for mode in ("handoff", "toolkit"):
            files = contents(self.book, mode)
            self.assertEqual(digest(files[UPSTREAM_LICENSE]), UPSTREAM_SHA256)
            self.assertIn(b"2026 xianii", files[UPSTREAM_LICENSE])
            self.assertIn(b"TraceMyDraft contributors", files["LICENSE"])
            self.assertIn(b"v4.1.0", files["THIRD_PARTY_NOTICES.md"])
        self.first()
        self.assertEqual(set(contents(self.book, "reader")), {"目录.txt", "chapters/0001.md"})


class Distribution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = files_for_release()
        cls.packed = archive(cls.files)

    def test_demo_is_a_real_guarded_edit(self):
        with patch("http.client.HTTPSConnection", side_effect=AssertionError("no network")):
            data = example()
        self.assertTrue(data["demo"])
        first, left, right = data["chapters"][0]["versions"]
        self.assertEqual(right["source"], left["id"])
        self.assertEqual([i for i, (a, b) in enumerate(zip(left["text"], right["text"]), 1) if a != b], [6])
        self.assertEqual(len(right["notes"]), 2)
        self.assertEqual(sum(e["trace"].get("outcome") == "转向" for e in data["events"]), 2)

    def test_private_inclusions_and_tampering_are_rejected(self):
        for name in ("projects/ferry/project.json", "author/profile.json", ".inbox/notes.json",
                     ".cloud/payment.json", "output/my.html", "../book.md", "C:/outside",
                     "examples/private.html", "docs/assets/compare.png", "examples/demo.html"):
            with self.subTest(path=name), self.assertRaises(Invalid):
                validate({name: b"unreviewed", **{k:v for k,v in self.files.items() if k != name}})
        with self.assertRaises(Invalid):
            validate({"README.md": b"sk-" + b"fake" * 10, **{k:v for k,v in self.files.items() if k != "README.md"}})

    def test_archive_is_repeatable(self):
        self.assertEqual(archive(self.files), self.packed)
        with ZipFile(BytesIO(self.packed)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual({NAME + "/" + n for n in self.files}, set(z.namelist()))
            self.assertEqual([n for n in z.namelist() if n.endswith(".html")], [NAME + "/examples/demo.html"])

    def test_blank_start_and_dummy_private_files(self):
        with tempfile.TemporaryDirectory() as temp:
            with ZipFile(BytesIO(self.packed)) as z:
                z.extractall(temp)
            root = Path(temp) / NAME

            def run(*args):
                done = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=root,
                                      capture_output=True, timeout=50)
                self.assertEqual(done.returncode, 0, done.stderr)
                return json.loads(done.stdout)

            self.assertEqual(run("tools/check_state.py")["projects"], [])
            run("tools/bookshelf.py")
            self.assertFalse((root / "projects").exists())
            shelf = (root / "output/本机书架/index.html").read_text(encoding="utf8")
            self.assertIn("../../examples/demo.html", shelf)
            dummy = ("projects/private/project.json", "projects/private/journey/words.json",
                     "author/profile.json", ".inbox/input.json", ".env.local", "output/private.html",
                     "api.json", "draft.zip", "notes.txt", "personal.md", ".cloud/receipt.json")
            for name in dummy:
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("private-marker-never-publish", encoding="utf8")
            before = run("tools/package_release.py", "--check")
            self.assertEqual(before["sha256"], digest(self.packed))
            if shutil.which("git"):
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                result = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root,
                                        input=("\0".join((*dummy, "CHANGELOG.md", "CODE_OF_CONDUCT.md")) + "\0").encode(),
                                        check=True, capture_output=True)
                self.assertEqual(set(result.stdout.decode().strip("\0").split("\0")), set(dummy))
