"""Mushakkal web app and local API. Listens only on this computer. See docs/API.md."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import audio
import batch
import engine
import library

HOST = os.environ.get("MUSHAKKAL_HOST", "127.0.0.1")
PORT = int(os.environ.get("MUSHAKKAL_PORT", "8799"))
ALLOWED = {"127.0.0.1", "localhost"} | {h.strip() for h in os.environ.get("MUSHAKKAL_ALLOWED_HOSTS", "").split(",") if h.strip()}
IN_DOCKER = HOST != "127.0.0.1"

app = FastAPI(title="Mushakkal", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def only_this_computer(request: Request, call_next):
    """There is no password, so refuse other websites and unknown host names (cross-site requests, DNS rebinding)."""
    origin = request.headers.get("origin")
    ok = urlsplit("//" + request.headers.get("host", "")).hostname in ALLOWED
    if origin:
        ok = ok and urlsplit(origin).netloc == request.headers.get("host")
    if request.headers.get("sec-fetch-site") == "cross-site" and request.url.path.startswith("/api/"):
        ok = False
    if not ok:
        return JSONResponse({"detail": "Forbidden"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ValueError)
async def bad_value(_request, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.get("/api/health")
def health():
    s = engine.state
    return {"app": "mushakkal", "version": engine.VERSION, "phase": s["phase"], "device": s["device"], "error": s["error"],
            "percent": engine.download_percent() if s["phase"] == "downloading" else None}


@app.get("/api/device")
def device():
    return {"choices": engine.devices() if engine.state["phase"] == "ready" else [], "device": engine.state["device"]}


@app.post("/api/device")
def device_choose(d: dict):
    engine.choose_device(str(d.get("device", "")))
    return {"ok": True}


# ---------- transcribing ----------
@app.post("/api/live")
async def live(request: Request, sr: int, mode: str = "locked"):
    """Body: raw mono 16-bit little-endian PCM of one spoken phrase."""
    if mode not in (*engine.MODES, "preview") or not 8000 <= sr <= 192000:
        raise HTTPException(400, "bad mode or sample rate")
    body = await request.body()
    if len(body) > sr * 2 * 40:
        raise HTTPException(413, "phrase too long")
    pcm = np.frombuffer(body[: len(body) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
    t0 = time.time()
    try:
        text = await run_in_threadpool(engine.transcribe_piece, pcm, sr, mode)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"{type(e).__name__}: {e}")
    return {"text": text, "seconds": round(time.time() - t0, 2)}


@app.post("/api/transcribe")
async def transcribe(request: Request, name: str = "audio", mode: str = "locked", save: bool = True, stream: bool = True, source: str = "file"):
    """Body: the audio or video file itself.

    stream=true: one JSON object per line: {"segment": ...} for every finished piece, then {"done": ...} or {"error": ...}.
    stream=false: one JSON answer at the end.
    """
    if mode not in engine.MODES:
        raise HTTPException(400, "mode must be 'locked' or 'direct'")
    tmp = tempfile.NamedTemporaryFile(suffix=Path(name).suffix[:10] or ".bin", delete=False)
    try:
        with tmp:
            async for chunk in request.stream():
                tmp.write(chunk)
    except BaseException:
        os.remove(tmp.name)
        raise

    def work():
        t0, segs = time.time(), []
        try:
            for seg in engine.transcribe_file(tmp.name, mode):
                segs.append(seg)
                yield {"segment": seg}
            r = engine.summary(segs, mode, t0)
            if save and r["text"]:
                r["id"] = library.add(Path(name).name, r["segments"], source[:20], mode, r["audio_seconds"], r["seconds"])
            yield {"done": r}
        except Exception as e:
            traceback.print_exc()
            yield {"error": str(e) or type(e).__name__}
        finally:
            os.remove(tmp.name)

    if stream:
        return StreamingResponse((json.dumps(m, ensure_ascii=False) + "\n" for m in work()), media_type="application/x-ndjson")
    last = (await run_in_threadpool(lambda: list(work())))[-1]
    if "error" in last:
        raise HTTPException(422, last["error"])
    return last["done"]


@app.post("/v1/audio/transcriptions")
def openai_style(file: UploadFile = File(...), model: str = Form("locked"), response_format: str = Form("json")):
    """The same shape as OpenAI's transcription API, so tools with a changeable address can use this app. Any API key works."""
    mode = model if model in engine.MODES else "locked"
    name, t0 = Path(file.filename or "audio").name, time.time()
    with tempfile.NamedTemporaryFile(suffix=Path(name).suffix[:10] or ".bin", delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
    try:
        r = engine.summary(list(engine.transcribe_file(tmp.name, mode)), mode, t0)
    finally:
        os.remove(tmp.name)
    if r["text"]:
        library.add(name, r["segments"], "api", mode, r["audio_seconds"], r["seconds"])
    if response_format == "text":
        return PlainTextResponse(r["text"])
    if response_format == "srt":
        return PlainTextResponse(audio.to_srt(r["segments"]))
    if response_format == "verbose_json":
        return {"task": "transcribe", "language": "arabic", "duration": r["audio_seconds"], "text": r["text"],
                "segments": [{"id": i, **s} for i, s in enumerate(r["segments"])]}
    return {"text": r["text"]}


# ---------- whole folders ----------
@app.get("/api/batch")
def batch_status():
    return batch.status()


@app.post("/api/batch")
def batch_start(job: dict):
    return batch.start(str(job.get("folder", "")), job.get("mode", "locked"), bool(job.get("subfolders", True)), bool(job.get("save_files", False)))


@app.post("/api/batch/stop")
def batch_stop():
    batch.stop()
    return batch.status()


@app.post("/api/pick-folder")
def pick_folder():
    """Opens the normal folder window of this computer. A web page is not allowed to see folder paths by itself."""
    code = ("import sys,tkinter as t;from tkinter import filedialog as f;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
            "sys.stdout.buffer.write((f.askdirectory() or '').encode('utf-8'))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True)
    if r.returncode:
        raise HTTPException(501, "No folder window here")
    return {"folder": r.stdout.decode("utf-8")}


# ---------- history ----------
@app.get("/api/library")
def library_browse(q: str = "", folder: str = ""):
    return library.browse(q, folder)


@app.post("/api/sessions")
def session_add(s: dict):
    return {"id": library.add(str(s.get("title", "")), s.get("segments", []), str(s.get("source", "live"))[:20], str(s.get("mode", "locked")),
                              float(s.get("audio_seconds", 0)), float(s.get("work_seconds", 0)))}


@app.get("/api/sessions/{sid}")
def session_get(sid: int):
    s = library.get(sid)
    if not s:
        raise HTTPException(404, "No such transcript")
    return s


@app.patch("/api/sessions/{sid}")
def session_update(sid: int, changes: dict):
    if not library.update(sid, **changes):
        raise HTTPException(404, "No such transcript")
    return {"ok": True}


@app.delete("/api/sessions/{sid}")
def session_delete(sid: int):
    library.delete(sid)
    return {"ok": True}


@app.post("/api/folders")
def folder_add(f: dict):
    return {"id": library.folder_id(str(f.get("name", "")))}


@app.patch("/api/folders/{fid}")
def folder_rename(fid: int, f: dict):
    library.rename_folder(fid, str(f.get("name", "")))
    return {"ok": True}


@app.delete("/api/folders/{fid}")
def folder_delete(fid: int):
    library.delete_folder(fid)
    return {"ok": True}


@app.get("/api/connect")
def connect(request: Request):
    """What the Connect page needs to show commands that are ready to copy on this computer."""
    return {"url": f"http://{request.headers['host']}", "docker": IN_DOCKER, "windows": sys.platform == "win32",
            "python": sys.executable, "mcp": str(Path(__file__).resolve().parent / "mcp_server.py")}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))


# ---------- start ----------
def running(port: int = PORT):
    """Health of a Mushakkal that is already running, or None."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3) as r:
            h = json.load(r)
            return h if h.get("app") == "mushakkal" else None
    except Exception:
        return None


def main():
    import uvicorn
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    url = f"http://localhost:{a.port}"
    old = running(a.port)
    if old:
        print(f"\n  Mushakkal {old['version']} is already running: {url}")
        if old["version"] != engine.VERSION:
            print("  That is a different version. Close its window, then start again.")
        if not a.no_browser:
            webbrowser.open(url)
        return

    def open_when_up():
        for _ in range(240):
            if running(a.port):
                webbrowser.open(url)
                return
            time.sleep(0.5)

    if not a.no_browser:
        threading.Thread(target=open_when_up, daemon=True).start()
    threading.Thread(target=engine.get_model, daemon=True).start()
    print(f"\n  Mushakkal is at {url}\n  Keep this window open while you use it. Close it to stop.\n", flush=True)
    uvicorn.run(app, host=HOST, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
