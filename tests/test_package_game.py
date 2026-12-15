import importlib.util
import json
from pathlib import Path
import tempfile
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


if __name__ == "__main__":
    unittest.main()
