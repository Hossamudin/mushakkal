"""Command line: python app/cli.py voice.ogg [more files or folders] [--mode direct] [--srt] [--plain] [--save]
Check the installation with a real recording:  python app/cli.py --test"""
import argparse
import sys
import time
from pathlib import Path

import audio
import batch
import engine
import library


def test() -> int:
    """Transcribes a 25-second sample and compares it with what was really said."""
    from huggingface_hub import hf_hub_download
    engine.get_model()
    sample = hf_hub_download(engine.BASE[0], "tests/audio/ar_eg-1795__row_000336.wav", revision=engine.BASE[1])
    t0 = time.time()
    r = engine.summary(list(engine.transcribe_file(sample)), "locked", t0)
    ok = all(w in r["plain"] for w in ("1988", "صناديق", "التصويت"))
    print(r["text"])
    print(f"\n{'WORKING' if ok else 'FAILED: unexpected text'}. Device: {engine.state['device']}. {r['audio_seconds']:.0f} s of audio took {r['seconds']} s "
          f"({r['audio_seconds'] / max(r['seconds'], 0.1):.1f}x real time).")
    return int(not ok)


def main():
    p = argparse.ArgumentParser(description="Arabic speech to text with tashkeel.")
    p.add_argument("files", nargs="*")
    p.add_argument("--mode", choices=engine.MODES, default="locked")
    p.add_argument("--plain", action="store_true", help="print without tashkeel")
    p.add_argument("--srt", action="store_true", help="also save subtitles next to each file")
    p.add_argument("--save", action="store_true", help="also keep the transcript in the app's history")
    p.add_argument("--test", action="store_true", help="check that everything works, with a sample recording from the model's authors")
    a = p.parse_args()
    if not a.files and not a.test:
        p.error("give a file, a folder, or --test")
    sys.stdout.reconfigure(encoding="utf-8")
    if a.test:
        sys.exit(test())
    files = [x for f in a.files for x in (batch.find(Path(f), True) if Path(f).is_dir() else [Path(f)])]
    failed = 0
    for f in map(str, files):
        t0, segs = time.time(), []
        try:
            for s in engine.transcribe_file(f, a.mode):
                segs.append(s)
                print(f"\r{f}: {s['progress']:.0%} ", end="", file=sys.stderr, flush=True)
        except (ValueError, OSError) as e:
            failed += 1
            print(f"{f}: {e}", file=sys.stderr)
            continue
        r = engine.summary(segs, a.mode, t0)
        print(f"({r['audio_seconds']:.0f} s of audio in {r['seconds']} s, {engine.state['device']})", file=sys.stderr)
        if a.save and r["text"]:
            library.add(Path(f).name, r["segments"], "command", a.mode, r["audio_seconds"], r["seconds"])
        print(r["plain"] if a.plain else r["text"])
        if a.srt:
            out = Path(f).with_suffix(".srt")
            out.write_text(audio.to_srt(r["segments"]), encoding="utf-8-sig")
            print(f"Saved {out}", file=sys.stderr)
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
