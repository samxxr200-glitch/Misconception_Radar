"""Turn the raw Playwright recording into the submission MP4.

- adds a title card and an end card
- adds a caption bar for each step of the walkthrough
- speeds up the waiting-for-the-model segments, and says so on screen with the real time taken

Usage:  python tools/make_video.py --events .tmp/video/events.json --sheets 4 --out docs/misconception_radar_demo.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C\\:/Windows/Fonts/segoeui.ttf"
FONT_B = "C\\:/Windows/Fonts/segoeuib.ttf"
W, H, FPS = 1440, 900, 25


def run(args):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def txt(work: Path, name: str, text: str) -> str:
    p = work / f"{name}.txt"
    p.write_text(text, encoding="utf-8")
    return str(p).replace("\\", "/").replace(":", "\\:")


def caption_filter(work, name, text, tag=None):
    f = (f"drawbox=x=0:y=ih-92:w=iw:h=92:color=0x111827@0.88:t=fill,"
         f"drawtext=fontfile='{FONT}':textfile='{txt(work, name, text)}':fontcolor=white:fontsize=30:"
         f"x=40:y=h-92+(92-th)/2")
    if tag:
        f += (f",drawbox=x=iw-470:y=20:w=450:h=64:color=0xb45309@0.95:t=fill,"
              f"drawtext=fontfile='{FONT_B}':textfile='{txt(work, name + '_tag', tag)}':fontcolor=white:"
              f"fontsize=28:x=w-470+(450-tw)/2:y=20+(64-th)/2")
    return f


def card(work, name, lines, seconds):
    """lines: list of (text, size, bold)"""
    y, parts = 250, []
    for i, (t, size, bold) in enumerate(lines):
        parts.append(f"drawtext=fontfile='{FONT_B if bold else FONT}':textfile='{txt(work, f'{name}_{i}', t)}':"
                     f"fontcolor=white:fontsize={size}:x=(w-tw)/2:y={y}")
        y += int(size * 1.9)
    out = work / f"{name}.mp4"
    run(["-f", "lavfi", "-i", f"color=c=0x0f172a:s={W}x{H}:r={FPS}:d={seconds}",
         "-vf", ",".join(parts), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)])
    return out


def clip(work, name, src, start, end, caption, speed=1.0, tag=None):
    out = work / f"{name}.mp4"
    vf = []
    if speed != 1.0:
        vf.append(f"setpts=PTS/{speed}")
    vf.append(f"fps={FPS}")
    vf.append(caption_filter(work, name, caption, tag))
    run(["-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", str(src), "-an",
         "-vf", ",".join(vf), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--sheets", type=int, required=True)
    ap.add_argument("--model", default="Gemini 3.5 Flash")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    meta = json.loads(Path(a.events).read_text())
    src = Path(meta["video"])
    ev = {e["event"]: e["t"] for e in meta["events"]}
    work = Path(a.events).parent / "build"
    work.mkdir(exist_ok=True)

    parts = [card(work, "title", [
        ("Misconception Radar", 72, True),
        ("Proof of concept  -  The Future of Education Challenge", 34, False),
        ("Photos of a class's worksheets in  ->  WHY students are wrong,", 30, False),
        ("WHO needs which help, and a 10-minute reteach activity out.", 30, False),
        ("Real recording of the running app. Waiting for the AI model is sped up and labelled.", 24, False),
    ], 7)]

    def seg(name, a_, b_, cap, speed=1.0, tag=None):
        if a_ in ev and b_ in ev and ev[b_] > ev[a_] + 0.3:
            parts.append(clip(work, name, src, ev[a_], ev[b_], cap, speed, tag))

    parts.append(clip(work, "s0", src, max(0, ev["loaded"] - 3), ev["loaded"],
                      f"Teacher app (Streamlit). Reader + diagnosis model: {a.model}"))
    seg("s1", "loaded", "answer_key",
        "1. Worksheet + answer key. Every question is designed to expose a known misconception.")
    seg("s2", "answer_key", "analyse_start",
        f"2. Upload photos: {a.sheets} synthetic demo sheets (computer handwriting, not real students).")

    wait = ev["analyse_done"] - ev["analyse_start"]
    speed = max(1.0, wait / 8)
    seg("s3", "analyse_start", "analyse_done",
        f"The model only TRANSCRIBES answers exactly as written. Code grades them. Real time: {wait:.0f} s",
        speed, f"SPED UP x{speed:.0f}" if speed > 1.5 else None)
    seg("s4", "analyse_done", "review",
        "3. Teacher review table: empty here, because every wrong answer matched an exact rule.")
    seg("s5", "review", "report",
        "4. Class report: wrong answers matched to known wrong procedures, students grouped.")

    if "reteach_start" in ev:
        seg("s6", "report", "reteach_start", "5. Ask for tomorrow's reteach activities.")
        wait2 = ev["reteach_done"] - ev["reteach_start"]
        sp2 = max(1.0, wait2 / 5)
        seg("s7", "reteach_start", "reteach_done", f"LLM drafts a chalkboard-only activity. Real time: {wait2:.0f} s",
            sp2, f"SPED UP x{sp2:.0f}" if sp2 > 1.5 else None)
        seg("s8", "reteach_done", "reteach_shown",
            "10-minute activity per top misconception, with a quick check question.")
        seg("s9", "reteach_shown", "end", "Every model call is logged: latency, tokens, cost.")
    else:
        seg("s9", "report", "end", "Every model call is logged: latency, tokens, cost.")

    parts.append(card(work, "end", [
        ("The model reads and suggests.  Code grades and counts.  The teacher decides.", 34, True),
        ("Why: LLMs are unreliable at arithmetic and tend to 'fix' a child's wrong answer,", 28, False),
        ("which would erase the very signal the teacher needs.", 28, False),
        ("Code + case study: see the submitted PDF.", 26, False),
    ], 7))

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts))
    run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "23", "-movflags", "+faststart", a.out])
    print("wrote", a.out, f"{Path(a.out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
