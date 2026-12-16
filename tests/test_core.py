import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import audio  # noqa: E402
import engine  # noqa: E402


def test_versions_match():
    ui = re.search(r'UI_VERSION = "([^"]+)"', (ROOT / "app/web/app.js").read_text("utf-8")).group(1)
    project = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text("utf-8"), re.M).group(1)
    assert ui == project == engine.VERSION


@pytest.mark.parametrize("raw, want", [
    ("AIْ mَodِelْ دَهْ", "AI model دَهْ"), ("عَنْدِي GِِِPU كَوَيسْ", "عَنْدِي GPU كَوَيسْ"), ("السَّلَامُ عَلَيْكُمْ", "السَّلَامُ عَلَيْكُمْ"),
])
def test_no_tashkeel_on_english(raw, want):
    assert engine.clean(raw) == want


@pytest.mark.parametrize("seconds", [0.01, 5, 18, 61, 600])
def test_split_covers_everything(seconds):
    wav = np.random.default_rng(0).normal(0, 0.1, int(seconds * audio.SR)).astype(np.float32)
    parts = audio.split(wav)
    assert parts[0][0] == 0 and parts[-1][1] == len(wav)
    assert all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
    assert all((b - a) / audio.SR <= 18.1 for a, b in parts)


def test_split_prefers_pauses():
    wav = np.random.default_rng(0).normal(0, 0.1, 30 * audio.SR).astype(np.float32)
    wav[12 * audio.SR: 13 * audio.SR] = 0
    cut = audio.split(wav)[0][1] / audio.SR
    assert 12 <= cut <= 13


def test_srt():
    srt = audio.to_srt([{"start": 0, "end": 10, "text": " ".join(["كَلِمَة"] * 18)}, {"start": 3661.5, "end": 3662, "text": "نَعَم"}])
    assert srt.startswith("1\n00:00:00,000 --> 00:00:05,000\n")
    assert "3\n01:01:01,500 --> 01:01:02,000\nنَعَم" in srt


def test_strip_tashkeel():
    assert audio.strip_tashkeel("مُشَكَّلٌ") == "مشكل"


def test_i18n_has_both_languages():
    js = (ROOT / "app/web/i18n.js").read_text("utf-8")
    en, ar = js.split("\n  ar: {")
    keys = lambda s: set(re.findall(r"^    (\w+):", s, re.M))
    assert keys(en) == keys(ar) and len(keys(en)) > 30
    html = (ROOT / "app/web/index.html").read_text("utf-8")
    assert set(re.findall(r'data-i18n(?:-ph)?="(\w+)"', html)) <= keys(en)


