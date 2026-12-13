"""Builds gfn/.cache/jasna-gfn-patch-<version>.zip, the folder a user unpacks next to the official jasna.exe on GeForce NOW.

    py gfn/build_patch.py

The zip holds nvidia-smi.cmd at its root, next to jasna.exe once unpacked, and gfn/ with nvidia_cards.py and python.org's embeddable
Python, which runs nvidia_cards.py. The root, not a folder put on PATH by a launcher: jasna.exe replaces PATH with its own folders when
it starts. The official jasna.exe and its models are not touched. Standard library only.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

PATCH_VERSION = "1.1.0"
PYTHON_VERSION = "3.13.17"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
# From python.org's SPDX file for this download (python-3.13.17-embed-amd64.zip.spdx.json).
PYTHON_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
STEPS = 5


def step(n: int, text: str) -> None:
    print(f"[{n}/{STEPS}] {text}", flush=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, target: Path) -> None:
    partial = target.with_suffix(target.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            while chunk := response.read(1 << 16):
                out.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r      {done / 1e6:.1f} / {total / 1e6:.1f} MB ({done * 100 // total}%)", end="", flush=True)
        print(flush=True)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def python_zip() -> Path:
    target = CACHE / f"python-{PYTHON_VERSION}-embed-amd64.zip"
    if target.is_file() and sha256(target) == PYTHON_SHA256:
        step(1, f"Python {PYTHON_VERSION} embeddable is already downloaded: {target}")
    else:
        step(1, f"Downloading {PYTHON_URL}")
        download(PYTHON_URL, target)
    step(2, "Checking the SHA-256 checksum")
    actual = sha256(target)
    if actual != PYTHON_SHA256:
        target.unlink()
        sys.exit(f"SHA-256 mismatch: expected {PYTHON_SHA256}, got {actual}. The download was deleted.")
    return target


def assemble(python: Path) -> Path:
    stage = CACHE / "stage"
    step(3, f"Putting the patch together in {stage}")
    if stage.exists():
        shutil.rmtree(stage)
    gfn = stage / "gfn"
    (gfn / "python").mkdir(parents=True)
    shutil.copy2(HERE / "nvidia-smi.cmd", stage / "nvidia-smi.cmd")
    shutil.copy2(HERE / "nvidia_cards.py", gfn / "nvidia_cards.py")
    with zipfile.ZipFile(python) as z:
        z.extractall(gfn / "python")
    return stage


def check(stage: Path) -> None:
    """Runs the staged nvidia-smi.cmd the way Jasna does and stops the build when it reads no card, so the patch is built on a PC
    with an NVIDIA card."""
    step(4, "Running the staged nvidia-smi.cmd with the patch's own Python")
    if sys.platform != "win32":
        print("      Skipped: the check needs Windows.")
        return
    for query in (["--query-gpu=uuid,name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                  ["--query-gpu=driver_version", "--format=csv,noheader"]):
        result = subprocess.run([str(stage / "nvidia-smi.cmd"), *query], capture_output=True, text=True, timeout=60)
        if result.returncode != 0 or not result.stdout.strip():
            sys.exit(f"nvidia-smi.cmd {' '.join(query)} ended with {result.returncode} and printed {result.stdout!r} {result.stderr!r}. "
                     "On a PC without an NVIDIA card this is expected; build there instead.")
        print(f"      {' '.join(query)}")
        for line in result.stdout.strip().splitlines():
            print(f"        {line}")


def pack(stage: Path) -> Path:
    target = CACHE / f"jasna-gfn-patch-{PATCH_VERSION}.zip"
    step(5, f"Writing {target}")
    files = sorted(p for p in stage.rglob("*") if p.is_file())
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, path.relative_to(stage).as_posix())
    print(f"      {len(files)} files, {target.stat().st_size / 1e6:.1f} MB")
    return target


def main() -> None:
    CACHE.mkdir(exist_ok=True)
    stage = assemble(python_zip())
    check(stage)
    pack(stage)


if __name__ == "__main__":
    main()
