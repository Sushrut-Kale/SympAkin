"""Prepare a local static showcase using only the selected synthetic media."""
import argparse
from pathlib import Path
from shutil import copy2

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "releases" / "9.1.1rc1" / "portfolio"
OUTPUT = HERE / "portfolio" / "public"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    for name in ("01-reception.png", "03-confirmation.png", "11-posterior.png"):
        copy2(SOURCE / "screenshots" / name, output / name)
    copy2(SOURCE / "consultation.webm", output / "consultation.webm")
    copy2(HERE / "portfolio" / "index.html", output / "index.html")


if __name__ == "__main__":
    main()

