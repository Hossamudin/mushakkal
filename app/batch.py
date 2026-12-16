"""Transcribe a whole folder without anybody watching. Runs in the server, so the browser page can be closed."""
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import audio
import engine
import library

MEDIA = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".amr", ".webm", ".mp4", ".m4v", ".mkv", ".mov", ".avi", ".3gp", ".ts"}
_lock = threading.Lock()
_stop = threading.Event()
_job = {"running": False}


def find(root: Path, subfolders: bool) -> list[Path]:
    walk = root.rglob("*") if subfolders else root.glob("*")
    return sorted(p for p in walk if p.suffix.lower() in MEDIA and not p.name.startswith(".") and p.is_file())


def _key(p: Path) -> str:
    s = p.stat()
    return f"{p.resolve()}|{s.st_size}|{int(s.st_mtime)}"


def start(folder: str, mode: str = "locked", subfolders: bool = True, save_files: bool = False) -> dict:
    """Files that are already in the history are skipped, so an interrupted job continues when it is started again."""
    root = Path(folder.strip().strip('"')).expanduser()
    if mode not in engine.MODES:
        raise ValueError("mode must be 'locked' or 'direct'")
    if not folder.strip() or not root.is_dir():
        raise ValueError(f"Folder not found: {folder}")
    files = find(root, subfolders)
    if not files:
        raise ValueError("No audio or video files in this folder")
    with _lock:
        if _job["running"]:
            raise ValueError("A folder job is already running")
        _stop.clear()
        _job.clear()
        _job.update(running=True, folder=str(root), total=len(files), done=0, skipped=0, failed=[], current=None, progress=0.0,
                    started=time.time(), finished=None, audio_seconds=0.0, stopped=False, bytes_all=0, bytes_done=0, bytes_now=0, work_seconds=0.0)
    threading.Thread(target=_run, args=(root, files, mode, save_files), daemon=True).start()
    return status()


def stop():
    _stop.set()


def status() -> dict:
    j = {k: (list(v) if isinstance(v, list) else v) for k, v in _job.items()}
    if j.get("running"):                                      # sizes are known up front, lengths are not: a rough estimate
        did = j["bytes_done"] + j["bytes_now"] * j["progress"]
        if did:
            j["seconds_left"] = round((time.time() - j["started"]) / did * (j["bytes_all"] - did))
    for k in ("bytes_all", "bytes_done", "bytes_now"):
        j.pop(k, None)
    return j


def _awake(on: bool):
    """Stop the computer from going to sleep during the job. The screen may still turn off."""
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
        elif sys.platform == "darwin" and on:
            return subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    except Exception:
        pass


def _save_next_to(p: Path, r: dict):
    for path, body in ((p.with_name(p.name + ".txt"), r["text"]), (p.with_name(p.name + ".srt"), audio.to_srt(r["segments"]))):
        if not path.exists():                                 # never overwrite somebody's file
            path.write_text(body, encoding="utf-8-sig")


def _run(root: Path, files: list[Path], mode: str, save_files: bool):
    keeper = _awake(True)
    try:
        todo = []
        for p in files:
            if library.has_file(_key(p)):
                _job["skipped"] += 1
            else:
                todo.append(p)
                _job["bytes_all"] += p.stat().st_size
        folder = library.folder_id(root.name or str(root))
        for p in todo:
            if _stop.is_set():
                break
            _job.update(current=str(p.relative_to(root)), progress=0.0, bytes_now=0)
            t0 = time.time()
            try:
                key, segs = _key(p), []
                _job["bytes_now"] = p.stat().st_size
                for s in engine.transcribe_file(str(p), mode):
                    segs.append(s)
                    _job["progress"] = s["progress"]
                    if _stop.is_set():
                        break
                if _stop.is_set():
                    break
                r = engine.summary(segs, mode, t0)
                library.add(p.name, r["segments"], "folder", mode, r["audio_seconds"], r["seconds"], folder, key)
                _job["done"] += 1
                _job["audio_seconds"] += r["audio_seconds"]
                _job["work_seconds"] += r["seconds"]
                if save_files:
                    _save_next_to(p, r)
            except Exception as e:                            # one bad file must not stop the rest
                traceback.print_exc()
                _job["failed"].append({"file": str(p.relative_to(root)), "error": str(e) or type(e).__name__})
            _job["bytes_done"] += _job["bytes_now"]
            _job.update(progress=0.0, bytes_now=0)
    except Exception as e:
        traceback.print_exc()
        _job["failed"].append({"file": str(root), "error": str(e) or type(e).__name__})
    finally:
        _awake(False)
        if keeper:
            keeper.terminate()
        _job.update(running=False, current=None, stopped=_stop.is_set(), finished=time.time())
