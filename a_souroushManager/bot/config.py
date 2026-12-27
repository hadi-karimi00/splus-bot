import os
import shutil
import configparser

SESSION_FILE = 'Bot.Arno'
CONFIG_FILE = 'config.ini'
MAX_DAYS = 3650


def load_config():
    if not os.path.exists(CONFIG_FILE):
        shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.example.ini'), CONFIG_FILE)
    config = configparser.ConfigParser(interpolation=None)
    config.read(CONFIG_FILE, encoding='utf-8-sig')
    return config


CONFIG = load_config()
MAX_GROUPS = CONFIG.getint('bot', 'max_groups', fallback=500)
BUY_TEXT = CONFIG.get('bot', 'buy_text', fallback='') or 'برای خرید اشتراک به ادمین ربات پیام دهید.'
CODER = CONFIG.getint('bot', 'developer_id', fallback=None) if CONFIG.get('bot', 'developer_id', fallback='') else None
