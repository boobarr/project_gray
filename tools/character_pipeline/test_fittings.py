"""Optional Godot integration check. Exercise the attachment catalog without running a model."""

from pathlib import Path
import tempfile

from build import compile_character, load_inputs
from definition import ROOT, read_json, require
from guides import CACHE, render_guides
from turnaround import make_plan


def main():
    choices, poses, models = load_inputs()
    expected = {item for row in choices["expressions"].values() for item in row}
    seen = set()
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        # Rotate a window of three sins and three virtues through the seven pairs.
        for start in (0, 3, 6, 2, 5, 1, 4):
            for option, name in enumerate(("ivo", "mara")):
                person = read_json(ROOT / "characters" / f"{name}.json")
                traits = [choices["pairs"][(start + i) % 7][int(i >= 3)] for i in range(6)]
                soul = {t: choices["expressions"][t][option] for t in traits}
                if set(soul.values()) <= seen:
                    continue
                person["soul"] = soul
                plan = make_plan(compile_character(person, choices, poses, models))
                files = render_guides(plan, Path(tmp))
                require(len(files) == 12, "Expected four views and eight steps")
                seen.update(soul.values())
    require(seen == expected, f"Untested attachments {expected - seen}")
    print(f"Rendered and checked landmarks for all {len(seen)} attachments")


if __name__ == "__main__":
    main()
