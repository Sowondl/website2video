import asyncio
import glob
import os
import random
from typing import Tuple

import imageio_ffmpeg
from app.models import Storyboard

_FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def _pick_music(duration: float) -> str:
    music_dir = "assets/music"
    tracks = glob.glob(os.path.join(music_dir, "*.wav")) + glob.glob(
        os.path.join(music_dir, "*.mp3")
    )
    return random.choice(tracks) if tracks else ""


async def encode_video(
    storyboard: Storyboard, frames_dir: str, output_dir: str
) -> Tuple[str, str]:
    video_path = os.path.join(output_dir, "video.mp4")
    poster_path = os.path.join(output_dir, "poster.png")
    duration = storyboard.total_duration
    fps = 24
    pattern = os.path.join(frames_dir, "frame_%06d.png")
    music = _pick_music(duration)

    cmd = [_FFMPEG, "-y", "-framerate", str(fps), "-i", pattern]
    if music:
        cmd += ["-i", music]
    cmd += [
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-t", f"{duration:.2f}",
    ]
    if music:
        fade_out = max(0.0, duration - 2.0)
        cmd += [
            "-c:a", "aac", "-b:a", "192k",
            "-af", f"afade=t=in:st=0:d=1,afade=t=out:st={fade_out:.2f}:d=2",
            "-shortest",
        ]
    cmd += ["-movflags", "+faststart", video_path]

    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed:\n{stderr.decode()[-800:]}")

    mid = duration / 2
    poster_cmd = [
        _FFMPEG, "-y",
        "-ss", f"{mid:.2f}",
        "-i", video_path,
        "-frames:v", "1",
        "-q:v", "2",
        poster_path,
    ]
    proc2 = await asyncio.create_subprocess_exec(
        *poster_cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    await proc2.communicate()

    return video_path, poster_path
