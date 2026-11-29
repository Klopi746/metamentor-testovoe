"""Package this workspace's web builds and their deployable Python application."""
import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server.bundles import TEMPLATE_NAMES, write_bundle

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standalone", choices=TEMPLATE_NAMES, help="Package just one game with its original settings.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    name = args.standalone or "playkit"
    target = (args.output or ROOT / "dist" / (name + ".zip")).resolve()
    game = None
    if args.standalone:
        game = {"slug": name, "template": name, "title": TEMPLATE_NAMES[name], "config": {}}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
        temporary = Path(file.name)
    try:
        write_bundle(temporary, ROOT / "builds", game)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"{target} ({target.stat().st_size:,} bytes)")
