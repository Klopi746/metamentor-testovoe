"""Build an independent, single-game distribution or the complete demo for a VPS."""
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = ROOT if (ROOT / "docker-compose.yml").exists() else ROOT / "distribution"
ROOT_FILES = ("Dockerfile", ".dockerignore", "docker-compose.yml", ".env.example", "README.md", "THIRD-PARTY.md")
BROWSER_GAME = "one-million-breaks"
TEMPLATE_NAMES = {BROWSER_GAME: "One Million Breaks", "gem-hunter-match": "Gem Hunter Match", "trash-dash": "Trash Dash", "color-switch": "Color Switch"}


def browser_build_ready(builds):
    folder = builds / BROWSER_GAME / "web"
    entry = folder / "index.html"
    if not entry.is_file() or not (folder / "assets/manifest.json").is_file():
        return False
    assets = re.findall(r'(?:src|href)="\./(assets/[^"]+)"', entry.read_text(encoding="utf-8"))
    return bool(assets) and all((folder / asset).is_file() for asset in assets)


def add_tree(archive, directory, prefix, skip_editor_model=False):
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.is_symlink() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.name == "release-game.json":
            continue
        name = (Path(prefix) / path.relative_to(directory)).as_posix()
        if skip_editor_model and name.startswith("server/static/vendor/mediapipe/"):
            continue
        compressed = path.suffix in {".br", ".gz", ".woff2", ".png", ".bundle"}
        archive.write(path, name, compress_type=ZIP_STORED if compressed else ZIP_DEFLATED)


def write_bundle(file, builds, game=None):
    templates = [game["template"]] if game else list(TEMPLATE_NAMES)
    for template in templates:
        if template == BROWSER_GAME:
            if not browser_build_ready(builds):
                raise FileNotFoundError(f"Missing browser build: {template}")
            continue
        folder = builds / template / "Build"
        if not folder.is_dir() or not all(list(folder.glob(pattern)) for pattern in
                                         ("*.loader.js", "*.data.br", "*.wasm.br", "*.framework.js.br")):
            raise FileNotFoundError(f"Missing Web build: {template}")
    if "trash-dash" in templates and not (builds / "trash-dash/StreamingAssets/aa/settings.json").is_file():
        raise FileNotFoundError("Missing Trash Dash Addressables")
    with ZipFile(file, "w", ZIP_DEFLATED) as archive:
        for name in ROOT_FILES:
            archive.write(SUPPORT / name, name)
        for folder in ("deploy", "licenses", "tools", "docs"):
            add_tree(archive, SUPPORT / folder, folder)
        add_tree(archive, ROOT / "server", "server", skip_editor_model=bool(game))
        if "trash-dash" in templates:
            archive.write(builds / "art/trash-dash.png", "builds/art/trash-dash.png", compress_type=ZIP_STORED)
        for template in templates:
            parts = ("web",) if template == BROWSER_GAME else ("Build", "StreamingAssets")
            for sub in parts:
                add_tree(archive, builds / template / sub, f"builds/{template}/{sub}")
        if game:
            public_fields = {name: game[name] for name in ("slug", "title", "template", "config")}
            archive.writestr("server/release-game.json", json.dumps(public_fields, ensure_ascii=False))
