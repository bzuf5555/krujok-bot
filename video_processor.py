"""
FFmpeg yordamida videoni Telegram кружок (video_note) formatiga o'zgartiradi.
Videoni markazdan kvadrat (1:1) shaklga kesib, 512x512 ga kichraytiradi.
"""

import os
import subprocess
import tempfile

MAX_DURATION_SEC = 60
TARGET_SIZE_PX = 512


def process_video_for_circle(input_path: str) -> str:
    """
    Berilgan video faylni кружок formatiga o'zgartiradi.

    Returns: qayta ishlangan fayl yo'li (caller o'chirishi shart)
    Raises: RuntimeError — FFmpeg muvaffaqiyatsiz bo'lsa
    """
    fd, output_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)

    # Markazdan kvadrat crop + 512x512 ga scale + 60s limit
    vf_filter = (
        f"crop=min(iw\\,ih):min(iw\\,ih),"
        f"scale={TARGET_SIZE_PX}:{TARGET_SIZE_PX}"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-t", str(MAX_DURATION_SEC),
        "-vf", vf_filter,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        output_path,
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300,
    )

    if result.returncode != 0:
        try:
            os.unlink(output_path)
        except OSError:
            pass
        error_tail = result.stderr[-600:] if result.stderr else "noma'lum xato"
        raise RuntimeError(f"FFmpeg xatosi:\n{error_tail}")

    return output_path


def check_ffmpeg() -> bool:
    """FFmpeg o'rnatilganligini tekshiradi."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
