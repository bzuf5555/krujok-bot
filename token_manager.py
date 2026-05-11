"""
Token saqlash agenti.
Telegram bot tokenini .env faylda xavfsiz saqlaydi va o'qiydi.

Ishlatish:
  Token saqlash:  python token_manager.py 123456789:ABCdef...
  Token tekshirish: python token_manager.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(__file__).parent / ".env"


def load_token() -> str:
    load_dotenv(ENV_FILE, override=True)
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "your_bot_token_here":
        raise ValueError(
            "BOT_TOKEN topilmadi.\n"
            "Token saqlash uchun:\n"
            "  python token_manager.py YOUR_TOKEN_HERE"
        )
    if not _is_valid_format(token):
        raise ValueError(
            "BOT_TOKEN formati noto'g'ri.\n"
            "To'g'ri format: 123456789:ABCdefGHIjklMNOpqrSTUvwxYZ"
        )
    return token


def save_token(token: str) -> None:
    token = token.strip()
    if not _is_valid_format(token):
        raise ValueError(
            "Token formati noto'g'ri.\n"
            "To'g'ri format: 123456789:ABCdefGHIjklMNOpqrSTUvwxYZ"
        )
    existing_lines: list[str] = []
    if ENV_FILE.exists():
        existing_lines = ENV_FILE.read_text(encoding="utf-8").splitlines()

    new_lines = [line for line in existing_lines if not line.startswith("BOT_TOKEN=")]
    new_lines.append(f"BOT_TOKEN={token}")

    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    masked = f"{token[:10]}...{token[-4:]}"
    print(f"Token muvaffaqiyatli saqlandi: {masked}")


def _is_valid_format(token: str) -> bool:
    parts = token.split(":")
    if len(parts) != 2:
        return False
    bot_id, secret = parts
    return bot_id.isdigit() and len(secret) >= 30


if __name__ == "__main__":
    if len(sys.argv) == 2:
        try:
            save_token(sys.argv[1])
        except ValueError as e:
            print(f"Xato: {e}")
            sys.exit(1)
    else:
        try:
            tok = load_token()
            masked = f"{tok[:10]}...{tok[-4:]}"
            print(f"Token yuklandi: {masked}")
        except ValueError as e:
            print(f"Xato: {e}")
            sys.exit(1)
