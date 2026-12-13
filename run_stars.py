"""Запуск магазина: python run_stars.py"""
import sys
from pathlib import Path

try:
    import aiogram, aiosqlite, dotenv  # noqa: F401
except ImportError:
    raise SystemExit("Сначала один раз выполните в этой папке команду: pip install -r requirements.txt")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_core"))
sys.path.insert(0, str(HERE))
import runner  # noqa: E402
import bot  # noqa: E402

runner.start("stars", "STARS_TOKEN", lambda: bot.build("stars"))
