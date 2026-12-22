#!/usr/bin/env python3
"""Speech to text with GigaAM v3, word-level times, written as ElevenLabs Scribe JSON.

Replaces ElevenLabs in the editing skills: they read this file as if Scribe wrote it.
  - video-use:            --edit-dir <videos>/edit  ->  <edit>/transcripts/<name>.json (its cache path)
  - Herk Edit Kit:        default                   ->  <name>.json next to the source
  - talking-head-b-roll:  --b-roll                  ->  transcript.json next to the video (its own shape)
  - claude-editing-skills: --groq                   ->  <name>.transcript.json next to the clip (Groq shape)

Usage:
    python gigaam_words.py VIDEO [VIDEO ...]           # <name>.json next to each file
    python gigaam_words.py FOLDER --edit-dir FOLDER/edit
    python gigaam_words.py VIDEO -o transcript.json
    python gigaam_words.py VIDEO --b-roll
Options: --audio-track N (0-based), --model v3_e2e_rnnt, --device cpu|mps|cuda, --force.

Everything runs on this computer; the model (~0.5 GB) is downloaded once by gigaam into ~/.cache/gigaam.
GigaAM transcribes at most 25 s per call, so the audio is split at pauses into pieces of <= 22 s.
"""

from __future__ import annotations

import argparse
import array
import json
import math
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

SAMPLE_RATE = 16000
CHUNK_S = 22.0
MIN_CHUNK_S = 5.0
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi", ".mts", ".mxf"}


# ------------------------------------------------------------------ audio
def extract_audio(src: Path, dest: Path, audio_track: int) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(src), "-map", f"0:a:{audio_track}",
                    "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(dest)], check=True)


def read_pcm(wav_path: Path) -> array.array:
    with wave.open(str(wav_path), "rb") as w:
        return array.array("h", w.readframes(w.getnframes()))


def peak_dbfs(samples: array.array) -> float:
    peak = max((abs(s) for s in samples), default=0)
    return 20 * math.log10(peak / 32768) if peak else float("-inf")


