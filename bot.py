"""
Telegram Video → Кружок bot.
Foydalanuvchi video yuborganda FFmpeg yordamida кружок (video_note) ga aylantiradi.
"""

import asyncio
import logging
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from token_manager import load_token
from video_processor import check_ffmpeg, process_video_for_circle

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Telegram Bot API faqat 20 MB gacha fayl yuklab olishga ruxsat beradi
MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MB

MIME_TO_EXT: dict[str, str] = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-msvideo": ".avi",
    "video/webm": ".webm",
    "video/3gpp": ".3gp",
    "video/x-matroska": ".mkv",
}


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Salom! Men videolarni Telegram кружок (doira) formatiga o'zgartiraman.\n\n"
        "Menga istalgan video yuboring — men uni кружок qilib qaytaraman.\n\n"
        "Cheklovlar:\n"
        "  • Maksimal davomiylik: 60 soniya\n"
        "  • Maksimal hajm: 20 MB\n"
        "  • Har qanday o'lcham qabul qilinadi (men kvadratga moslashtiraman)"
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Foydalanish tartibi:\n"
        "1. Menga video yuboring (fayl sifatida yoki oddiy video)\n"
        "2. Men uni кружок (doira video xabar) formatiga o'zgartiraman\n"
        "3. Tayyor кружок ni qaytaraman\n\n"
        "/start — Boshlang'ich xabar\n"
        "/help — Yordam"
    )


async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    video = message.video or message.document

    if not video:
        await message.reply_text("Iltimos, video yuboring.")
        return

    if video.file_size and video.file_size > MAX_FILE_BYTES:
        size_mb = video.file_size // (1024 * 1024)
        await message.reply_text(
            f"Fayl juda katta: {size_mb} MB.\n"
            f"Maksimal ruxsat etilgan: 20 MB."
        )
        return

    status_msg = await message.reply_text("Video qayta ishlanmoqda, iltimos kuting...")

    input_path: str | None = None
    output_path: str | None = None

    try:
        tg_file = await context.bot.get_file(video.file_id)

        mime = getattr(video, "mime_type", None) or ""
        suffix = MIME_TO_EXT.get(mime, ".mp4")

        fd, input_path = tempfile.mkstemp(suffix=suffix)
        os.close(fd)

        await tg_file.download_to_drive(input_path)
        logger.info("Video yuklandi: %s", input_path)

        output_path = process_video_for_circle(input_path)
        logger.info("Video qayta ishlandi: %s", output_path)

        with open(output_path, "rb") as video_file:
            await context.bot.send_video_note(
                chat_id=message.chat_id,
                video_note=video_file,
                reply_to_message_id=message.message_id,
            )

        await status_msg.delete()

    except RuntimeError as exc:
        msg = str(exc)
        if msg == "OOM_KILL":
            logger.error("Worker OOM kill")
            await status_msg.edit_text(
                "Server xotirasi yetmadi.\n"
                "Iltimos, qisqaroq yoki kichikroq video yuboring."
            )
        else:
            logger.error("FFmpeg xatosi: %s", exc)
            await status_msg.edit_text(
                "Video qayta ishlashda xato yuz berdi.\n"
                "Boshqa video yoki kichikroq fayl sinab ko'ring."
            )
    except TelegramError as exc:
        logger.error("Telegram API xatosi: %s", exc, exc_info=True)
        await status_msg.edit_text(
            "Telegram xatosi yuz berdi.\n"
            "Video 20 MB dan kichik bo'lishi kerak."
        )
    except Exception as exc:
        logger.error("Kutilmagan xato: %s", exc, exc_info=True)
        await status_msg.edit_text(
            "Xato yuz berdi. Keyinroq urinib ko'ring.\n"
            "Video 20 MB dan kichik va MP4/MOV formatida bo'lsin."
        )
    finally:
        for path in (input_path, output_path):
            if path and os.path.exists(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass


async def _self_ping_loop() -> None:
    """Render uxlamasligi uchun har 4 daqiqada o'ziga ping yuboradi."""
    url = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if not url:
        return
    import urllib.request
    while True:
        await asyncio.sleep(4 * 60)
        try:
            urllib.request.urlopen(url, timeout=10)
            logger.info("Self-ping OK")
        except Exception as exc:
            logger.warning("Self-ping xatosi: %s", exc)


def _start_health_server() -> None:
    """Render Web Service uchun health check HTTP server."""
    port = int(os.environ.get("PORT", 10000))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def log_message(self, *args):
            pass

    server = HTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logger.info("Health server port %d da ishlamoqda", port)


def main() -> None:
    if not check_ffmpeg():
        print(
            "XATO: FFmpeg topilmadi!\n"
            "O'rnatish: https://ffmpeg.org/download.html\n"
            "Windows uchun: https://www.gyan.dev/ffmpeg/builds/\n"
            "O'rnatgandan so'ng PATH ga qo'shishni unutmang."
        )
        return

    try:
        token = load_token()
    except ValueError as exc:
        print(f"XATO: {exc}")
        return

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(
        MessageHandler(
            filters.VIDEO | filters.Document.VIDEO,
            handle_video,
        )
    )

    _start_health_server()

    # Render uxlamasligi uchun self-ping
    async def post_init(app):
        asyncio.create_task(_self_ping_loop())

    app.post_init = post_init

    print("Bot muvaffaqiyatli ishga tushdi. To'xtatish uchun Ctrl+C bosing.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
