"""Regression cases from the two frozen Nell walks. No cached bakes required."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from audit_props import publish
from build import compile_all
from definition import DIRECTIONS, PHASES, read_json
from guides import CACHE, png
from hand_props import (ASSETS, BASKET, SPOON, check_references, classify_frame, held_items,
                        inspect, probe, propose, repair, usable)
from turnaround import make_plan

FIXTURES = ASSETS / "fixtures"
FRONT = tuple(f"walk_front_{phase}" for phase in PHASES)
REAR = tuple(f"walk_rear_{phase}" for phase in PHASES)


class HandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True)
        scratch = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(scratch.cleanup)
        cls.temp = Path(scratch.name)
        cls.expected = read_json(FIXTURES / "expected.json")
        cls.plans = {b["profile"]["id"]: make_plan(b) for b in compile_all()}
        cls.plan = cls.plans["nell"]
        cls.refs = {p.stem: p for p in FIXTURES.glob("*.png") if p.stem.startswith(("a_", "iso_"))}
        cls.frames, cls.edits, cls.jobs = {}, {}, {}
        for policy in ("C", "T"):
            sprites = {**cls.refs, **{f"walk_{side}_{phase}": FIXTURES / f"{policy}{side[0].upper()}{n}.png"
                                      for side in DIRECTIONS for n, phase in enumerate(PHASES, 1)}}
            temp = cls.temp / policy
            temp.mkdir()
            results, jobs = inspect(cls.plan, sprites, read_json(FIXTURES / "landmarks.json"),
                                    read_json(FIXTURES / "heights.json"), temp)
            cls.frames[policy], cls.jobs[policy] = results, jobs
            cls.edits[policy] = repair(cls.plan, results, jobs, sprites["a_front"], temp)

    def test_pinned_inputs_and_exact_masked_repairs(self):
        self.assertEqual({p.stem: png(p) for p in FIXTURES.glob("*.png")}, self.expected["files"])
        edits = {}
        for policy, changes in self.edits.items():
            for key, repair_info in changes.items():
                code = Path(self.jobs[policy][key]["path"]).stem
                edits[code] = {k: repair_info[k] for k in ("changed", "png", "mask")}
                self.assertEqual(repair_info["after"]["status"][repair_info["item"]], "present")
        self.assertEqual(edits, self.expected["repairs"])

    def test_front_and_back_pass_but_overlapping_and_unprojected_views_block_live_walks(self):
        frames = self.frames["T"]
        self.assertTrue(usable(frames["a_front"]) and usable(frames["a_back"]))
        self.assertEqual(frames["a_left"]["status"][BASKET], "overlapping_hands")
        self.assertEqual(frames["iso_front"]["status"][SPOON], "unprojected")
        with patch("hand_props.inspect", return_value=(frames, {})):
            check_references(self.plan, self.refs, {}, {}, "turnaround", self.temp)
            with self.assertRaisesRegex(ValueError, "a_right.*iso_rear"):
                check_references(self.plan, self.refs, {}, {}, "combined", self.temp)
        with patch("hand_props.inspect", return_value=({**frames, "a_back": frames[REAR[2]]}, {})):
            with self.assertRaisesRegex(ValueError, "a_back"):
                check_references(self.plan, self.refs, {}, {}, "turnaround", self.temp)

    def test_wrong_hand_occlusion_and_spoon_shape(self):
        c, t = self.frames["C"], self.frames["T"]
        for key in REAR:
            self.assertEqual(c[key]["status"][BASKET], "wrong_hand")
        for key in (FRONT[1], FRONT[3]):
            self.assertEqual(c[key]["status"][BASKET], "empty_grip")
        self.assertEqual(c[FRONT[2]]["status"][SPOON], "uncertain")  # Closed fist, loose spoon
        self.assertEqual(c[FRONT[3]]["status"][SPOON], "uncertain")  # Woven bowl
        self.assertFalse(usable(self.edits["C"][FRONT[3]]["after"]))
        self.assertEqual(t[FRONT[2]]["status"][SPOON], "duplicate")
        self.assertEqual(t[REAR[2]]["status"][BASKET], "uncertain")
        self.assertEqual({k for k in FRONT + REAR if not usable(t[k])}, {FRONT[2], REAR[2]})

    def test_unfamiliar_donor_unsupported_item_and_free_hands(self):
        frames = self.frames["C"]
        item = "tiny_measuring_cup"
        self.assertEqual(classify_frame({item: "right_hand"}, frames["a_front"]["hands"]),
                         {item: "unsupported"})
        self.assertIsNone(propose(held_items(self.plan), FRONT[1], frames[FRONT[1]],
                                  frames["a_front"], self.refs["a_back"]))
        with patch("hand_props.inspect") as measure:
            check_references(self.plans["mara"], {}, {}, {}, "combined", self.temp)
            measure.assert_not_called()

    def test_mask_must_match_exact_decoded_difference(self):
        folder = self.temp / "C"
        job = self.jobs["C"][FRONT[1]]
        request = {**job, "verify": True, "action": {"kind": "hang"},
                   "result": str(folder / (FRONT[1] + ".png")),
                   "mask": str(folder / (FRONT[3] + ".mask.png"))}
        with self.assertRaisesRegex(ValueError, "outside mask"):
            probe([request], folder)

    def test_missing_and_substituted_files_stop_verification(self):
        folder = self.temp / "published"
        report = {"patches": self.edits["T"]}
        with self.assertRaisesRegex(ValueError, "Missing repair output"):
            publish(folder, report, self.temp / "T", verify=True)
        publish(folder, report, self.temp / "T", verify=False)
        publish(folder, report, self.temp / "T", verify=True)
        mask = folder / (FRONT[2] + ".mask.png")
        mask.write_bytes(self.refs["iso_front"].read_bytes())
        with self.assertRaisesRegex(ValueError, "Changed repair output"):
            publish(folder, report, self.temp / "T", verify=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
