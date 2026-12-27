"""ورودی اجرای ربات: python main.py (از داخل همین پوشه)"""
import logging
import signal
import sys

from bot.app import main

if __name__ == '__main__':
    logging.basicConfig(level=logging.WARNING)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if main(login_only="--login-only" in sys.argv) == -1:sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(0)
