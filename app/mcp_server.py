"""MCP tools for AI assistants (Claude and others). Uses the running app when it is open, otherwise works by itself."""
import functools
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

APP = f"http://127.0.0.1:{os.environ.get('MUSHAKKAL_PORT', '8799')}"
mcp = MCPServer("mushakkal")


def tool(f):
    """Register a tool. Expected problems reach the assistant as a clear message instead of a hidden crash."""
    @functools.wraps(f)
    def safe(*a, **k):
        try:
            return f(*a, **k)
        except (ValueError, OSError, RuntimeError) as e:
            raise ToolError(str(e) or type(e).__name__) from e
    return mcp.tool()(safe)


def _call(path: str, body=None, method: str | None = None, headers: dict | None = None):
    """Ask the running app. Raises ConnectionError when the app is closed."""
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    head = {"Content-Type": "application/json"} if isinstance(body, dict) else {}
    req = urllib.request.Request(APP + path, data=data, method=method, headers={**head, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=4 * 3600 if body is not None else 10) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            detail = json.load(e).get("detail")
        except Exception:
            detail = None
        raise ValueError(detail or str(e))
    except urllib.error.URLError as e:
        raise ConnectionError(str(e.reason))


def _app_phase() -> str | None:
    try:
        h = _call("/api/health")
        return h.get("phase") if h.get("app") == "mushakkal" else None
    except Exception:
        return None


@tool
def transcribe_arabic(path: str, mode: str = "locked", save: bool = True) -> dict:
    """Transcribe one Arabic audio or video file (wav, mp3, m4a, ogg/opus voice note, webm, mp4...) into text with
    full tashkeel (diacritics). Runs locally; nothing is uploaded. For many files use transcribe_folder.

    path: absolute path to the file on this computer.
    mode: 'locked' (default, best for dialect, voice notes and normal talk) or 'direct' (formal Arabic read aloud).
    save: also keep the transcript in the app's history.
    Returns text (with tashkeel), plain (without), segments with start/end seconds, audio_seconds and seconds taken.
    """
    file = Path(path).expanduser()
    if mode not in ("locked", "direct"):
        raise ValueError("mode must be 'locked' or 'direct'")
    if not file.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    if _app_phase() == "ready":
        query = urllib.parse.urlencode({"name": file.name, "mode": mode, "save": save, "stream": False, "source": "ai"})
        with file.open("rb") as f:
            return _call(f"/api/transcribe?{query}", f, "POST", {"Content-Length": str(file.stat().st_size), "Content-Type": "application/octet-stream"})
    import engine
    import library
    t0 = time.time()
    r = engine.summary(list(engine.transcribe_file(str(file), mode)), mode, t0)
    if save and r["text"]:
        r["id"] = library.add(file.name, r["segments"], "ai", mode, r["audio_seconds"], r["seconds"])
    return r


@tool
def transcribe_folder(folder: str, mode: str = "locked", subfolders: bool = True, save_files: bool = False) -> dict:
    """Start transcribing every audio and video file in a folder, in the background. Returns at once; check with
    folder_status. Files already in the history are skipped, so calling it again continues an interrupted job.
    The Mushakkal app must be open. Results go to the history, in a folder with the same name.

    folder: absolute path. save_files: also write .txt and .srt files next to each recording (ask the user first).
    """
    if _app_phase() is None:
        raise ValueError("The Mushakkal app is closed. Ask the user to open it (start.bat or start.sh), then try again.")
    return _call("/api/batch", {"folder": folder, "mode": mode, "subfolders": subfolders, "save_files": save_files})


@tool
def folder_status() -> dict:
    """Progress of the folder job: total, done, skipped, failed, the current file and the estimated seconds left."""
    return _call("/api/batch")


@tool
def search_transcripts(query: str = "", limit: int = 20) -> dict:
    """Search the saved transcripts by words in the title or text (tashkeel is ignored). An empty query lists the newest."""
    if _app_phase() is not None:
        r = _call("/api/library?" + urllib.parse.urlencode({"q": query}))
    else:
        import library
        r = library.browse(query)
    return {"found": len(r["sessions"]), "transcripts": r["sessions"][:limit], "totals": r["totals"]}


@tool
def get_transcript(id: int) -> dict:
    """The full text of one saved transcript, with tashkeel (text) and without (plain), and its timed segments."""
    if _app_phase() is not None:
        return _call(f"/api/sessions/{int(id)}")
    import library
    s = library.get(id)
    if not s:
        raise ValueError("No such transcript")
    return s


if __name__ == "__main__":
    mcp.run()
