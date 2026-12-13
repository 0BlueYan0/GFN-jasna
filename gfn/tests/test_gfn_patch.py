"""Tests of the GeForce NOW patch.

    py -m pytest gfn/tests

The tests that run the .cmd files need Windows and the staged patch from `py gfn/build_patch.py` (gfn/.cache/stage); the ones that
compare with nvidia-smi also need an NVIDIA card where nvidia-smi starts. Each skips, saying why, when its part is missing.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

GFN = Path(__file__).resolve().parents[1]
REPO = GFN.parent
STAGE = GFN / ".cache" / "stage"
USAGE_QUERY = ["--query-gpu=uuid,name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"]
DRIVER_QUERY = ["--query-gpu=driver_version", "--format=csv,noheader"]


def load_nvidia_cards():
    spec = importlib.util.spec_from_file_location("gfn_nvidia_cards", GFN / "nvidia_cards.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def cards(monkeypatch):
    module = load_nvidia_cards()
    seen = {}

    def fake_csv(fields, index=None, units=False):
        seen.update(fields=fields, index=index, units=units)
        return "GPU-1, Card A, 7, 100, 8192\n"

    monkeypatch.setattr(module, "nvml_csv", fake_csv)
    return module, seen


def test_usage_query_prints_rows_without_header(cards, capsys):
    module, seen = cards
    assert module.main(USAGE_QUERY) == 0
    assert capsys.readouterr().out == "GPU-1, Card A, 7, 100, 8192\n"
    assert seen == {"fields": ["uuid", "name", "utilization.gpu", "memory.used", "memory.total"], "index": None, "units": False}


def test_driver_query_keeps_units(cards):
    module, seen = cards
    assert module.main(DRIVER_QUERY) == 0
    assert seen["fields"] == ["driver_version"] and seen["units"] is True


def test_header_lists_fields_with_units(cards, capsys):
    module, _ = cards
    assert module.main(["--query-gpu=name,memory.total", "--format=csv"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "name, memory.total [MiB]"


@pytest.mark.parametrize("argv", [[], ["-L"], ["--query-gpu=name"], ["--query-gpu=name", "--format=table"], ["--query-gpu=name", "--format=csv", "-i", "x"]])
def test_output_it_does_not_write_ends_with_1(cards, capsys, argv):
    module, _ = cards
    assert module.main(argv) == 1
    assert capsys.readouterr().out == ""


def test_no_card_ends_with_1(monkeypatch, capsys):
    module = load_nvidia_cards()
    monkeypatch.setattr(module, "nvml_csv", lambda fields, index=None, units=False: "")
    assert module.main(DRIVER_QUERY) == 1
    assert capsys.readouterr().out == ""


def test_off_switch(monkeypatch):
    module = load_nvidia_cards()
    monkeypatch.setenv("JASNA_GFN_NVML", "0")
    assert module.nvml_rows(["name"]) == []


windows_stage = pytest.mark.skipif(
    sys.platform != "win32" or not (STAGE / "gfn" / "python" / "python.exe").is_file(),
    reason="needs Windows and the staged patch: run py gfn/build_patch.py first",
)


def real_nvidia_smi() -> str | None:
    for candidate in (shutil.which("nvidia-smi.exe"), r"C:\Windows\System32\nvidia-smi.exe"):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def run(cmd, timeout=60, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)


@windows_stage
@pytest.mark.skipif(real_nvidia_smi() is None, reason="needs nvidia-smi.exe to compare with")
@pytest.mark.parametrize("query", [USAGE_QUERY, DRIVER_QUERY], ids=["usage", "driver"])
def test_staged_cmd_matches_nvidia_smi(query):
    ours = run([str(STAGE / "gfn" / "nvidia-smi.cmd"), *query])
    real = run([real_nvidia_smi(), *query])
    assert ours.returncode == 0 == real.returncode
    ours_rows = [line.split(", ") for line in ours.stdout.strip().splitlines()]
    real_rows = [line.split(", ") for line in real.stdout.strip().splitlines()]
    assert len(ours_rows) == len(real_rows) >= 1
    for mine, theirs in zip(ours_rows, real_rows):
        if query is USAGE_QUERY:
            # uuid, name and memory.total do not change between the two calls; usage does.
            assert [mine[0], mine[1], mine[4]] == [theirs[0], theirs[1], theirs[4]]
            assert all(value.isdigit() for value in mine[2:])
        else:
            assert mine == theirs


@windows_stage
def test_jasna_finds_and_reads_the_patch(monkeypatch):
    """Jasna's own lookup and reader, with gfn first on PATH as jasna-gfn.cmd sets it."""
    monkeypatch.syspath_prepend(str(REPO))
    monkeypatch.setenv("PATH", str(STAGE / "gfn") + os.pathsep + os.environ["PATH"])
    from jasna import nvidia_gpus, os_utils

    found = os_utils.find_executable("nvidia-smi")
    assert Path(found).resolve() == (STAGE / "gfn" / "nvidia-smi.cmd").resolve()
    started = time.perf_counter()
    # The GUI's usage poll gives nvidia-smi 0.5 seconds (jasna/gui/system_stats.py).
    gpus = nvidia_gpus.read_nvidia_gpus(timeout=0.5)
    elapsed = time.perf_counter() - started
    assert gpus, f"no GPU read in {elapsed:.2f} s"
    assert all(gpu.uuid.startswith("GPU-") and gpu.vram_gb > 0 for gpu in gpus)


def install_with_where(folder: Path) -> Path:
    """The staged patch in `folder`, with where.exe as jasna.exe: it prints what PATH finds for each name it is given."""
    shutil.copytree(STAGE, folder, dirs_exist_ok=True)
    shutil.copy2(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "where.exe", folder / "jasna.exe")
    return folder / "jasna-gfn.cmd"


# A folder unpacked twice by a browser gets " (1)"; cmd used to stop with ") was unexpected" (exit 255) on it.
@windows_stage
@pytest.mark.parametrize("folder", ["plain", "with space", "Jasna (1)"])
def test_launcher_puts_the_patch_first_on_path(tmp_path, folder):
    launcher = install_with_where(tmp_path / folder)
    result = run([str(launcher), "nvidia-smi"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert Path(result.stdout.splitlines()[0]).resolve() == (tmp_path / folder / "gfn" / "nvidia-smi.cmd").resolve()


@windows_stage
def test_launcher_passes_arguments_with_parentheses(tmp_path):
    """A copy of cmd.exe stands in for jasna.exe and echoes the arguments it was given."""
    folder = tmp_path / "Jasna (1)"
    shutil.copytree(STAGE, folder)
    shutil.copy2(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe", folder / "jasna.exe")
    result = run([str(folder / "jasna-gfn.cmd"), "/d", "/c", "echo", "ARGS", r"C:\Videos (1)\a b.mp4", r"C:\Videos(1)\a.mp4"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == r'ARGS "C:\Videos (1)\a b.mp4" C:\Videos(1)\a.mp4'


@windows_stage
@pytest.mark.parametrize("folder", ["plain", "Jasna (1)"])
def test_launcher_stops_without_jasna_exe(tmp_path, folder):
    shutil.copytree(STAGE, tmp_path / folder)
    result = subprocess.run([str(tmp_path / folder / "jasna-gfn.cmd"), "x"], input="\n", capture_output=True, text=True, timeout=60)
    assert result.returncode == 1
    assert "jasna.exe is not in" in result.stdout
