"""Local course utilities. Python 3.10+, FFmpeg/FFprobe for media commands."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import wave


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def key(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def prepare(args):
    profile = json.loads(read(args.profile))
    pron = profile.get("pronunciation", {})
    check(isinstance(pron, dict) and all(k and isinstance(v, str) and v for k, v in pron.items()),
          "Pronunciation must contain nonempty string pairs")
    pairs = re.compile("|".join(map(re.escape, sorted(pron, key=len, reverse=True)))) if pron else None
    voice = dict(profile["voice"])
    voice.pop("confirmed", None)
    rows = []
    for line in read(args.text).splitlines():
        line = line.strip()
        if not line:
            continue
        # Keep paragraph boundaries. Only split between complete sentences.
        parts = re.findall(r'.+?(?:[。！？!?]+[”’」』"]*|$)', line)
        display = spoken = ""
        for part in parts:
            sound = pairs.sub(lambda m: pron[m[0]], part) if pairs else part
            check(len(sound) <= args.limit, "Shorten a sentence manually before synthesis")
            if len(spoken + sound) > args.limit:
                rows.append((display, spoken))
                display = spoken = ""
            display += part
            spoken += sound
        if spoken:
            rows.append((display, spoken))
    check(rows, "No narration text")
    return [{"id": f"{i:03d}", "caption": text, "spoken": sound,
             "key": key([voice, sound])} for i, (text, sound) in enumerate(rows, 1)]


def run(binary, *args):
    r = subprocess.run([os.environ.get(binary.upper()) or binary, *map(str, args)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace")[-550:] or f"{binary} failed")
    return r.stdout


def ff(*args):
    return run("ffmpeg", "-nostdin", "-v", "error", "-xerror", *args)


def decode(source, out):
    check(source.is_file(), f"Missing audio: {source}")
    ff("-i", source.resolve(), "-map", "0:a:0", "-ac", 1, "-ar", 24000, "-c:a", "pcm_s16le", "-n", out)
    with wave.open(str(out)) as w:
        frames = w.getnframes()
        peak = 0
        while chunk := w.readframes(24000):
            samples = memoryview(chunk).cast("h")
            peak = max(peak, max(samples), -min(samples))
        check(frames and peak > 1, f"Silent or empty audio: {source.name}")
    return frames, round(20 * math.log10(peak / 32768), 2)


def merge(args):
    target = args.output
    check(target.suffix.lower() == ".wav" and not target.exists(), "Choose a new .wav path")
    check(len({p.resolve() for p in args.files}) == len(args.files), "Duplicate input path")
    spans, total = [], 0
    with tempfile.TemporaryDirectory() as temp:
        for i, src in enumerate(args.files):
            wav = Path(temp) / f"{i}.wav"
            length, peak = decode(src, wav)
            spans.append({"source": src.name, "start_ms": round(total/24),
                          "end_ms": round((total+length)/24), "peak_dbfs": peak})
            total += length
        with target.open("xb") as raw, wave.open(raw, "wb") as dst:
            dst.setparams((1, 2, 24000, 0, "NONE", ""))
            for i in range(len(spans)):
                with wave.open(str(Path(temp) / f"{i}.wav")) as w:
                    while data := w.readframes(24000):
                        dst.writeframesraw(data)
    return {"output": str(target), "duration_ms": round(total/24), "segments": spans}


def srt_check(path, duration):
    blocks = re.split(r"\n[ \t]*\n+", read(path).strip())
    stamp = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"
    last = 0
    warnings = []
    for n, block in enumerate(blocks, 1):
        lines = block.splitlines()
        check(len(lines) >= 3 and lines[0].isdigit() and "".join(lines[2:]).strip(), f"Invalid caption {n}")
        match = re.fullmatch(stamp + r"\s+-->\s+" + stamp, lines[1].strip())
        check(match, f"Invalid timecode {n}")
        values = list(map(int, match.groups()))
        start, end = [sum(v*k for v, k in zip(values[i:i+4], (3600000, 60000, 1000, 1))) for i in (0, 4)]
        check(last <= start < end <= duration, f"Overlap or out of range at caption {n}")
        last = end
        if len(lines) > 4 or any(len(line) > 20 for line in lines[2:]):
            warnings.append(n)
    return {"captions": len(blocks), "check_layout": warnings}


def inspect(args):
    media = args.media.resolve()
    check(media.is_file(), "Missing media")
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", media))
    tracks = info["streams"]
    audio = [s for s in tracks if s["codec_type"] == "audio"]
    video = [s for s in tracks if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")]
    check(audio, "Missing audio track")
    duration = round(float(info["format"]["duration"])*1000)
    check(duration > 0, "Missing duration")
    with tempfile.TemporaryDirectory() as tmp:
        frames, peak = decode(media, Path(tmp) / "check.wav")
    report = {"file": media.name, "duration_ms": duration, "decoded_audio_ms": round(frames/24),
              "audio_tracks": len(audio), "codec": audio[0]["codec_name"], "channels": audio[0]["channels"],
              "sample_rate": int(audio[0]["sample_rate"]), "mono_peak_dbfs": peak, "warnings": []}
    if args.video or media.suffix.lower() == ".mp4":
        check(video, "Missing video track")
    if video:
        ff("-i", media, "-map", "0:V:0", "-f", "null", "-")
        report["video"] = {k: video[0][k] for k in ("codec_name", "width", "height", "avg_frame_rate")}
    if abs(report["decoded_audio_ms"] - duration) > 500:
        report["warnings"].append("Check audio length against the timeline")
    if len(audio) > 1:
        report["warnings"].append("Multiple audio tracks. Only first checked")
    if peak < -45:
        report["warnings"].append("Very low peak. Listen before accepting")
    if args.srt:
        report.update(srt_check(args.srt, duration))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("prepare", help="Print JSON segments, one paragraph per take, split at sentence ends")
    p.add_argument("text", type=Path)
    p.add_argument("--profile", type=Path, default=Path(__file__).resolve().parents[1]/"assets/course-profile.json")
    p.add_argument("--limit", type=int, required=True)
    p.set_defaults(action=prepare)
    p = sub.add_parser("merge", help="Join verified takes in the order supplied. No silence added")
    p.add_argument("output", type=Path)
    p.add_argument("files", nargs="+", type=Path)
    p.set_defaults(action=merge)
    p = sub.add_parser("check", help="Decode first audio/video tracks and optionally validate SRT times")
    p.add_argument("media", type=Path)
    p.add_argument("--video", action="store_true")
    p.add_argument("--srt", type=Path)
    p.set_defaults(action=inspect)
    args = parser.parse_args()
    try:
        data = args.action(args)
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, wave.Error, EOFError) as err:
        parser.exit(1, f"Check failed: {err}\n")


if __name__ == "__main__":
    main()
