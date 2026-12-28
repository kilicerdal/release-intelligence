"""Encode the local Playwright recording and verify every frame can be decoded."""

import argparse
import json
import subprocess
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

parser = argparse.ArgumentParser()
parser.add_argument("--v2", action="store_true")
parser.add_argument("--lab", action="store_true")
args = parser.parse_args()
v2, lab = args.v2, args.lab
video = Path(
    "showcase/Release-Intelligence-v4.1.mp4"
    if lab
    else "showcase/Release-Intelligence-v2.mp4"
    if v2
    else "showcase/Release-Intelligence.mp4"
)
video.parent.mkdir(exist_ok=True)
source = Path(".local/lab-tour" if lab else ".local/v2-tour" if v2 else ".local/tour")
binary = get_ffmpeg_exe()
subprocess.run(
    [
        binary,
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source / "walkthrough.webm"),
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "fast",
        "-threads",
        "4",
        "-crf",
        "17",
        "-movflags",
        "+faststart",
        str(video),
    ],
    check=True,
)
subprocess.run(
    [
        binary,
        "-nostdin",
        "-loglevel",
        "error",
        "-xerror",
        "-i",
        str(video),
        "-f",
        "null",
        "-",
    ],
    check=True,
)
chapters = json.loads((source / "chapters.json").read_text())
assert len(chapters) == (19 if lab else 12 if v2 else 16)
lines = [
    "# Release Intelligence walkthrough",
    "",
    f"[Watch the captioned recording]({video.name})",
    "",
    "A silent recording of a local production build. The study and database drills are recorded evidence. The replay, rollout simulation and practice decision run during the walkthrough."
    if lab
    else "Times are approximate. The recording uses a local production build with an isolated database.",
    "",
]
for c in chapters:
    minutes, seconds = divmod(c["time"], 60)
    lines.extend(
        [
            f"**{minutes}:{seconds:02d} · {c['label'].title().replace('Ai', 'AI')}**",
            c["caption"],
            "",
        ]
    )
video.with_suffix(".md").write_text("\n".join(lines))
print("Decoded", video, video.stat().st_size)