def test_server_guards(client):
    c = client
    assert c.get("/api/health").json()["app"] == "mushakkal"
    assert c.get("/").status_code == 200
    assert c.get("/api/health", headers={"host": "evil.example"}).status_code == 403
    assert c.post("/api/live?sr=16000", headers={"origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/live?sr=1", content=b"").status_code == 400
    lines = c.post("/api/transcribe?name=a.ogg", content=b"x", headers={"origin": "http://localhost:8799"}).text.splitlines()
    assert len(lines) == 2 and '"plain": "نعم"' in lines[1]


@pytest.fixture
def lib(tmp_path, monkeypatch):
    import library
    monkeypatch.setattr(library, "DATA", tmp_path / "data")
    return library


@pytest.fixture
def client(lib, monkeypatch):
    from starlette.testclient import TestClient
    import server
    monkeypatch.setattr(engine, "transcribe_file", lambda p, m: iter([{"start": 0, "end": 2, "text": "نَعَم", "progress": 1.0}]))
    return TestClient(server.app, base_url="http://localhost:8799")


def test_history(lib):
    seg = [{"start": 0, "end": 1, "text": "أَهْلًا يَا مَدْرَسَة"}]
    a = lib.add("one.ogg", seg, audio_seconds=60, work_seconds=5)
    b = lib.add("two.ogg", [{"start": 0, "end": 1, "text": "شُكْرًا"}])
    assert [s["id"] for s in lib.browse("اهلا مدرسه")["sessions"]] == [a]      # no tashkeel, hamza or ta marbuta needed
    assert [s["id"] for s in lib.browse("TWO")["sessions"]] == [b]
    assert lib.browse("100%")["sessions"] == []
    assert lib.browse("اهلا")["sessions"][0]["preview"] == "أهلا يا مدرسة"
    f = lib.folder_id("Lectures")
    assert lib.folder_id(" Lectures ") == f
    assert lib.update(a, title="Lesson 1", folder_id=f)
    assert [s["title"] for s in lib.browse(folder=str(f))["sessions"]] == ["Lesson 1"]
    assert [s["id"] for s in lib.browse(folder="none")["sessions"]] == [b]
    lib.update(a, segments=[{"start": 0, "end": 1, "text": "جَدِيد"}])
    assert lib.get(a)["plain"] == "جديد" and lib.get(a)["folder_id"] == f and lib.browse("مدرسه")["sessions"] == []
    lib.delete_folder(f)
    assert lib.get(a)["folder_id"] is None                                   # deleting a folder keeps its transcripts
    lib.delete(a)
    assert lib.get(a) is None and lib.browse()["totals"]["count"] == 1


def test_rename_folder_to_existing_name(lib):
    lib.folder_id("A")
    with pytest.raises(ValueError):
        lib.rename_folder(lib.folder_id("B"), "A")


def test_folder_job(lib, tmp_path, monkeypatch):
    import time
    import batch
    src = tmp_path / "تسجيلات"
    (src / "sub").mkdir(parents=True)
    for n in ("a.ogg", "bad.mp3", "sub/c.MP4", "notes.txt"):
        (src / n).write_bytes(n.encode())
    (src / "a.ogg.txt").write_text("mine")

    def fake(path, mode):
        if "bad" in path:
            raise ValueError("no audio")
        yield {"start": 0, "end": 3, "text": "نَعَم", "progress": 1.0}

    monkeypatch.setattr(engine, "transcribe_file", fake)

    def run():
        batch.start(str(src), save_files=True)
        for _ in range(100):
            if not batch.status()["running"]:
                return batch.status()
            time.sleep(0.05)

    s = run()
    assert (s["total"], s["done"], s["skipped"], len(s["failed"])) == (3, 2, 0, 1)
    assert (src / "a.ogg.txt").read_text() == "mine"                         # never overwrites
    assert (src / "sub/c.MP4.srt").exists()
    assert lib.browse()["folders"][0]["name"] == "تسجيلات"
    s = run()
    assert (s["done"], s["skipped"], len(s["failed"])) == (0, 2, 1)          # continues instead of repeating
    with pytest.raises(ValueError):
        batch.start(str(tmp_path / "missing"))


def test_api(client, lib):
    r = client.post("/api/transcribe?name=a.ogg&stream=false", content=b"x").json()
    assert r["plain"] == "نعم" and r["audio_seconds"] == 2 and lib.get(r["id"])["title"] == "a.ogg"
    assert "id" not in client.post("/api/transcribe?name=a.ogg&stream=false&save=false", content=b"x").json()
    assert client.patch(f"/api/sessions/{r['id']}", json={"title": "new"}).json() == {"ok": True}
    assert client.get("/api/library?q=new").json()["sessions"][0]["id"] == r["id"]
    assert client.get("/api/sessions/999").status_code == 404
    assert client.post("/api/batch", json={"folder": ""}).status_code == 400
    assert client.delete(f"/api/sessions/{r['id']}", headers={"origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/library", headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_openai_style(client):
    up = lambda **d: client.post("/v1/audio/transcriptions", files={"file": ("a.ogg", b"x")}, data=d)
    assert up(model="whisper-1").json() == {"text": "نَعَم"}
    assert up(response_format="text").text == "نَعَم"
    assert up(response_format="srt").text.startswith("1\n00:00:00,000 --> 00:00:02,000")


def test_recommended_setup(monkeypatch):
    sys.path.insert(0, str(ROOT))
    import check_device as cd
    monkeypatch.delenv("MUSHAKKAL_DEVICE", raising=False)
    card = lambda **k: [{"name": "X", "memory_gb": 8, "free_gb": 7, "driver": "570.10", "generation": 8.6, **k}]
    pick = lambda *a: (lambda r: (r["setup"], r["extra"]))(cd.recommend(*a))
    assert pick("Windows", "x86_64", card(), False, 16) == ("native", "cuda")
    assert pick("Windows", "x86_64", card(generation=6.1), False, 16) == ("native", "cpu")     # GTX 10
    assert pick("Linux", "x86_64", card(memory_gb=2), True, 16) == ("native", "cpu")
    assert pick("Linux", "x86_64", card(driver="470.1"), True, 16) == ("native", "cpu")
    assert pick("Darwin", "arm64", [], False, 8) == ("native", "cpu")
    assert pick("Darwin", "x86_64", [], True, 8) == ("docker", "cpu")
    assert pick("Darwin", "x86_64", [], False, 8)[0] == pick("Windows", "arm64", [], True, 8)[0] == "none"
