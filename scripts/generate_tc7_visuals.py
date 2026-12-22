"""Split TC7-R3 Z-up GLBs into MuJoCo visual meshes by finish."""

from pathlib import Path

from generate_gsr_visuals import generate


ROOT = Path(__file__).resolve().parents[1] / "config/robots/techsoft_tc7_r3"
FINISHES = {
    f"TC7_{name}": name.lower()
    for name in ("Porcelain", "Jade", "Seal", "Steel", "Satin", "Turned", "Socket")
}


if __name__ == "__main__":
    generate(ROOT, ["base_link"] + [f"Link{i}" for i in range(1, 8)], FINISHES, __doc__)
