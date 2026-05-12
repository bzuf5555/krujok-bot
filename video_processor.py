"""
FFmpeg yordamida videoni Telegram кружок (video_note) formatiga o'zgartiradi.
Videoni markazdan kvadrat (1:1) shaklga kesib, 512x512 ga kichraytiradi.
"""

import ctypes
import gc
import logging
import os
import shutil
import subprocess
import tempfile

logger = logging.getLogger(__name__)

MAX_DURATION_SEC = 60
TARGET_SIZE_PX = 512


def _free_memory() -> None:
    """Python heap ni tozalab, bo'sh xotirani OS ga qaytaradi."""
    gc.collect()
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


def _probe(input_path: str) -> dict:
    """Video va audio ma'lumotlarini qaytaradi."""
    r = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "default=noprint_wrappers=1",
            input_path,
        ],
        capture_output=True, text=True, timeout=30,
    )
    info = {"width": 0, "height": 0, "fps": "30", "has_audio": False}
    for line in r.stdout.splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k == "width":
            info["width"] = int(v)
        elif k == "height":
            info["height"] = int(v)
        elif k == "r_frame_rate" and "/" in v:
            try:
                n, d = v.split("/")
                info["fps"] = str(round(int(n) / int(d), 3))
            except Exception:
                pass
        elif k == "codec_type" and v.strip() == "audio":
            info["has_audio"] = True
    logger.info("ffprobe: %dx%d fps=%s audio=%s",
                info["width"], info["height"], info["fps"], info["has_audio"])
    return info


def process_video_for_circle(input_path: str) -> str:
    """
    Berilgan video faylni кружок formatiga o'zgartiradi.
    Ikki alohida FFmpeg jarayoni (pipe) orqali RAM sarfini kamaytiradi.

    Returns: qayta ishlangan fayl yo'li (caller o'chirishi shart)
    Raises: RuntimeError — qayta ishlash muvaffaqiyatsiz bo'lsa
    """
    info = _probe(input_path)

    fd_out, output_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd_out)

    fd_vid, video_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd_vid)

    audio_path: str | None = None
    if info["has_audio"]:
        fd_aud, audio_path = tempfile.mkstemp(suffix=".m4a")
        os.close(fd_aud)

    try:
        # 1-qadam: faqat audioni ajratib olish (video decode bo'lmaydi → RAM oz)
        if audio_path:
            _free_memory()
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "warning",
                    "-i", input_path,
                    "-vn", "-c:a", "copy",
                    "-t", str(MAX_DURATION_SEC),
                    audio_path,
                ],
                capture_output=True, timeout=60,
            )
            if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
                audio_path = None

        # 2-qadam: video ikki jarayon orqali (pipe) — peak RAM kamaytiradi
        # proc1: dekod + scale → rawvideo pipe
        # proc2: rawvideo pipe → H.264 encode
        vf = (
            f"scale={TARGET_SIZE_PX}:{TARGET_SIZE_PX}"
            f":force_original_aspect_ratio=increase:flags=fast_bilinear,"
            f"crop={TARGET_SIZE_PX}:{TARGET_SIZE_PX}"
        )

        _free_memory()

        proc1 = subprocess.Popen(
            [
                "ffmpeg", "-loglevel", "warning",
                "-i", input_path,
                "-t", str(MAX_DURATION_SEC),
                "-an",
                "-vf", vf,
                "-f", "rawvideo", "-pix_fmt", "yuv420p",
                "pipe:1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

        proc2 = subprocess.Popen(
            [
                "ffmpeg", "-y", "-loglevel", "warning",
                "-f", "rawvideo", "-pix_fmt", "yuv420p",
                "-s", f"{TARGET_SIZE_PX}x{TARGET_SIZE_PX}",
                "-r", info["fps"],
                "-i", "pipe:0",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "28",
                "-threads", "1",
                "-movflags", "+faststart",
                video_path,
            ],
            stdin=proc1.stdout,
            stderr=subprocess.DEVNULL,
        )

        proc1.stdout.close()

        try:
            proc2.wait(timeout=290)
        except subprocess.TimeoutExpired:
            proc2.kill()
            proc1.kill()
            raise RuntimeError("Vaqt tugadi (300s)")

        try:
            proc1.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc1.kill()
            proc1.wait()

        rc1, rc2 = proc1.returncode, proc2.returncode
        logger.info("pipe jarayonlar: proc1=%s proc2=%s", rc1, rc2)

        if rc1 == -9 or rc2 == -9:
            w, h = info["width"], info["height"]
            raise RuntimeError(f"OOM:{w}:{h}")

        if rc2 != 0:
            raise RuntimeError(f"Video encode xatosi (rc={rc2})")

        # 3-qadam: audio va videoni birlashtirish (kam RAM)
        if audio_path:
            _free_memory()
            merge = subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "warning",
                    "-i", video_path,
                    "-i", audio_path,
                    "-c", "copy",
                    output_path,
                ],
                capture_output=True, timeout=60,
            )
            if merge.returncode != 0:
                logger.warning("Audio birlashtirish xatosi, video bilan davom etilmoqda")
                shutil.move(video_path, output_path)
                video_path = None
        else:
            shutil.move(video_path, output_path)
            video_path = None

        logger.info("Tayyor: %s", output_path)
        return output_path

    finally:
        for p in [audio_path, video_path]:
            if p and os.path.exists(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass


def check_ffmpeg() -> bool:
    """FFmpeg o'rnatilganligini tekshiradi."""
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=10)
        return r.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
