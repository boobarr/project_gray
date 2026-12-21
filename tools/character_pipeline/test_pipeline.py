"""Offline regression checks for authoring, behavior and art plans."""

import csv
import itertools
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from build import OUTPUT, apple_example, compile_all, compile_character, encoded, load_inputs, save
from definition import ROOT, read_json, validate_choices, validate_soul


class CreatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = load_inputs()
        cls.choices = cls.shared[0]
        cls.examples = {p.stem: read_json(p) for p in (ROOT / "characters").glob("*.json")}

    def person(self, name="bram"):
        return deepcopy(self.examples[name])

    def compile(self, person):
        return compile_character(person, *self.shared)

    def test_all_soul_selections(self):
        totals = Counter()
        choices = self.choices
        for options in itertools.product((0, 1, 2), repeat=7):
            traits = [pair[opt - 1] for pair, opt in zip(choices["pairs"], options) if opt]
            soul = {t: choices["expressions"][t][0] for t in traits}
            valid = 0 < options.count(1) == options.count(2)
            if valid:
                validate_soul(soul, choices)
                totals[len(soul) // 2] += 1
            else:
                with self.assertRaises(ValueError, msg=str(options)):
                    validate_soul(soul, choices)
        self.assertEqual(totals, {1: 42, 2: 210, 3: 140})

    def test_opposites_and_invalid_expressions(self):
        for sin, virtue in self.choices["pairs"]:
            soul = {t: self.choices["expressions"][t][0] for t in (sin, virtue)}
            with self.assertRaisesRegex(ValueError, "Cannot select both"):
                validate_soul(soul, self.choices)
        with self.assertRaisesRegex(ValueError, "Invalid visual expression"):
            validate_soul({"pride": "woven_gift_basket", "charity": "spare_food_pouch"}, self.choices)

    def test_invalid_inputs_fail_instead_of_using_defaults(self):
        mutations = [
            (("soul", "unknown"), "cue"), (("body", "leg_len"), 0),
            (("body", "hip_x"), True), (("body", "head_r"), float("inf")),
            (("appearance", "shell"), "skirt"), (("mannerisms", "walk"), "tiptoe"),
            (("attachments", "loves"), ["apples", "apples"]), (("desire",), "admiraton"),
            (("version",), 2), (("id",), "../bram"), (("art", "seed"), -1),
            (("art", "overrides", "typo"), {"seed": 3, "denoise": 0.5}),
            (("art", "overrides", "walk_front_f1_contact_L", "denoise"), 1.5),
        ]
        for path, value in mutations:
            person = self.person()
            field = person
            for key in path[:-1]:
                field = field[key]
            field[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.compile(person)

    def test_rules_must_match_known_inputs_and_have_a_fallback(self):
        bad = deepcopy(self.choices)
        bad["apple_responses"][0]["prefers"].append("greeting.typo")
        with self.assertRaisesRegex(ValueError, "Unknown response feature"):
            validate_choices(bad)
        bad = deepcopy(self.choices)
        bad["apple_responses"] = [r for r in bad["apple_responses"] if r["requires"]]
        with self.assertRaisesRegex(ValueError, "unconditional response"):
            validate_choices(bad)

    def test_same_traits_distinct_responses(self):
        bram, tilda = (self.compile(self.person(key)) for key in ("bram", "tilda"))
        self.assertEqual(bram["profile"]["soul"].keys(), tilda["profile"]["soul"].keys())
        self.assertEqual(bram["apple_example"]["selected"], "present_to_crowd")
        self.assertEqual(tilda["apple_example"]["selected"], "leave_gift_and_peek")
        self.assertIn("greeting.quiet_nod", tilda["apple_example"]["candidates"][0]["matched"])
        other = self.person()
        other["soul"] = {"wrath": "knotted_red_scarf", "kindness": "daisy_chain"}
        options = self.compile(other)["apple_example"]["candidates"]
        self.assertEqual([r["id"] for r in options], ["save_for_later"])

    def test_each_authored_response_can_win(self):
        # Changing an attachment can affect a decision, never a physical attribute.
        person = self.person()
        person["soul"] = {"wrath": "knotted_red_scarf", "kindness": "daisy_chain"}
        person["attachments"] = {"loves": [], "fears": []}
        calm = self.compile(person)
        person["attachments"]["fears"].append("apples")
        wary = self.compile(person)
        self.assertEqual(calm["art_sha256"], wary["art_sha256"])
        self.assertEqual(calm["apple_example"]["selected"], "save_for_later")
        self.assertEqual(wary["apple_example"]["selected"], "step_back")

        selected = {calm["apple_example"]["selected"], wary["apple_example"]["selected"]}
        for name in ("bram", "tilda"):
            selected.add(apple_example(self.person(name), self.choices)["selected"])
        person["soul"] = {"charity": "spare_food_pouch", "wrath": "knotted_red_scarf"}
        person["mannerisms"]["greeting"] = "little_bow"
        selected.add(self.compile(person)["apple_example"]["selected"])
        self.assertEqual(selected, {rule["id"] for rule in self.choices["apple_responses"]})

    def test_camera_and_prompt_change_together(self):
        choices, poses, models = deepcopy(self.shared)
        poses["camera"]["island_elevation"] = 27
        jobs = compile_character(self.person(), choices, poses, models)["art_plan"]["jobs"]
        for job in jobs:
            expected = 27 if job["id"].startswith(("iso_", "walk_")) else 12
            self.assertEqual(job["elevation"], expected)
            self.assertIn(f"{expected} degrees above", job["prompt"])

    def test_independent_customization(self):
        person = self.person()
        first = self.compile(person)
        person["appearance"]["hair"] = "silver curls"
        person["soul"]["pride"] = "embroidered_trim"
        second = self.compile(person)
        self.assertEqual(second["apple_example"], first["apple_example"])
        self.assertNotEqual(second["art_sha256"], first["art_sha256"])
        for job in second["art_plan"]["jobs"]:
            self.assertIn("silver curls", job["prompt"])
            self.assertIn("embroidered trim", job["prompt"])
        person["desire"] = "belonging"
        person["mannerisms"]["greeting"] = "quiet_nod"
        third = self.compile(person)
        self.assertEqual(third["art_sha256"], second["art_sha256"])
        self.assertEqual(third["apple_example"]["selected"], "leave_gift_and_peek")

    def test_new_character_recombines_body_and_walk(self):
        person = self.person()
        person.update(id="sample", name="Sample")
        person["body"]["leg_len"] = 0.55
        person["mannerisms"]["walk"] = "lanky_stride"
        person["art"] = {"seed": 999, "overrides": {}}
        plan = self.compile(person)["art_plan"]
        self.assertEqual(plan["rig"]["leg_len"], 0.55)
        self.assertEqual(plan["poses"], self.compile(self.person("tilda"))["art_plan"]["poses"])
        self.assertTrue(all(job["seed"] == 999 and not job["override"] for job in plan["jobs"]))

    def test_pose_symmetry_and_anchor_dependencies(self):
        for bundle in compile_all():
            plan = bundle["art_plan"]
            previous = set()
            for job in plan["jobs"]:
                self.assertNotIn(job["id"], previous)
                self.assertIn(job["pose"], plan["poses"])
                self.assertIn(f"{job['elevation']} degrees above", job["prompt"])
                if job["id"] == "iso_front":
                    self.assertIsNone(job["anchor"])
                else:
                    self.assertIn(job["anchor"], previous)
                previous.add(job["id"])
            self.assertEqual(len(previous), 13)
            for side in ("front", "rear"):
                walk = [j for j in plan["jobs"] if j["id"].startswith(f"walk_{side}_")]
                self.assertEqual([j["anchor"] for j in walk], [f"iso_{side}"] * 4)
                self.assertEqual([j["pose"] for j in walk],
                                 ["f1_contact_L", "f2_passing_L", "f3_contact_R", "f4_passing_R"])
            left, right = (plan["poses"][k] for k in ("f1_contact_L", "f3_contact_R"))
            self.assertEqual(left["l_hip"], right["r_hip"])
            self.assertEqual(left["twist"], -right["twist"])

    def test_archived_seeds_and_intentional_pose_adjustments(self):
        with (ROOT / "reference/renders.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for key, original in (("bram", "heavy_mohawk"), ("tilda", "tall_braids")):
            plan = self.compile(self.person(key))["art_plan"]
            expected = {}
            for row in rows:
                raw = Path(row["raw"])
                if raw.parent.name == original:
                    job_id = raw.stem.replace("iso35_", "iso_")
                elif raw.parent.parent.name.startswith(original + "_"):
                    side = raw.parent.parent.name.removeprefix(original + "_")
                    job_id = f"walk_{side}_{raw.stem}"
                else:
                    continue
                expected[job_id] = (int(row["seed"]), float(row["denoise"]), int(row["steps"]))
            if key == "bram":
                # The old 0.86 master exceeded the new rig's height by 48%.
                self.assertEqual(expected["iso_front"], (42, 0.86, 6))
            for job_id, override in self.person(key)["art"]["overrides"].items():
                self.assertIn(job_id, expected)
                expected[job_id] = (override["seed"], override["denoise"], 6)
            actual = {j["id"]: (j["seed"], j["denoise"], plan["render"]["steps"]) for j in plan["jobs"]}
            self.assertEqual(actual, expected)

    def test_repeatability(self):
        first = compile_all()
        self.assertEqual(encoded(first), encoded(compile_all()))
        person = self.person()
        before = self.compile(person)
        person["soul"] = dict(reversed(list(person["soul"].items())))
        self.assertEqual(encoded(before), encoded(self.compile(person)))

    def test_published_output_is_checked_and_bad_json_rejected(self):
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as folder:
            root = Path(folder)
            bundle = self.compile(self.person())
            status, path = save(bundle, root)
            self.assertEqual(status, "wrote")
            self.assertEqual(read_json(path), bundle)
            self.assertEqual(save(bundle, root), ("reused", path))
            path.write_text('{"id":"a","id":"b"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                read_json(path)
            with self.assertRaisesRegex(ValueError, "differs"):
                save(bundle, root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