def pauses(wav_path: Path) -> list[float]:
    """Middles of the pauses ffmpeg hears (-35 dB for 0.3 s or longer)."""
    err = subprocess.run(["ffmpeg", "-nostdin", "-i", str(wav_path), "-af", "silencedetect=noise=-35dB:d=0.3",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return [(a + b) / 2 for a, b in zip(starts, ends)]


def chunks(total: float, pause_points: list[float]) -> list[tuple[float, float]]:
    """Pieces of <= CHUNK_S, each ending in a pause when there is one."""
    out, start = [], 0.0
    while total - start > CHUNK_S:
        inside = [p for p in pause_points if start + MIN_CHUNK_S < p <= start + CHUNK_S]
        end = inside[-1] if inside else start + CHUNK_S
        out.append((start, end))
        start = end
    out.append((start, total))
    return out


def write_piece(samples: array.array, a: float, b: float, dest: Path) -> None:
    with wave.open(str(dest), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(samples[int(a * SAMPLE_RATE):int(b * SAMPLE_RATE)].tobytes())


# ------------------------------------------------------------------ transcript
def scribe_json(words: list[tuple[str, float, float]], duration: float, model_name: str, src: Path) -> dict:
    """Scribe shape: words with type word/spacing, speaker_id, seconds on the source timeline."""
    items: list[dict] = []
    for i, (text, start, end) in enumerate(words):
        if i:
            prev_end = words[i - 1][2]
            items.append({"text": " ", "start": prev_end, "end": max(prev_end, start),
                          "type": "spacing", "speaker_id": "speaker_0"})
        items.append({"text": text, "start": start, "end": end, "type": "word", "speaker_id": "speaker_0",
                      "logprob": 0.0})
    return {
        "language_code": "rus",
        "language_probability": 1.0,
        "text": " ".join(t for t, _, _ in words),
        "audio_duration_secs": round(duration, 3),
        "words": items,
        "transcriber": {"engine": "gigaam", "model": model_name, "source": src.name},
    }


def probe_video(src: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(src)],
                         capture_output=True, text=True).stdout
    info = json.loads(out or "{}")
    stream = (info.get("streams") or [{}])[0]
    num, _, den = (stream.get("r_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return {"file": src.name, "width": stream.get("width"), "height": stream.get("height"),
            "fps": round(fps, 3), "duration": round(float(info.get("format", {}).get("duration") or 0), 3)}


def b_roll_json(scribe: dict, src: Path) -> dict:
    """talking-head-b-roll shape: video info, plain words, lines split at sentence ends."""
    words = [{"text": w["text"], "start": w["start"], "end": w["end"]} for w in scribe["words"] if w["type"] == "word"]
    lines, current = [], []
    for w in words:
        current.append(w)
        if re.search(r"[.!?…]+[»\"')]*$", w["text"]):
            lines.append(current)
            current = []
    if current:
        lines.append(current)
    return {"video": probe_video(src), "engine": f"gigaam {scribe['transcriber']['model']}", "words": words,
            "lines": [{"start": ln[0]["start"], "end": ln[-1]["end"], "text": " ".join(w["text"] for w in ln)}
                      for ln in lines]}


def groq_json(scribe: dict, src: Path) -> dict:
    """claude-editing-skills shape (Groq verbose_json): words with `word`, segments = sentences."""
    b = b_roll_json(scribe, src)
    return {"text": scribe["text"], "duration": scribe["audio_duration_secs"], "model": b["engine"],
            "segments": b["lines"],
            "words": [{"word": w["text"], "start": w["start"], "end": w["end"]} for w in b["words"]]}


def transcribe_file(model, model_name: str, src: Path, audio_track: int) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "all.wav"
        extract_audio(src, wav, audio_track)
        samples = read_pcm(wav)
        duration = len(samples) / SAMPLE_RATE
        peak = peak_dbfs(samples)
        if peak < -60.0:
            raise RuntimeError(f"audio track {audio_track} of {src.name} is silent (peak {peak:.1f} dBFS); "
                               "try --audio-track 1")
        words: list[tuple[str, float, float]] = []
        for n, (a, b) in enumerate(chunks(duration, pauses(wav))):
            piece = Path(tmp) / f"{n}.wav"
            write_piece(samples, a, b, piece)
            result = model.transcribe(str(piece), word_timestamps=True)
            for w in result.words or []:
                text = w.text.strip()
                if not text:
                    continue
                start = round(min(a + w.start, b), 3)
                end = round(min(a + w.end, b), 3)
                if words and start < words[-1][2]:   # never overlap the previous word
                    start = words[-1][2]
                words.append((text, start, max(start, end)))
    return scribe_json(words, duration, model_name, src)


# ------------------------------------------------------------------ cli
def out_path(src: Path, args) -> Path:
    if args.output:
        return Path(args.output).resolve()
    if args.b_roll:  # talking-head-b-roll reads transcript.json in the working folder
        return src.parent / "transcript.json"
    if args.groq:  # claude-editing-skills reads <name>.transcript.json next to the clip
        return src.with_name(src.stem + ".transcript.json")
    if args.edit_dir:  # video-use: transcripts/<stem>.json, .trackN for other tracks
        suffix = "" if args.audio_track == 0 else f".track{args.audio_track}"
        return Path(args.edit_dir).resolve() / "transcripts" / f"{src.stem}{suffix}.json"
    return src.with_suffix(".json")


def expand(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw).expanduser().resolve()
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTS and not f.name.startswith("."))
        elif p.exists():
            files.append(p)
        else:
            sys.exit(f"not found: {p}")
    return files


def load_model(name: str, device: str | None):
    import warnings
    warnings.filterwarnings("ignore")
    import inspect
    import gigaam
    import torch
    # torch 2.16 on Apple Silicon: the oneDNN LSTM in the RNNT decoder fails with
    # "could not create a primitive"; the plain CPU kernel works and gives the same text.
    torch.backends.mkldnn.enabled = False
    model = gigaam.load_model(name, device=device) if device else gigaam.load_model(name)
    if "word_timestamps" not in inspect.signature(model.transcribe).parameters:
        sys.exit("this gigaam has no word timestamps (PyPI 0.1.x); install the GitHub version: "
                 'pip install -U "gigaam[torch] @ git+https://github.com/salute-developers/GigaAM"')
    return model


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GigaAM v3 -> word-level JSON in ElevenLabs Scribe format")
    ap.add_argument("inputs", nargs="+", help="video/audio files or folders with videos")
    ap.add_argument("-o", "--output", help="output JSON (single input only)")
    ap.add_argument("--edit-dir", help="video-use edit folder: writes <edit-dir>/transcripts/<name>.json")
    ap.add_argument("--audio-track", type=int, default=0, help="0-based audio track (OBS: 1 = mic)")
    ap.add_argument("--model", default="v3_e2e_rnnt",
                    help="v3_e2e_rnnt: punctuation and capitals (default); v3_rnnt / v3_ctc: plain lowercase")
    ap.add_argument("--device", default=None, help="cpu, mps or cuda (default: cuda if present, else cpu)")
    ap.add_argument("--b-roll", action="store_true",
                    help="talking-head-b-roll format: transcript.json next to the video (video info + lines)")
    ap.add_argument("--groq", action="store_true",
                    help="claude-editing-skills format: <name>.transcript.json next to each clip")
    ap.add_argument("--force", action="store_true", help="transcribe again even if the JSON exists")
    args = ap.parse_args(argv)
    if args.b_roll and args.groq:
        sys.exit("choose one of --b-roll / --groq")

    files = expand(args.inputs)
    if (args.output or args.b_roll) and len(files) != 1:
        sys.exit("-o and --b-roll work with exactly one input file")
    todo = [(f, out_path(f, args)) for f in files]
    pending = [(f, o) for f, o in todo if args.force or not o.exists()]
    for f, o in todo:
        if (f, o) not in pending:
            print(f"cached: {o}")
    if not pending:
        return 0

    t0 = time.time()
    model = load_model(args.model, args.device)
    print(f"model {args.model} loaded in {time.time() - t0:.0f}s", flush=True)
    failed = 0
    for src, dest in pending:
        t1 = time.time()
        try:
            data = transcribe_file(model, args.model, src, args.audio_track)
        except Exception as e:  # noqa: BLE001 - report and go on with the next file
            failed += 1
            print(f"FAILED {src.name}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            continue
        n = sum(1 for w in data["words"] if w["type"] == "word")
        seconds = data["audio_duration_secs"]
        if args.b_roll or args.groq:
            data = b_roll_json(data, src) if args.b_roll else groq_json(data, src)
            for ln in data["lines" if args.b_roll else "segments"]:
                print(f"  [{ln['start']:7.2f} - {ln['end']:7.2f}] {ln['text']}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(data, ensure_ascii=False, indent=1))
        print(f"ok {src.name}: {n} words, {seconds:.1f}s audio, {time.time() - t1:.0f}s -> {dest}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
