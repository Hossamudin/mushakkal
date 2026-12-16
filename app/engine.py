"""Loads the models and turns audio into Arabic text with tashkeel. Shared by the web app, the CLI and the MCP tool."""
import importlib.util
import os
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

import audio

VERSION = "1.0.0"          # keep equal to UI_VERSION in web/app.js and version in pyproject.toml (a test checks this)
ROOT = Path(__file__).resolve().parent.parent
MODELS = Path(os.environ.get("MUSHAKKAL_MODELS") or ROOT / "models")
os.environ["HF_HOME"] = str(MODELS)
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

# Exact revisions: everybody runs the same files, and a later change on the Hub cannot alter the code we run.
TASHKEEL = ("NAMAA-Space/Cohere-Speech-Tashkeel-3-Nano", "9db3733e3000b2fee2e6971f471c455cc86888a1")
BASE = ("CohereLabs/cohere-transcribe-2.0-nano", "6ae4cfe3a74eb329fc34d991e52fc027d0210ff7")
FILES = ["*.json", "*.jinja", "model.safetensors", "tashkeel3_infer.py", "alignment_tokenizer/*"]
DOWNLOAD_BYTES = 1_870_000_000
MODES = ("locked", "direct")

_model, _load_lock, _run_lock = None, threading.Lock(), threading.Lock()
state = {"phase": "starting", "error": None, "device": None}     # phase: starting, downloading, loading, ready, error


def _choice_file() -> Path:
    import library
    return library.DATA / "device.txt"


def wanted_device() -> str | None:
    """MUSHAKKAL_DEVICE first, then what was chosen in the app. None: the best one available."""
    env = os.environ.get("MUSHAKKAL_DEVICE")
    if env:
        return env
    try:
        saved = _choice_file().read_text().strip()
        return "cpu" if saved == "cpu" else None
    except OSError:
        return None


def devices() -> list[str]:
    """What can be chosen in the app. Empty when there is nothing to choose, or MUSHAKKAL_DEVICE decides."""
    import torch
    if os.environ.get("MUSHAKKAL_DEVICE"):
        return []
    return ["cuda", "cpu"] if torch.cuda.is_available() else []


def choose_device(name: str):
    """Remember the choice and load the model again there. Waits for the piece that is running now."""
    global _model
    if name not in devices():
        raise ValueError("This device cannot be chosen here")
    f = _choice_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(name)
    with _load_lock, _run_lock:
        if state["phase"] == "ready" and state["device"] == name:
            return
        _model = None
        state.update(phase="loading", error=None, device=None)
    import gc
    import torch
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    threading.Thread(target=get_model, daemon=True).start()


def download_percent() -> int:
    hub = MODELS / "hub"
    done = sum(f.stat().st_size for f in hub.rglob("*") if f.is_file() and not f.is_symlink()) if hub.exists() else 0
    return min(99, int(100 * done / DOWNLOAD_BYTES))


def _fetch(repo: str, revision: str, needs: list[str]) -> str:
    from huggingface_hub import snapshot_download
    try:
        path = snapshot_download(repo, revision=revision, local_files_only=True)
        if all((Path(path) / f).exists() for f in needs):
            return path
    except Exception:
        pass
    state["phase"] = "downloading"
    return snapshot_download(repo, revision=revision, allow_patterns=FILES)


def get_model():
    global _model
    with _load_lock:
        if _model is None:
            try:
                path = _fetch(*TASHKEEL, ["model.safetensors", "config.json", "tokenizer.json", "tashkeel3_infer.py"])
                base = _fetch(*BASE, ["model.safetensors", "config.json", "tokenizer.json"])
                state["phase"] = "loading"
                spec = importlib.util.spec_from_file_location("tashkeel3_infer", Path(path) / "tashkeel3_infer.py")
                mod = importlib.util.module_from_spec(spec)
                sys.modules["tashkeel3_infer"] = mod
                spec.loader.exec_module(mod)

                def load(device):
                    m = mod.Tashkeel3(path, base=base, device=device)
                    m((audio.SR, np.zeros(audio.SR, dtype=np.float32)), mode="locked")   # also loads the base model
                    return m

                wanted = wanted_device()
                try:
                    model = load(wanted)
                except Exception as e:       # old card, full memory, driver trouble: slower is better than nothing
                    if wanted == "cpu":
                        raise
                    print(f"  The graphics card could not be used ({type(e).__name__}: {e}). Using the processor.", file=sys.stderr)
                    model = load("cpu")
                _model = model
                state.update(phase="ready", device=model.dev)
            except Exception as e:
                state.update(phase="error", error=f"{type(e).__name__}: {e}")
                raise
        return _model


def clean(text: str) -> str:
    """The model sometimes puts tashkeel on English letters and digits (mَodِelْ): keep it on Arabic only."""
    return re.sub(r"(?<=[A-Za-z0-9])[\u064B-\u0652\u0670]+", "", text)


def transcribe_piece(wav: np.ndarray, sr: int = audio.SR, mode: str = "locked") -> str:
    """One short piece of speech. mode 'preview' uses only the base model: fastest, no tashkeel."""
    import torch
    if audio.is_silent(wav):
        return ""
    while True:
        model = get_model()
        with _run_lock:         # one piece at a time, so live speech can slip in while a long file is running
            if model is not _model:
                continue        # the device was changed while waiting: take the new model
            if mode == "preview":
                with torch.inference_mode():
                    return " ".join(c for c in model._base_chunks(sys.modules["tashkeel3_infer"].load((sr, wav))) if c).strip()
            return clean(model((sr, wav), mode=mode))


def transcribe_file(path: str, mode: str = "locked"):
    """Yields {start, end, text, progress} for each piece of the file, in order."""
    if mode not in MODES:
        raise ValueError("mode must be 'locked' or 'direct'")
    if not Path(path).is_file():
        raise FileNotFoundError(path)
    wav = audio.decode(path)
    for a, b in audio.split(wav):
        yield {"start": round(a / audio.SR, 2), "end": round(b / audio.SR, 2), "text": transcribe_piece(wav[a:b], mode=mode),
               "progress": round(b / len(wav), 3)}


def summary(segments: list[dict], mode: str, t0: float) -> dict:
    segs = [{k: s[k] for k in ("start", "end", "text")} for s in segments if s["text"]]
    text = " ".join(s["text"] for s in segs)
    return {"text": text, "plain": audio.strip_tashkeel(text), "segments": segs, "mode": mode,
            "audio_seconds": segments[-1]["end"] if segments else 0.0, "seconds": round(time.time() - t0, 1)}
