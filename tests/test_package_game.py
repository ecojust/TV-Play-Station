import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from zipfile import ZipFile

p = Path(__file__).resolve().parents[1] / "tools" / "package_game.py"
spec = importlib.util.spec_from_file_location("package_game", p)
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class GameZipTest(unittest.TestCase):
    def build(self, dest, game="3d-fps", extra=None):
        with ZipFile(dest, "w") as z:
            z.writestr("index.html", "<!doctype html><title>TEST</title>")
            z.writestr("tvpack.json", json.dumps({"id": game, "version": 1, "quality": "original"}))
            if extra:
                z.writestr(extra, b"bad")

    def test_both_packers_and_manifest(self):
        for name, script in [("3d-fps", "build-pack.py"), ("wukong-tiger", "import-tiger.py")]:
            self.assertTrue(pack.command(name, Path("original"), Path("out.zip"))[1].endswith(script))
            with tempfile.TemporaryDirectory() as temp:
                zip = Path(temp) / "out.zip"
                self.build(zip, name)
                self.assertEqual(pack.validate(zip, name)[0], 2)
                with self.assertRaises(ValueError):
                    pack.validate(zip, next(g for g in pack.GAMES if g != name))

    def test_zip_rejects_traversal_and_nested_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            zip = Path(temp) / "out.zip"
            self.build(zip, extra="../escape")
            with self.assertRaises(ValueError):
                pack.validate(zip, "3d-fps")
            with ZipFile(zip, "w") as z:
                z.writestr("folder/index.html", "nested")
                z.writestr("folder/tvpack.json", "{}")
            with self.assertRaises(KeyError):
                pack.validate(zip, "3d-fps")

    def test_all_discovers_both_sources_and_preflights_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for d in pack.SOURCE_NAMES.values():
                (root / d).mkdir()
            args = SimpleNamespace(game="all", source=None, output=None, source_root=root,
                                   wukong_source=None, ironline_source=None, output_dir=root / "out")
            jobs = pack.jobs_for(args)
            self.assertEqual([j[0] for j in jobs], ["wukong-tiger", "3d-fps"])
            self.assertEqual([j[1].name for j in jobs], ["wukong-tiger-engine", "3d-fps"])
            jobs[0][2].parent.mkdir()
            jobs[0][2].write_text("old release")
            with self.assertRaises(ValueError):
                pack.jobs_for(args)
            self.assertEqual(jobs[0][2].read_text(), "old release")

    def test_all_only_publishes_after_both_validate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            jobs = [(g, root, root / f"{g}-tv-original.zip") for g in pack.GAMES]
            def no_second(cmd, check):
                if "--output" not in cmd:
                    raise subprocess.CalledProcessError(1, cmd)
                self.build(Path(cmd[cmd.index("--output") + 1]), "wukong-tiger")
            with patch.object(pack.subprocess, "run", side_effect=no_second):
                with self.assertRaises(subprocess.CalledProcessError):
                    pack.package(jobs)
            self.assertEqual(list(root.iterdir()), [])

            def both(cmd, check):
                if "--output" in cmd:
                    self.build(Path(cmd[cmd.index("--output") + 1]), "wukong-tiger")
                else:
                    self.build(Path(cmd[-2]), "3d-fps")
            with patch.object(pack.subprocess, "run", side_effect=both):
                result = pack.package(jobs)
            self.assertEqual([r[0] for r in result], [j[2] for j in jobs])
            for g, _, path in jobs:
                self.assertEqual(pack.validate(path, g)[0], 2)


if __name__ == "__main__":
    unittest.main()
