"""Audio helpers: decode any file, cut long audio into short pieces, write subtitles. No AI here."""
import re
import shutil
import subprocess

import numpy as np

SR = 16000
TASHKEEL = re.compile("[ً-ْٰ]")


def strip_tashkeel(text: str) -> str:
    return TASHKEEL.sub("", text)


def ffmpeg_path() -> str:
    """The system ffmpeg if there is one, otherwise the copy that ships with imageio-ffmpeg."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode(path: str) -> np.ndarray:
    """Any audio or video file -> 16 kHz mono float32."""
    r = subprocess.run([ffmpeg_path(), "-nostdin", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True)
    if not r.stdout:
        lines = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ValueError("This file has no readable audio. " + (lines[-1] if lines else ""))
    return np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768.0


def split(wav: np.ndarray, sr: int = SR, shortest: float = 8.0, longest: float = 18.0):
    """Cut long audio at its quietest moments. Returns [(start, end)] in samples.

    Every sample belongs to exactly one piece, so no speech can be lost between pieces.
    """
    hop = int(sr * 0.03)
    n = len(wav) // hop
    if n == 0:
        return [(0, len(wav))] if len(wav) else []
    rms = np.sqrt((wav[: n * hop].reshape(n, hop) ** 2).mean(1))
    width = 9                                                # ~0.27 s: prefer real pauses over gaps inside words
    smooth = np.convolve(np.pad(rms, width // 2, mode="edge"), np.ones(width) / width, mode="valid")
    lo, hi = int(shortest * sr / hop), int(longest * sr / hop)
    cuts, start = [0], 0
    while n - start > hi:
        start += lo + int(np.argmin(smooth[start + lo: start + hi]))
        cuts.append(start)
    edges = [c * hop for c in cuts] + [len(wav)]
    return list(zip(edges[:-1], edges[1:]))


def is_silent(wav: np.ndarray) -> bool:
    return len(wav) < 1600 or float(np.abs(wav).max()) < 0.003


def _stamp(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def to_srt(segments, words_per_cue: int = 9) -> str:
    """Subtitles. Times inside a piece are estimated from text length, so they are approximate."""
    out = []
    for s in segments:
        words = s["text"].split()
        if not words:
            continue
        cues = [" ".join(words[i:i + words_per_cue]) for i in range(0, len(words), words_per_cue)]
        sizes = [len(strip_tashkeel(c)) or 1 for c in cues]
        t, span = s["start"], s["end"] - s["start"]
        for cue, size in zip(cues, sizes):
            end = t + span * size / sum(sizes)
            out.append(f"{len(out) + 1}\n{_stamp(t)} --> {_stamp(end)}\n{cue}\n")
            t = end
    return "\n".join(out)
