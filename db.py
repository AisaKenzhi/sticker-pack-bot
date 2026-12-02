"""SQLite storage: users, free-sticker balance, referrals."""
import sqlite3

DB_PATH = "data.db"
FREE_STICKERS = 5
BONUS_PER_INVITE = 10


def _conn(path=None):
    c = sqlite3.connect(path or DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init(path=None):
    with _conn(path) as c:
        c.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, used INTEGER NOT NULL DEFAULT 0, bonus INTEGER NOT NULL DEFAULT 0, nobg INTEGER NOT NULL DEFAULT 1)")
        c.execute("CREATE TABLE IF NOT EXISTS referrals (invited_id INTEGER PRIMARY KEY, inviter_id INTEGER NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS gifts (code TEXT PRIMARY KEY, pack TEXT NOT NULL)")


def ensure_user(user_id, path=None):
    with _conn(path) as c:
        c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))


def register_referral(invited_id, inviter_id, path=None):
    """Returns True if a new referral was recorded (once per invited user, no self-invites)."""
    if invited_id == inviter_id:
        return False
    ensure_user(invited_id, path)
    ensure_user(inviter_id, path)
    with _conn(path) as c:
        cur = c.execute("INSERT OR IGNORE INTO referrals (invited_id, inviter_id) VALUES (?, ?)", (invited_id, inviter_id))
        if cur.rowcount == 0:
            return False
        c.execute("UPDATE users SET bonus = bonus + ? WHERE user_id = ?", (BONUS_PER_INVITE, inviter_id))
        return True


def remaining(user_id, path=None):
    ensure_user(user_id, path)
    with _conn(path) as c:
        r = c.execute("SELECT used, bonus FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return FREE_STICKERS + r["bonus"] - r["used"]


def consume(user_id, path=None):
    """Spend one sticker. Returns False when the balance is empty."""
    if remaining(user_id, path) <= 0:
        return False
    with _conn(path) as c:
        c.execute("UPDATE users SET used = used + 1 WHERE user_id = ?", (user_id,))
    return True


def get_nobg(user_id, path=None):
    ensure_user(user_id, path)
    with _conn(path) as c:
        return bool(c.execute("SELECT nobg FROM users WHERE user_id = ?", (user_id,)).fetchone()["nobg"])


def set_nobg(user_id, value, path=None):
    ensure_user(user_id, path)
    with _conn(path) as c:
        c.execute("UPDATE users SET nobg = ? WHERE user_id = ?", (1 if value else 0, user_id))


def save_gift(code, pack, path=None):
    with _conn(path) as c:
        c.execute("INSERT OR REPLACE INTO gifts (code, pack) VALUES (?, ?)", (code, pack))


def get_gift(code, path=None):
    with _conn(path) as c:
        r = c.execute("SELECT pack FROM gifts WHERE code = ?", (code,)).fetchone()
    return r["pack"] if r else None
