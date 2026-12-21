"""Derive rig fittings and reference poses without changing the authored character."""

from definition import ROOT, fields, read_json, require

VIEWS = {"a_front": (0, "straight-on front"), "a_right": (90, "right-facing profile, nose pointing right"),
         "a_back": (180, "directly from behind, back of head visible"),
         "a_left": (-90, "left-facing profile, nose pointing left")}
SLOTS = set(("belt_front hem shirt right_hip left_hip left_hand right_hand neck wrists right_wrist "
             "chest left_chest ears waist collar forehead nape elbows apron right_temple right_chest "
             "left_wrist").split())


def fittings(profile, catalog=None):
    if catalog is None:
        catalog = read_json(ROOT / "fittings.json")
    choices = read_json(ROOT / "choices.json")
    fields(catalog, "slots hair_shapes", "fittings")
    fields(catalog["slots"], {item for row in choices["expressions"].values() for item in row}, "slots")
    require(all(slot in SLOTS for slot in catalog["slots"].values()), "Unknown body slot")
    require(all(k and v in {"bun", "curls", "crest", "swept", "plain"}
                for k, v in catalog["hair_shapes"].items()), "Unknown hair proxy")
    hair = profile["appearance"]["hair"].lower()
    shape = next((v for k, v in catalog["hair_shapes"].items() if k in hair), "plain")
    items = {item: catalog["slots"][item] for item in sorted(profile["soul"].values())}
    for hand in ("left_hand", "right_hand"):
        require(list(items.values()).count(hand) <= 1, f"Two objects assigned to {hand}")
    return {"items": items, "hair": shape}


def placement(spec):
    return ", ".join(item.replace("_", " ") + " at " + slot.replace("_", " ")
                     for item, slot in spec["items"].items())


def facing_prompt(job, spec, rear):
    if not rear:
        return job["prompt"] + ", " + placement(spec)
    # A chest detail named in a rear prompt tends to appear on the back.
    hidden = {"belt_front", "chest", "left_chest", "right_chest", "shirt", "forehead", "apron"}
    items = {k: v for k, v in spec["items"].items() if v not in hidden}
    parts = [s for s in job["prompt"].split(", ") if s.replace(" ", "_") not in spec["items"]]
    if items:
        parts.append(placement({"items": items}))
    return ", ".join(parts)


def make_plan(bundle):
    plan = bundle["art_plan"]
    spec = fittings(bundle["profile"])
    front = next(j for j in plan["jobs"] if j["id"] == "front")
    neutral = dict.fromkeys(plan["poses"]["neutral"], 0)
    poses = {**plan["poses"], "a_pose": {**neutral, "spread": 43}}
    jobs = []
    for key, (yaw, view) in VIEWS.items():
        anchor = "iso_rear" if key == "a_back" else "iso_front"
        prompt = front["prompt"].replace("front view", view + " view").replace(
            "standing at rest", "standing in A pose, both arms straight diagonally out and down, feet apart")
        if key == "a_back":
            prompt = prompt.replace(", " + bundle["profile"]["appearance"]["face"], "")
        if abs(yaw) == 90:
            anchor = "side"
            prompt = prompt.replace("standing in A pose, both arms straight diagonally out and down, feet apart",
                                    "strict side elevation, facing " + ("left" if yaw < 0 else "right") +
                                    ", one eye visible, feet overlapping, straight arms foreshortened from the side")
        jobs.append(dict(front, id=key, pose="a_pose", yaw=yaw, anchor=anchor,
                         denoise=0.5 if abs(yaw) == 90 else 0.62, seed=plan["jobs"][0]["seed"],
                         override=False, prompt=facing_prompt({"prompt": prompt}, spec, key == "a_back")))
    for job in plan["jobs"]:
        if job["id"].startswith("walk_"):
            jobs.append(dict(job, prompt=facing_prompt(job, spec, job["anchor"] == "iso_rear")))
    return dict(plan, fittings=spec, poses=poses, jobs=jobs)


def reference_keys(job, policy="combined"):
    """Select reference views in a stable order. Yaw is relative to the character."""
    if job["pose"] == "a_pose":
        return (job["anchor"],)
    require(policy in ("combined", "turnaround"), "Unknown reference policy")
    yaw = job["yaw"] % 360
    primary = "a_front" if yaw < 90 or yaw > 270 else "a_back"
    profile = "a_right" if yaw <= 180 else "a_left"
    if policy == "turnaround":
        return (primary,)
    return (job["anchor"], primary, profile)
