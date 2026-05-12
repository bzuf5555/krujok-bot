"""
FFmpeg yordamida videoni Telegram кружок (video_note) formatiga o'zgartiradi.
RAM tejash uchun alohida minimal worker subprocess ishga tushiriladi.
"""

import ctypes
import gc
import logging
import os
import subprocess
import sys
import tempfile

logger = logging.getLogger(__name__)

# Worker skript shu fayl bilan bir papkada
_WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_worker.py")


def _free_memory() -> None:
    """Python heap ni tozalab, bo'sh xotirani OS ga qaytaradi."""
    gc.collect()
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


def process_video_for_circle(input_path: str) -> str:
    """
    Berilgan video faylni кружок formatiga o'zgartiradi.

    Alohida minimal Python worker subprocess ishlatadi:
      - asosiy bot (~75MB) + worker (~70MB) = ~145MB → 150MB ga sig'adi

    Returns: qayta ishlangan fayl yo'li (caller o'chirishi shart)
    Raises: RuntimeError — qayta ishlash muvaffaqiyatsiz bo'lsa
    """
    fd, output_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)

    # Worker ishga tushishidan oldin bot xotirasini tozalaymiz
    _free_memory()

    try:
        result = subprocess.run(
            [sys.executable, _WORKER, input_path, output_path],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        try:
            os.unlink(output_path)
        except OSError:
            pass
        raise RuntimeError("Vaqt tugadi (300 soniya)")

    if result.returncode == 0:
        logger.info("Worker muvaffaqiyatli: %s", output_path)
        return output_path

    try:
        os.unlink(output_path)
    except OSError:
        pass

    if result.returncode == -9:
        logger.error("Worker OOM kill bo'ldi")
        raise RuntimeError("OOM_KILL")

    stderr = result.stderr[-600:] if result.stderr else "noma'lum xato"
    logger.error("Worker xatosi (rc=%d): %s", result.returncode, stderr)
    raise RuntimeError(f"FFmpeg xatosi (rc={result.returncode}):\n{stderr}")


def check_ffmpeg() -> bool:
    """FFmpeg o'rnatilganligini tekshiradi."""
    try:
        r = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            timeout=10,
        )
        return r.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
