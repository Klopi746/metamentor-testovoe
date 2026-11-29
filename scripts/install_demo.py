"""Install the pinned browser builds into a Git checkout for Docker Compose."""
import hashlib
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath


def install(builds):
    digest = os.environ["PLAYKIT_RELEASE_SHA256"]
    marker = builds / ".playkit-release"
    if marker.is_file() and marker.read_text().strip() == digest:
        return
    print("Downloading the Playkit browser builds…", flush=True)
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "playkit.zip"
        with urllib.request.urlopen(os.environ["PLAYKIT_RELEASE_URL"], timeout=120) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        with archive.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != digest:
                raise ValueError("The release checksum does not match. Retry docker compose up -d.")
        with zipfile.ZipFile(archive) as package:
            for member in package.infolist():
                path = PurePosixPath(member.filename)
                if path.parts[:1] != ("builds",) or member.is_dir():
                    continue
                if ".." in path.parts or "\\" in member.filename:
                    raise ValueError("Invalid release path")
                target = builds.joinpath(*path.parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(member) as source, target.open("wb") as out:
                    shutil.copyfileobj(source, out)
    marker.write_text(digest + "\n")
    print("Game files ready.", flush=True)


if __name__ == "__main__":
    install(Path("/builds"))
