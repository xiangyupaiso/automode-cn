"""Verified downloads and safe ZIP extraction."""

import hashlib
import os
import shutil
import urllib.request
import zipfile
from pathlib import Path


def download_verified(url: str, destination: Path, sha256: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=60) as response, open(temporary, "wb") as fh:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                fh.write(chunk)
        if digest.hexdigest().lower() != sha256.lower():
            raise ValueError("SHA-256 mismatch for %s" % destination.name)
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def extract_zip_safe(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            target = (destination / member.filename).resolve()
            if destination.resolve() not in target.parents and target != destination.resolve():
                raise ValueError("unsafe path in ZIP: %s" % member.filename)
        zf.extractall(destination)


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
