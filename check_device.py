"""Looks at this computer and recommends the best Mushakkal setup. Standard library only; changes nothing.

python check_device.py           readable report
python check_device.py --json    for AI agents
python check_device.py --extra   prints only "cuda" or "cpu" (used by the start files)
"""
import ctypes
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Limits of the packages in uv.lock: PyTorch 2.11 for CUDA 12.8
MIN_CUDA_GENERATION = 7.5        # GTX 16, RTX 20 and newer
MIN_DRIVER = 528
MIN_GPU_GB = 3.8                 # the app uses about 2 GB; the rest is for Windows and other programs


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def number(text):
    try:
        return float(".".join(text.split(".")[:2]))
    except ValueError:
        return 0.0


def system_name():
    system, arch = platform.system(), platform.machine().lower()
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(arch, arch)
    if system == "Darwin" and arch == "x86_64" and run("sysctl", "-n", "hw.optional.arm64") == "1":
        arch = "arm64"           # an Intel Python on an Apple chip
    return system, arch


def ram_gb():
    try:
        if os.name == "nt":
            class Status(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "total free a b c d e".split()]
            s = Status(size=ctypes.sizeof(Status))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return round(s.total / 2**30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except Exception:
        return None


def gpus():
    out = run("nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version,compute_cap", "--format=csv,noheader,nounits")
    cards = []
    for line in out.splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) == 5:
            cards.append({"name": f[0], "memory_gb": round(number(f[1]) / 1024, 1), "free_gb": round(number(f[2]) / 1024, 1), "driver": f[3], "generation": number(f[4])})
    return cards


def usable(g):
    """None when the card can be used, otherwise the reason."""
    if g["generation"] < MIN_CUDA_GENERATION:
        return f"{g['name']} is too old for this version of PyTorch"
    if g["memory_gb"] < MIN_GPU_GB:
        return f"{g['name']} has only {g['memory_gb']} GB of memory"
    if number(g["driver"]) < MIN_DRIVER:
        return f"the NVIDIA driver {g['driver']} is too old: update it, then check again"
    return None


def online(host):
    try:
        socket.create_connection((host, 443), timeout=5).close()
        return True
    except OSError:
        return False


def recommend(system, arch, cards, docker, ram):
    """-> {"setup": native | docker | none, "extra": cuda | cpu | None, "why": [...]}"""
    why = []
    if (system, arch) == ("Darwin", "x86_64"):
        why.append("Intel Macs are supported only through Docker.")
        return {"setup": "docker" if docker else "none", "extra": "cpu", "why": why + ([] if docker else ["Docker Desktop is not installed or not running."])}
    if (system, arch) not in {("Windows", "x86_64"), ("Linux", "x86_64"), ("Linux", "arm64"), ("Darwin", "arm64")}:
        return {"setup": "none", "extra": None, "why": [f"{system} {arch} is not supported."]}
    extra = "cpu"
    if system == "Darwin":
        why.append("Apple chip: the normal install is faster than Docker.")
    elif not cards:
        why.append("No NVIDIA card: it runs on the processor.")
    elif usable(cards[0]):                                    # PyTorch uses the first card
        why.append(f"It runs on the processor: {usable(cards[0])}.")
    else:
        extra = "cuda"
        why.append(f"{cards[0]['name']} works and is the fastest choice.")
        if cards[0]["free_gb"] < 2.5:
            why.append("Other programs are using most of the card's memory now. Close them if it becomes slow.")
    if os.environ.get("MUSHAKKAL_DEVICE", "").lower() == "cpu" and extra == "cuda":
        extra = "cpu"
        why = ["MUSHAKKAL_DEVICE=cpu is set, so the graphics card is not used."]
    if ram and ram < 7.5:
        why.append(f"Only {ram} GB of memory: close other programs while you use it.")
    return {"setup": "native", "extra": extra, "why": why}


def main():
    system, arch = system_name()
    if "--extra" in sys.argv:
        print(recommend(system, arch, gpus(), False, None)["extra"] or "cpu")
        return 0
    cards, ram = gpus(), ram_gb()
    docker = bool(run("docker", "version", "--format", "{{.Server.Version}}"))
    best = recommend(system, arch, cards, docker, ram)
    local_uv = Path.home() / ".local/bin" / ("uv.exe" if os.name == "nt" else "uv")
    installed = (ROOT / ".venv" / f"installed-{best['extra']}.lock").exists()
    models = sum(1 for _ in (ROOT / "models").rglob("model.safetensors")) >= 2
    need = 0 if installed and models else (9 if best["extra"] == "cuda" or best["setup"] == "docker" else 5)
    r = {
        "platform": f"{system} {arch}", "cpu_cores": os.cpu_count(), "ram_gb": ram, "nvidia_gpus": cards, "docker_running": docker,
        "free_disk_gb": round(shutil.disk_usage(ROOT).free / 1e9, 1), "needed_disk_gb": need,
        "uv": shutil.which("uv") or (str(local_uv) if local_uv.exists() else None),
        "installed": installed, "models_downloaded": models,
        "internet": {h: online(h) for h in ("pypi.org", "huggingface.co", "download.pytorch.org")},
        "recommended": best, "problems": [],
    }
    if best["setup"] == "none":
        r["problems"].append(" ".join(best["why"]))
    if r["free_disk_gb"] < need:
        r["problems"].append(f"Not enough free disk space: about {need} GB is needed.")
    if need and not all(r["internet"].values()):
        r["problems"].append("The first start needs the internet, and at least one download site could not be reached.")
    if "--json" in sys.argv:
        print(json.dumps(r, indent=2))
    else:
        for k, v in r.items():
            if k not in ("problems", "recommended"):
                print(f"{k:20} {v}")
        name = {"native": "normal install, " + ("on the NVIDIA card" if best["extra"] == "cuda" else "on the processor" if system != "Darwin" else "on the Apple chip"), "docker": "Docker", "none": "none"}[best["setup"]]
        print(f"\nBEST SETUP: {name}\n  " + "\n  ".join(best["why"]))
        print("\nRESULT: " + ("READY" if not r["problems"] else "PROBLEMS\n - " + "\n - ".join(r["problems"])))
    return int(bool(r["problems"]))


if __name__ == "__main__":
    sys.exit(main())
