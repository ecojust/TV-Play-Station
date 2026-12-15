"""Exercise the ZIP and integrity paths without distributing source assets."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_STORED

script = Path(__file__).resolve().parents[1] / "import-tiger.py"
spec = importlib.util.spec_from_file_location("tiger_importer", script)
tiger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tiger)


class TigerTVImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        self.out = self.root / "tiger.zip"
        hq = self.src / "assets-hq/arena/arena.glb"
        hq.parent.mkdir(parents=True)
        self.asset = b"fixture-raw-binary\0"
        hq.write_bytes(self.asset)
        self.html = b"<!doctype html><title>Fixture</title>"
        (self.src / "index.html").write_bytes(self.html)
        self.manifest = {"commit": "test", "files": {
            "assets-hq/arena/arena.glb": {"size": len(self.asset), "sha256": hashlib.sha256(self.asset).hexdigest()},
            "index.html": {"size": len(self.html), "git": hashlib.sha1(
                f"blob {len(self.html)}\0".encode() + self.html).hexdigest()},
        }}

    def invoke(self):
        with patch.object(tiger, "MANIFEST", self.manifest), patch.object(tiger, "dependencies", return_value=[]):
            tiger.build(self.src, self.out)

    def test_original_bytes_stored_and_manifest_at_root(self):
        self.invoke()
        with ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read("assets-hq/arena/arena.glb"), self.asset)
            self.assertEqual(z.getinfo("assets-hq/arena/arena.glb").compress_type, ZIP_STORED)
            self.assertEqual(z.read("index.html"), self.html)
            self.assertEqual(json.loads(z.read("tvpack.json"))["quality"], "original")
            self.assertEqual(json.loads(z.read("tvpack.json"))["id"], "wukong-tiger")
            self.assertIn("src/tiger-tv.js", z.namelist())

    def test_git_lfs_pointer_leaves_no_output(self):
        (self.src / "assets-hq/arena/arena.glb").write_text("version https://git-lfs.github.com/spec/v1")
        with self.assertRaisesRegex(ValueError, "LFS"):
            self.invoke()
        self.assertFalse(self.out.exists())

    def test_same_size_wrong_bytes_rejected(self):
        (self.src / "assets-hq/arena/arena.glb").write_bytes(b"x"*len(self.asset))
        with self.assertRaisesRegex(ValueError, "校验不符"):
            self.invoke()
        self.assertFalse(self.out.exists())

    def test_never_replaces_an_existing_output(self):
        self.out.write_bytes(b"user file")
        with self.assertRaisesRegex(ValueError, "不覆盖"):
            self.invoke()
        self.assertEqual(self.out.read_bytes(), b"user file")


if __name__ == "__main__":
    unittest.main()
