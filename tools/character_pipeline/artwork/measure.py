"""Measure only materials calibrated for the authored appearance."""

import json
import subprocess

from build import digest, encoded
from definition import ROOT, require

HERE = ROOT / "artwork"
# Keep material assignments independent of character name, walk policy and seed.
# A different outfit or hair description needs a new calibration.
PROFILES = {
    "82555c9bdfaa818fd8f09b1e4b4dde1bd4e5e5a05d307e9a88fa783315ed0926": {
        "hair": ("teal", "hair"), "top": ("plum", "torso"), "pants": ("plum", "legs"),
        "sleep_mask_on_forehead": ("cream", "forehead"), "rose_in_hair": ("petals", "temple"),
        "heart_shaped_patch": ("brass", "patch")},
    "1cfaeef4aa2e2db575b8f28e5c56cbe4e0f04f6ec7742994b5b6a02564850d12": {
        "hair": ("silver", "hair"), "top": ("pine", "torso"), "pants": ("rust", "legs"),
        "polished_buckle": ("pewter", "buckle"), "belt": ("leather", "belt"),
        "hourglass_pendant": ("silver", "chest"), "overstuffed_coin_purse": ("leather", "hips")},
    "60b16dd911cc14e3d64bfab6c1b2263d2fc67094fcec8fe574a96b28de812b39": {
        "hair": ("charcoal", "hair"), "top": ("cobalt", "torso"), "skirt": ("cobalt", "legs"),
        "knotted_red_scarf": ("scarlet", "neck"), "daisy_chain": ("white", "waist")},
}


def run(script, jobs, temp):
    request = temp / "art.json"
    request.write_bytes(encoded(jobs))
    result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                             HERE / script, request], capture_output=True, timeout=60)
    require(result.returncode == 0, result.stderr.decode(errors="replace")[-1400:])
    rows = json.loads(result.stdout)
    require(len(rows) == len(jobs) and set(rows) == {j["key"] for j in jobs}, "Incomplete artwork scan")
    return rows


def scan(appearance, report, geometry, sprites, masks, temp):
    profile = PROFILES.get(digest(appearance))
    require(profile, "No calibrated material profile for this appearance")
    layers = [{"name": name, "color": int(report["layers"][name]["color"][1:], 16),
               "material": material, "region": region}
              for name, (material, region) in profile.items() if name in report["layers"]]
    if "polished_buckle" in profile and "belt" in report["layers"]:
        # A rear clasp is unexpected even though a rear belt is correct.
        layers.append({"name": "rear_belt", "color": int(report["layers"]["belt"]["color"][1:], 16),
                       "material": "metal", "region": "rearBelt"})
    jobs = [{"key": key, "sprite": str(path), "owners": str(masks[key]), "layers": layers,
             "hair": profile["hair"][0], "head": geometry[key]["marks"]["head"][0]}
            for key, path in sprites.items()]
    rows = run("measure.ps1", jobs, temp)
    for key, row in rows.items():
        for name, sample in row["samples"].items():
            owner = "belt" if name == "rear_belt" else name
            require(sample["projected"]["pixels"] == report["frames"][key][owner]["visible"],
                    f"Wrong ownership in {key} for {name}")
    return rows
