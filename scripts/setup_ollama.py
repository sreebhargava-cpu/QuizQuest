"""Install the official portable Ollama CLI under QuizQuest's local application data."""
import hashlib
import os
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile

import httpx


def main():
    if sys.platform != "win32":
        raise SystemExit("Use the installer at https://ollama.com/download for your platform.")
    root = Path(os.environ["LOCALAPPDATA"]) / "QuizQuest" / "ollama"
    if (root / "ollama.exe").exists():
        print(f"Ollama CLI already available: {root / 'ollama.exe'}", flush=True)
        return
    work = Path(__file__).resolve().parents[1] / "work"
    work.mkdir(exist_ok=True)
    archive = work / "ollama-windows-amd64.zip"
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        release = client.get("https://api.github.com/repos/ollama/ollama/releases/latest")
        release.raise_for_status()
        meta = release.json()
        asset = next(a for a in meta["assets"] if a["name"] == archive.name)
        print(f"Downloading official Ollama {meta['tag_name']} ({asset['size'] // 1024 // 1024} MB)…", flush=True)
        digest = hashlib.sha256()
        total, milestone = 0, 0
        with client.stream("GET", asset["browser_download_url"]) as response:
            response.raise_for_status()
            with archive.open("wb") as output:
                for chunk in response.iter_bytes(1024 * 1024):
                    output.write(chunk); digest.update(chunk); total += len(chunk)
                    if total // (128 * 1024 * 1024) > milestone:
                        milestone = total // (128 * 1024 * 1024)
                        print(f"Downloaded {total // 1024 // 1024} MB", flush=True)
        if total != asset["size"]:
            raise RuntimeError("The Ollama download is incomplete")
        if asset.get("digest") and asset["digest"] != "sha256:" + digest.hexdigest():
            raise RuntimeError("The official release checksum did not match")
    root.mkdir(parents=True, exist_ok=True)
    resolved = root.resolve()
    with ZipFile(archive) as package:
        if package.testzip() is not None:
            raise RuntimeError("The Ollama archive failed its integrity check")
        for item in package.infolist():
            destination = (root / item.filename).resolve()
            if not destination.is_relative_to(resolved):
                raise RuntimeError("Unsafe path in the Ollama archive")
            if item.is_dir():
                continue
            # This CPU installation does not need the much larger Nvidia/AMD libraries.
            if any(part in item.filename.casefold() for part in ("cuda", "cublas", "cudart", "nvrtc", "nvjit", "nvidia", "rocm")):
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with package.open(item) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)
    if not (root / "ollama.exe").exists():
        raise RuntimeError("The portable package did not contain ollama.exe")
    print(f"Installed portable Ollama: {root / 'ollama.exe'}", flush=True)


if __name__ == "__main__":
    main()
