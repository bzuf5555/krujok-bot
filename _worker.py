"""
Minimal video processor. Asosiy botdan alohida jarayon sifatida ishga tushadi
shunda telegram kutubxonalari yuklmaydi va RAM tejaladi.

Ishlatish: python3 _worker.py <input_path> <output_path>
"""
import subprocess
import sys


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: _worker.py <input> <output>", file=sys.stderr)
        sys.exit(2)

    input_path, output_path = sys.argv[1], sys.argv[2]

    vf = (
        "scale=512:512"
        ":force_original_aspect_ratio=increase"
        ":flags=fast_bilinear,"
        "crop=512:512"
    )

    result = subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-i", input_path,
            "-t", "60",
            "-filter_threads", "0",      # filter: barcha yadrolar
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "28",
            "-c:a", "copy",              # audio qayta kodlanmaydi — tez
            "-movflags", "+faststart",
            "-pix_fmt", "yuv420p",
            output_path,
        ],
        capture_output=True,
        text=True,
        timeout=290,
    )

    # Audio copy ishlamasa (mos format bo'lmasa), AAC ga o'giramiz
    if result.returncode != 0 and "audio" in (result.stderr or "").lower():
        result = subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "warning",
                "-i", input_path,
                "-t", "60",
                "-filter_threads", "0",
                "-vf", vf,
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "28",
                "-c:a", "aac", "-b:a", "64k",
                "-movflags", "+faststart",
                "-pix_fmt", "yuv420p",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=290,
        )

    if result.returncode != 0:
        tail = result.stderr[-600:] if result.stderr else "noma'lum xato"
        print(tail, file=sys.stderr)
        sys.exit(result.returncode if result.returncode > 0 else 1)

    sys.exit(0)


if __name__ == "__main__":
    main()
