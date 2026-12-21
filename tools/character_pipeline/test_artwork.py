"""Replay the registered art and compare isolated defects offline."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from artwork import sources
from artwork.measure import PROFILES, scan
from artwork.review import MASK, PURSE, ROSE, compare, targets
from audit_props import publish
from build import compile_all, digest
from compare_art import audit, propose
from definition import PHASES, ROOT, read_json
from guides import CACHE, png
from hand_props import BASKET
from turnaround import make_plan

FRONT = tuple("walk_front_" + p for p in PHASES)
REAR = tuple("walk_rear_" + p for p in PHASES)
TRIAL = sources.TRIAL


class ArtworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(work.cleanup)
        cls.temp = Path(work.name)
        cls.bundles = {b["profile"]["id"]: b for b in compile_all()}
        cls.paths, cls.results = {}, {}
        with patch("compare_art.CACHE", cls.temp / "cache"), \
                patch("artwork.sources.Workstation", side_effect=AssertionError("Unexpected workstation")), \
                patch("visibility.worker.Workstation", side_effect=AssertionError("Unexpected render")):
            for name, policy in (("nell", "combined"), ("nell", "turnaround"), ("ivo", "combined"),
                                 ("mara", "combined")):
                key = name if policy == "combined" else "single"
                path = audit(cls.bundles[name], policy, trial=True)
                cls.paths[key] = path
                cls.results[key] = read_json(path)
        cls.frames = {k: result["frames"] for k, result in cls.results.items()}

    def test_replay_matches_published_measurements_and_decisions(self):
        for actual in self.results.values():
            inputs = actual["inputs"]
            path = TRIAL / (inputs["character"] + "-" + inputs["policy"] + ".json")
            expected = read_json(path)
            for key in ("frames", "flags", "checks", "patches"):
                self.assertEqual(actual[key], expected[key], str(path))

    def test_registered_pairs_and_real_defects(self):
        originals = {a["inputs"]["originals"][k] for a in self.results.values() for k in a["frames"]}
        self.assertEqual(len(originals), 44)
        for a in self.results.values():
            self.assertEqual(a["state"], "EXPERIMENT_ONLY")
            self.assertEqual(len(a["frames"]), 12)
        for key in ("nell", "single"):
            self.assertEqual(self.frames[key]["a_back"][ROSE]["status"], "possible_duplicate")
            for pose in REAR:
                self.assertEqual(self.frames[key][pose][ROSE]["status"], "consistent")
        self.assertEqual(self.frames["single"][FRONT[0]][ROSE]["status"], "wrong_side")
        self.assertEqual([self.frames["nell"][k][ROSE]["status"] for k in FRONT],
                         ["missing_signal", "consistent"] * 2)
        self.assertEqual({k for k, row in self.frames["ivo"].items()
                          if row[PURSE]["status"] == "possible_duplicate"}, {"a_back", *FRONT, REAR[3]})
        self.assertEqual(self.frames["mara"][FRONT[3]]["hair"]["status"], "hair_drift")
        self.assertEqual(self.frames["mara"][FRONT[3]]["hair"]["relative_to_peers"], .689)
        self.assertFalse(any(f["status"] == "garment_drift" for a in self.results.values() for f in a["flags"]))

    def test_covered_and_unsupported_details_are_never_positive_or_missing(self):
        for k in REAR:
            row = self.frames["ivo"][k]
            self.assertEqual(row["polished_buckle"]["status"], "occluded")
            self.assertEqual(row["hourglass_pendant"]["status"], "occluded")
            self.assertGreater(row["belt"]["pixels"], 0)
            self.assertEqual(self.frames["nell"][k]["heart_shaped_patch"]["status"], "occluded")
            self.assertEqual(self.frames["nell"][k][MASK]["status"], "occluded")
        for k in (*FRONT, *REAR):
            self.assertEqual(self.frames["mara"][k]["daisy_chain"]["status"], "partial_view")
            self.assertEqual(self.frames["mara"][k]["knotted_red_scarf"]["status"], "consistent")
        self.assertEqual(self.frames["nell"]["a_left"][ROSE]["status"], "occluded")
        self.assertEqual(self.frames["single"][REAR[2]][BASKET]["status"], "check_occlusion")
        self.assertEqual(self.frames["nell"]["a_front"]["plain_wooden_buttons"]["status"], "unscored")

    def test_limited_placement_and_exact_masks(self):
        self.assertEqual([k for k, data in self.results.items() if data["patches"]], ["nell"])
        data = self.results["nell"]
        changes = data["patches"]
        self.assertEqual(set(changes), {FRONT[0], FRONT[2]})
        for key, count, image, mask in [
                (FRONT[0], 295, "af6d7969a3c62aff0c914ffb3be860ac66c777ea548368185cd0702220b86c2e",
                 "997ab4f1a408de89219a031b2f4d8fc2de9ce50fbfc627a21c9fbc34c7815a5d"),
                (FRONT[2], 299, "34e2daadc88b3b479ed2b550da429e4e31a24aedac379f27f670e60e493dd9b0",
                 "f840dd1a176c23fd7a45dcc2c2ba57b3c366a9ae4fc5ec53da39c97742f9123a")]:
            entry = changes[key]
            self.assertEqual([entry["changed"], entry["png"], entry["mask"]], [count, image, mask])
            self.assertEqual(entry["after"]["status"], "consistent")
        self.assertEqual(set(data["checks"]["phases"]), set(FRONT))
        self.assertEqual(set(data["checks"]["loops"]), {"front", "rear"})
        self.assertTrue(all(v["pass"] for v in data["checks"]["loops"].values()))

    def test_abstain_on_weak_mask_coverage_or_changed_donor(self):
        for layer, field, value in ((MASK, "status", "shared_surface"), (MASK, "box", [23, 9, 70, 30]),
                                    (ROSE, "visibility", .8), (ROSE, "pixels", 9), ("hair", "status", "hair_drift")):
            frames = deepcopy(self.frames["nell"])
            frames[FRONT[0]][layer][field] = value
            self.assertEqual(set(targets(frames)), {FRONT[2]})
        changed = {"a_front": ROOT / "attachments/fixtures/a_left.png"}
        self.assertEqual(propose(changed, self.frames["nell"], self.temp), {})

    def test_reject_changed_mask_receipt_and_missing_output(self):
        folder = self.temp / "verify"
        data = self.results["nell"]
        src = self.paths["nell"].parent
        with self.assertRaisesRegex(ValueError, "Missing repair output"):
            publish(folder, data, src, True)
        receipt = publish(folder, data, src, False)
        publish(folder, data, src, True)
        receipt.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Changed record"):
            publish(folder, data, src, True)
        mask = folder / (FRONT[0] + ".mask.png")
        mask.write_bytes((folder / (FRONT[2] + ".mask.png")).read_bytes())
        with self.assertRaisesRegex(ValueError, "Changed repair output"):
            publish(folder, data, src, True)

    def test_real_control_buckles_and_hair_and_wrong_material(self):
        controls = read_json(TRIAL / "controls.json")
        for name in ("ivo", "mara"):
            plan = make_plan(self.bundles[name])
            look = self.bundles[name]["profile"]["appearance"]
            folder = self.temp / name
            folder.mkdir()
            report, geometry, masks = sources.layers(plan, sources.WARDROBE / (name + ".zip"), folder)
            inputs, sprites = sources.unpack(TRIAL / (name + "-combined.zip"), geometry, folder)
            sources.validate(inputs, sprites, name, "combined", plan, report)
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                sources.validate(inputs, sprites, name, "turnaround", plan, report)
            swapped = {**sprites, FRONT[0]: sprites[FRONT[1]]}
            with self.assertRaisesRegex(ValueError, "Changed source"):
                sources.validate(inputs, swapped, name, "combined", plan, report)
            registered = {k: sprites[k] for k in geometry}
            for file, info in controls.items():
                if info["character"] != name:
                    continue
                path = TRIAL / "controls" / file
                self.assertEqual(png(path), info["sha256"])
                registered[path.stem] = path
            hands = {k: {"status": {}} for k in geometry}
            rows = scan(look, report, geometry, registered, masks, folder)
            result = compare(rows, report, hands)
            if name == "ivo":
                self.assertEqual([result[k]["polished_buckle"]["status"] for k in REAR],
                                 ["occluded", "unexpected_visibility"] * 2)
            else:
                self.assertEqual(result[FRONT[0]]["hair"]["status"], "hair_drift")
                report["shared_surfaces"] = [["daisy_chain", "knotted_red_scarf"]]
                self.assertEqual(compare(rows, report, hands)[FRONT[1]]["daisy_chain"]["status"], "shared_surface")
                # Probe the same real artwork with the wrong shirt material.
                with patch.dict(PROFILES[digest(look)], top=("pine", "torso")):
                    rows.update(scan(look, report, geometry, {FRONT[1]: sprites[FRONT[1]]}, masks, folder))
                self.assertEqual(compare(rows, report, hands)[FRONT[1]]["top"]["status"], "garment_drift")
                with self.assertRaisesRegex(ValueError, "No calibrated"):
                    scan({}, report, geometry, registered, masks, folder)


if __name__ == "__main__":
    unittest.main(verbosity=2)
