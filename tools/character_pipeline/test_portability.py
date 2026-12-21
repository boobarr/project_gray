"""End-to-end check in a disposable copy with no previous outputs or game install."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from build import OUTPUT, compile_all, encoded
from definition import ROOT, read_json


class PortabilityTest(unittest.TestCase):
    def check(self, success):
        run = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(self.pipeline / "check.ps1"), "-Write"],
            cwd=self.workspace, text=True, capture_output=True, timeout=150,
        )
        self.assertEqual(run.returncode, 0 if success else 1, run.stdout + run.stderr)
        if not success:
            self.assertFalse(self.published.exists(), "A failed run published output")
        return run

    def test_fresh_copy(self):
        scratch = OUTPUT.parent.resolve()
        self.assertEqual(scratch.parent, ROOT.parent)
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="character check ", dir=scratch) as folder:
            self.workspace = Path(folder)
            self.pipeline = self.workspace / "tools" / ROOT.name
            self.published = self.workspace / "tools/out/characters"
            shutil.copytree(ROOT, self.pipeline, ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("golden_prompts.json", "validate_sprites.ps1", "GODOT_VERSION"):
                shutil.copyfile(ROOT.parent / name, self.pipeline.parent / name)

            guide = self.pipeline / "reference/guides/tall_bible_front.png"
            original = guide.read_bytes()
            guide.write_bytes(b"damaged")
            self.assertIn("Reference changed", self.check(False).stderr)
            guide.write_bytes(original)

            person = read_json(self.pipeline / "characters/bram.json")
            person.update(id="portability_example", name="Example", art={"seed": 281, "overrides": {}})
            person["soul"] = {"pride": "polished_buckle", "humility": "plain_wooden_buttons"}
            sample = self.pipeline / "characters/portability_example.json"
            self.assertFalse(sample.exists())
            sample.write_text(json.dumps(person), encoding="utf-8")
            self.assertIn("Cannot select both", self.check(False).stderr)

            person["soul"] = {"wrath": "knotted_red_scarf", "kindness": "daisy_chain"}
            sample.write_text(json.dumps(person), encoding="utf-8")
            expected = compile_all()
            self.assertEqual(self.check(True).stdout.count("wrote "), len(expected) + 1)
            self.assertEqual(self.check(True).stdout.count("reused "), len(expected) + 1)
            for bundle in expected:
                path, = (self.published / bundle["profile"]["id"]).glob("*/character.json")
                self.assertEqual(path.read_bytes(), encoded(bundle))
            path, = (self.published / person["id"]).glob("*/character.json")
            self.assertEqual(read_json(path)["profile"]["soul"], person["soul"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
