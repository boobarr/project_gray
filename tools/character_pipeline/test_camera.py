"""Regression coverage for camera matching using the actual studio inputs."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from asset_library import camera, camera_report as report, studio
from definition import read_json
from guides import CACHE, sha


def upstream(graph, node):
    """Compare two render branches independently of node numbering."""
    step = graph[node]
    return step["class_type"], {
        key: (upstream(graph, value[0]), value[1]) if isinstance(value, list) else value
        for key, value in step["inputs"].items()}


class CameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.specs = studio.catalog()
        # This must work without a graphics worker, a previous local bake or
        # permission to use any character images as conditioning.
        with patch("workstation.Workstation.request", side_effect=AssertionError("Unexpected network request")), \
                patch.object(camera, "CACHE", cls.root / "unused"):
            cls.studies = {k: report.replay(cls.specs[k], cls.root / k) for k in camera.ASSETS}

    def test_archive_round_trip_and_summary(self):
        inventory = read_json(report.TRIAL / "archives.json")
        self.assertEqual(set(inventory), {name + ".zip" for name in camera.ASSETS})
        self.assertEqual(len(report.NEW), 16)
        totals = report.summary([audit for _, audit in self.studies.values()])
        self.assertEqual(totals, read_json(report.TRIAL / "summary.json"))
        self.assertEqual(totals["all"]["count"], 10)
        self.assertEqual(totals["rear"]["count"], 4)
        for name, (files, audit) in self.studies.items():
            self.assertEqual(audit["state"], "EXPERIMENT_ONLY")
            self.assertEqual(set(files), {"front", *report.IMAGES})
            path = report.pack(files, audit, self.root / name)
            self.assertEqual(sha(path), inventory[name + ".zip"])

    def test_review_sheets_repeat_across_render_processes(self):
        # Compare two independent local runs. Font builds can vary across
        # machines, so only the source pictures have portable pinned hashes.
        items = list(self.studies.values())
        results = []
        for name in ("first", "second"):
            folder = self.root / name
            folder.mkdir()
            report.boards(folder, items, folder)
            images = {p.name: sha(p) for p in folder.glob("*.png")}
            self.assertEqual(set(images), {"coin_pouch_001.png", "dress_flare_001.png", "rear.png"})
            self.assertEqual(len(set(images.values())), 3)
            results.append(images)
        self.assertEqual(results[0], results[1])

    def test_derive_view_from_all_four_phases_and_the_back_pose(self):
        for name in camera.ASSETS:
            spec = self.specs[name]
            angles = camera.camera_angles(spec)
            self.assertEqual(angles["walk_front"], (-32, 25))
            self.assertEqual(angles["walk_rear"], (-148, 25))
            self.assertEqual(angles["a_back"], (180, 12))
            self.assertEqual(angles, {**angles, **studio.PROBES})
            bundle = {b["profile"]["id"]: b for b in camera.compile_all()}[spec["fit"]["character"]]
            plan = camera.make_plan(bundle)
            next(j for j in plan["jobs"] if j["id"].startswith("walk_rear"))["yaw"] += 1
            with patch.object(camera, "make_plan", return_value=plan):
                with self.assertRaisesRegex(ValueError, "Ambiguous view"):
                    camera.camera_angles(spec)

    def test_guide_and_reference_use_identical_geometry(self):
        for name in camera.ASSETS:
            spec = self.specs[name]
            graph, outputs = camera.studio_graph(spec, camera.camera_angles(spec))
            self.assertEqual(len(outputs), 8)

            def shader(key):
                node = graph[str(3 + outputs.index(key))]["inputs"]["images"][0]
                return graph[node]["inputs"]["fragment_shader"]

            for key in camera.VIEWS:
                color = shader(key + "_camera")
                if key in studio.PROBES:
                    original = str(30 + studio.IMAGES.index(key))
                    gray = studio.graph(spec)[original]["inputs"]["fragment_shader"]
                else:
                    gray = shader(key + "_guide")
                self.assertNotEqual(color, gray)
                self.assertEqual(color.replace("if(false)pigment", "if(true)pigment"), gray)

    def test_only_the_anchor_and_output_name_change_within_a_pair(self):
        for name, (files, _) in self.studies.items():
            spec = self.specs[name]
            angles = camera.camera_angles(spec)
            rows = {key: graph for key, graph, _ in camera.requests(spec, angles, files)}
            self.assertEqual(len(rows), 10)
            for angle in camera.VIEWS:
                left = deepcopy(rows[angle + "_front"])
                right = deepcopy(rows[angle + "_matched"])
                self.assertEqual(left["20"]["inputs"]["image"], "pg_" + sha(files["front"]) + ".png")
                self.assertEqual(right["20"]["inputs"]["image"],
                                 "pg_" + sha(files[angle + "_camera"]) + ".png")
                for graph in (left, right):
                    graph["20"]["inputs"].pop("image")
                    graph["14"]["inputs"].pop("filename_prefix")
                self.assertEqual(left, right)

    def test_batch_keeps_each_conditioning_path_and_skips_archived_arms(self):
        for name, (files, _) in self.studies.items():
            spec = self.specs[name]
            angles = camera.camera_angles(spec)
            batch, outputs, uploads = camera.batch(spec, angles, files)
            self.assertEqual(len(outputs), 8)
            self.assertEqual(set(uploads), {node["inputs"]["image"] for node in batch.values()
                                            if node["class_type"] == "LoadImage"})
            self.assertEqual(set(uploads.values()), {files[key] for key in files
                                                     if key == "front" or key.endswith(("_camera", "_guide"))})
            for key, graph, _ in camera.requests(spec, angles, files):
                if key in ("near_front", "far_front"):
                    self.assertNotIn(key, outputs)
                else:
                    self.assertEqual(upstream(batch, str(3 + outputs.index(key))), upstream(graph, "14"))

    def test_wrong_baseline_repeated_image_and_changed_camera_are_detected(self):
        name = camera.ASSETS[0]
        spec = self.specs[name]
        files, audit = self.studies[name]
        angles = camera.camera_angles(spec)
        workers = audit["inputs"]["workers"]
        with self.assertRaisesRegex(ValueError, "Changed baseline"):
            report.inputs(spec, angles, dict(files, near_front=files["near_matched"]), workers)
        with self.assertRaisesRegex(ValueError, "Repeated image"):
            report.inputs(spec, angles, dict(files, a_back_matched=files["a_back_front"]), workers)
        with patch.object(camera, "camera_angles", return_value=dict(angles, walk_rear=(148, 25))):
            with self.assertRaisesRegex(ValueError, "Changed camera"):
                report.replay(spec, self.root / "mirrored")

    def test_replay_rejects_swapped_new_results(self):
        name = camera.ASSETS[0]
        original = report.unpack

        def swap(path, files, temp):
            saved = original(path, files, temp)
            a, b = "walk_rear_matched", "walk_rear_front"
            files[a], files[b] = files[b], files[a]
            return saved

        with patch.object(report, "unpack", side_effect=swap):
            with self.assertRaisesRegex(ValueError, "Changed camera"):
                report.replay(self.specs[name], self.root / "swapped")


if __name__ == "__main__":
    unittest.main(verbosity=2)
