"""Contact sheets with the audit's own labels and source coordinates."""

from contextlib import redirect_stdout
import io

from artwork.review import PURSE, ROSE
from definition import PHASES
from guides import atomic
from score_trial import sheet


def crop(x, y, size):
    return [max(0, min(512-size, int(c)-size//2)) for c in (x, y)] + [size]


def cell(path, label, region):
    return {"file": str(path), "label": label, "crop": region}


def board(folder, sprites, result, temp):
    frames = result["frames"]
    layer = next(k for k in (ROSE, PURSE, "hair") if k in frames["a_front"])
    subject = {ROSE: "Temple flower", PURSE: "Hip pouch", "hair": "Hair coverage"}[layer]
    labels = {"wrong_side": "Wrong side", "possible_duplicate": "Both sides",
              "missing_signal": "No signal", "consistent": "Signal found", "hair_drift": "Check hair",
              "partial_view": "Partial view", "reference": "Reference"}
    rows, titles = [], []
    for side, view in (("front", "a_front"), ("rear", "a_back")):
        row = []
        for index, key in enumerate([view, *(f"walk_{side}_{p}" for p in PHASES)]):
            frame = frames[key]
            a, b, c, d = frame["hair"]["box"] or frame["hair"]["projected"] or (200, 80, 312, 200)
            if layer == PURSE:
                _, b, _, d = frame[layer]["projected"] or frame["pants"]["projected"]
            region = crop((a+c)//2, (b+d)//2+10, 186 if layer == PURSE else 158)
            item = frame[layer]
            status = labels.get(item["status"], item["status"].replace("_", " ").title())
            if layer == "hair" and "relative_to_peers" in item:
                pct = f"{item['relative_to_peers']:.0%}"
                status = f"Check hair ({pct})" if status == "Check hair" else f"{pct} of peers"
            label = ("A-pose" if not index else f"Step {index}") + "   /   " + status
            row.append(cell(sprites[key], label, region))
        rows.append(row)
        titles.append(f"{side.title()}    /    {subject}")
    for key, info in sorted(result["patches"].items()):
        region = crop(*info["at"], 85)
        rows.append([cell(sprites["a_front"], "A-pose donor", crop(233, 131, 85)),
                     cell(sprites[key], "Original", region),
                     cell(folder / (key + ".mask.png"), f"{info['changed']} pixels", region),
                     cell(folder / (key + ".png"), "Proposal", region),
                     cell(folder / (key + ".png"), "Full pose", [0, 0, 512])])
        titles.append(f"Front step {key.split('_')[2][1:]}    /    Proposed placement for review")
    inputs = result["inputs"]
    policy = "Combined references" if inputs["policy"] == "combined" else "Matching A-pose"
    spec = temp / "comparison.json"
    # The shared sheet helper prints a temporary path which expires below.
    with redirect_stdout(io.StringIO()):
        sheet(spec, f"{inputs['character'].title()}    /    {policy}", titles, rows)
    path = folder / "comparison.png"
    atomic(path, spec.with_suffix(".png").read_bytes())
    print(path)
