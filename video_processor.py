"""
FFmpeg yordamida videoni Telegram кружок (video_note) formatiga o'zgartiradi.
Videoni markazdan kvadrat (1:1) shaklga kesib, 512x512 ga kichraytiradi.
"""

import logging
import os
import subprocess
import tempfile

logger = logging.getLogger(__name__)

MAX_DURATION_SEC = 60
TARGET_SIZE_PX = 512
MAX_DIMENSION_PX = 1280  # server RAM cheklovi sababli


class VideoResolutionError(Exception):
    """Video o'lcham server uchun juda katta."""


def process_video_for_circle(input_path: str) -> str:
    """
    Berilgan video faylni кружок formatiga o'zgartiradi.

    Returns: qayta ishlangan fayl yo'li (caller o'chirishi shart)
    Raises:
        VideoResolutionError — video o'lcham juda katta bo'lsa
        RuntimeError        — FFmpeg muvaffaqiyatsiz bo'lsa
    """
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate",
            "-of", "default=noprint_wrappers=1",
            input_path,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )

    width = height = 0
    if probe.returncode == 0:
        for line in probe.stdout.splitlines():
            if line.startswith("width="):
                width = int(line.split("=")[1])
            elif line.startswith("height="):
                height = int(line.split("=")[1])
        logger.info("ffprobe: %s", probe.stdout.strip())
    else:
        logger.warning("ffprobe xatosi: %s", probe.stderr.strip()[:300])

    if width > MAX_DIMENSION_PX or height > MAX_DIMENSION_PX:
        raise VideoResolutionError(
            f"Video o'lcham juda katta: {width}×{height} piksel.\n"
            f"Maksimal ruxsat: {MAX_DIMENSION_PX}×{MAX_DIMENSION_PX} piksel.\n"
            f"Iltimos, videoni kichikroq o'lchamda yuboring\n"
            f"(masalan, Telegram da 'Fayl sifatida' emas, 'Video' sifatida yuboring)."
        )

    fd, output_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)

    vf_filter = (
        f"scale={TARGET_SIZE_PX}:{TARGET_SIZE_PX}"
        f":force_original_aspect_ratio=increase:flags=fast_bilinear,"
        f"crop={TARGET_SIZE_PX}:{TARGET_SIZE_PX}"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel", "warning",
        "-i", input_path,
        "-t", str(MAX_DURATION_SEC),
        "-vf", vf_filter,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "28",
        "-threads", "1",
        "-c:a", "aac",
        "-b:a", "64k",
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        output_path,
    ]

    logger.info("FFmpeg boshlandi: %s", " ".join(cmd))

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
        stderr_tail = result.stderr[-1000:] if result.stderr else "noma'lum xato"
        logger.error("FFmpeg muvaffaqiyatsiz (rc=%d):\n%s", result.returncode, stderr_tail)
        raise RuntimeError(f"FFmpeg xatosi (rc={result.returncode}):\n{stderr_tail}")

    logger.info("FFmpeg muvaffaqiyatli tugadi: %s", output_path)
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
