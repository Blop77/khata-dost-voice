"""The khata itself: customers and udhaar/jama entries in SQLite. Balances are always computed from entries."""
import difflib
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from app import clock

DB_PATH = Path(os.getenv("LEDGER_DB", Path(__file__).resolve().parent.parent / "data" / "khata.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  name_key TEXT NOT NULL,
  phone TEXT,
  language TEXT DEFAULT 'hi-IN',
  reminder_consent INTEGER DEFAULT 0,
  consent_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  type TEXT NOT NULL CHECK (type IN ('udhaar', 'jama')),
  amount INTEGER NOT NULL CHECK (amount > 0),
  items TEXT,
  due_date TEXT,
  heard TEXT,
  created_at TEXT NOT NULL,
  deleted_at TEXT
);
CREATE TABLE IF NOT EXISTS shares (
  customer_id INTEGER PRIMARY KEY REFERENCES customers(id),
  token TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
"""

# --- names across scripts ----------------------------------------------------------------

_CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ट": "t", "ठ": "th",
         "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n", "प": "p", "फ": "ph",
         "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v", "श": "sh", "ष": "sh",
         "स": "s", "ह": "h", "ड़": "r", "ढ़": "rh", "क़": "k", "ज़": "z", "फ़": "f"}
_VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri"}
_MATRA = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri",
          "ं": "n", "ँ": "n", "ः": "h"}
# Kannada, so that "ರಮೇಶ್" also matches "Ramesh"
_CONS.update({"ಕ": "k", "ಖ": "kh", "ಗ": "g", "ಘ": "gh", "ಙ": "n", "ಚ": "ch", "ಛ": "chh", "ಜ": "j", "ಝ": "jh", "ಞ": "n",
              "ಟ": "t", "ಠ": "th", "ಡ": "d", "ಢ": "dh", "ಣ": "n", "ತ": "t", "ಥ": "th", "ದ": "d", "ಧ": "dh", "ನ": "n",
              "ಪ": "p", "ಫ": "ph", "ಬ": "b", "ಭ": "bh", "ಮ": "m", "ಯ": "y", "ರ": "r", "ಱ": "r", "ಲ": "l", "ವ": "v",
              "ಶ": "sh", "ಷ": "sh", "ಸ": "s", "ಹ": "h", "ಳ": "l"})
_VOW.update({"ಅ": "a", "ಆ": "aa", "ಇ": "i", "ಈ": "ee", "ಉ": "u", "ಊ": "oo", "ಋ": "ri", "ಎ": "e", "ಏ": "e", "ಐ": "ai",
             "ಒ": "o", "ಓ": "o", "ಔ": "au"})
_MATRA.update({"ಾ": "aa", "ಿ": "i", "ೀ": "ee", "ು": "u", "ೂ": "oo", "ೃ": "ri", "ೆ": "e", "ೇ": "e", "ೈ": "ai",
               "ೊ": "o", "ೋ": "o", "ೌ": "au", "ಂ": "n", "ಃ": "h"})
_VIRAMA, _NUKTA = {"्", "್"}, {"़", "಼"}

# Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu and Malayalam follow the same layout as Devanagari
# (each sits in its own 128-character block), so a letter maps across by its offset: রমেশ / ரமேஷ் -> रमेश.
_INDIC_BLOCKS = (0x0980, 0x0A00, 0x0A80, 0x0B00, 0x0B80, 0x0C00, 0x0D00)


def _as_devanagari(text: str) -> str:
    out = []
    for ch in text:
        cp = ord(ch)
        block = cp & ~0x7F
        out.append(chr(cp - block + 0x0900) if block in _INDIC_BLOCKS else ch)
    return "".join(out)


def to_latin(text: str) -> str:
    """Rough Indian-script -> Latin so that "रमेश", "ರಮೇಶ್", "রমেশ", "ரமேஷ்" and "Ramesh" can be compared."""
    out, chars, i = [], list(_as_devanagari(text)), 0
    while i < len(chars):
        c = chars[i]
        if c in _CONS:
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            out.append(_CONS[c])
            if nxt in _VIRAMA:
                i += 1
            elif nxt not in _MATRA and nxt not in _NUKTA:
                out.append("a")
        elif c in _VOW:
            out.append(_VOW[c])
        elif c in _MATRA:
            out.append(_MATRA[c])
        elif c not in _VIRAMA and c not in _NUKTA and c not in "\u200c\u200d":
            out.append(c)
        i += 1
    word = "".join(out)
    return re.sub(r"a\b", "", word)  # schwa deletion at word end: "रमेश" -> "ramesh", not "ramesha"


def name_key(name: str) -> str:
    """Spelling-tolerant key: रमेश, Ramesh, Rmesh and Ramessh all map close together."""
    k = to_latin(name.strip().lower())
    for a, b in [("aa", "a"), ("ee", "i"), ("oo", "u"), ("sh", "s"), ("w", "v"), ("ph", "f"), ("z", "j"),
                 ("q", "k"), ("y", "i"), ("ck", "k")]:
        k = k.replace(a, b)
    k = re.sub(r"(.)\1+", r"\1", k)  # doubled letters
    k = re.sub(r"a\b", "", k)  # final "a" is silent or optional in both scripts: Sunita = सुनीता
    return re.sub(r"[^a-z ]", "", k).strip()


def _similar(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    # compare first names too, so "Ramesh" matches "Ramesh doodhwala"
    best = difflib.SequenceMatcher(None, a, b).ratio()
    for part in b.split():
        best = max(best, difflib.SequenceMatcher(None, a, part).ratio() - (0.05 if " " in b else 0))
    return best


# --- storage -----------------------------------------------------------------------------

@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now() -> str:
    return clock.now().isoformat(timespec="seconds")  # India time, with its +05:30 offset


def find_customers(name: str, threshold: float = 0.78) -> list[dict]:
    """Customers whose name sounds like `name`, best first."""
    key = name_key(name)
    with db() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM customers")]
    scored = sorted(((_similar(key, r["name_key"]), r) for r in rows), key=lambda x: -x[0])
    exact = [r for s, r in scored if r["name_key"] == key]
    if exact:
        # A bare first name is ambiguous when another customer shares it:
        # "Ramesh" could be "Ramesh" or "Ramesh doodhwala". Offer both, exact match first.
        if " " not in key:
            exact += [r for s, r in scored if r["name_key"] != key and r["name_key"].split(" ")[0] == key]
        return exact
    # Tamil/Telugu/Malayalam add a joining "u" before a case ending ("ரமேஷு-க்கு"): try the name without it
    if name.strip().endswith(("ு", "ు", "ു")):
        bare = name_key(name.strip()[:-1])
        exact = [r for s, r in scored if r["name_key"] == bare]
        if exact:
            return exact
    return [r for s, r in scored if s >= threshold]


def add_customer(name: str, language: str = "hi-IN", phone: str | None = None) -> dict:
    with db() as conn:
        cur = conn.execute("INSERT INTO customers (name, name_key, phone, language, created_at) VALUES (?,?,?,?,?)",
                           (name.strip(), name_key(name), phone, language, _now()))
        return dict(conn.execute("SELECT * FROM customers WHERE id=?", (cur.lastrowid,)).fetchone())


def update_customer(customer_id: int, **fields) -> dict | None:
    allowed = {k: v for k, v in fields.items() if k in {"phone", "language", "reminder_consent", "name"}}
    if "name" in allowed:
        allowed["name_key"] = name_key(allowed["name"])
    if "reminder_consent" in allowed:  # DPDP: keep when the customer said yes (or withdrew)
        allowed["reminder_consent"] = 1 if allowed["reminder_consent"] else 0
        allowed["consent_at"] = _now() if allowed["reminder_consent"] else None
    if "phone" in allowed and allowed["phone"]:
        digits = re.sub(r"\D", "", str(allowed["phone"]))
        allowed["phone"] = ("91" + digits) if len(digits) == 10 else digits
    with db() as conn:
        if allowed:
            sets = ", ".join(f"{k}=?" for k in allowed)
            conn.execute(f"UPDATE customers SET {sets} WHERE id=?", (*allowed.values(), customer_id))
        row = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        return dict(row) if row else None


def add_entry(customer_id: int, type_: str, amount: int, items: str | None = None,
              due_date: str | None = None, heard: str | None = None) -> dict:
    if type_ not in ("udhaar", "jama") or int(amount) <= 0:
        raise ValueError("entry needs a type (udhaar/jama) and a positive amount")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO entries (customer_id, type, amount, items, due_date, heard, created_at) VALUES (?,?,?,?,?,?,?)",
            (customer_id, type_, int(amount), items, due_date, heard, _now()))
        return dict(conn.execute("SELECT * FROM entries WHERE id=?", (cur.lastrowid,)).fetchone())


def undo_last() -> dict | None:
    """Soft-deletes the most recent entry (kept for audit) and returns it."""
    with db() as conn:
        row = conn.execute("SELECT e.*, c.name FROM entries e JOIN customers c ON c.id=e.customer_id "
                           "WHERE deleted_at IS NULL ORDER BY e.id DESC LIMIT 1").fetchone()
        if not row:
            return None
        conn.execute("UPDATE entries SET deleted_at=? WHERE id=?", (_now(), row["id"]))
        return dict(row)


def delete_entry(entry_id: int) -> dict | None:
    """Soft-deletes one entry (kept for audit), e.g. a quick save the owner called wrong."""
    with db() as conn:
        row = conn.execute("SELECT e.*, c.name FROM entries e JOIN customers c ON c.id=e.customer_id "
                           "WHERE e.id=? AND deleted_at IS NULL", (entry_id,)).fetchone()
        if not row:
            return None
        conn.execute("UPDATE entries SET deleted_at=? WHERE id=?", (_now(), entry_id))
        return dict(row)


def delete_customer_if_empty(customer_id: int) -> bool:
    """Removes a customer with no live entries, e.g. one just created from a quick save the owner called wrong."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM entries WHERE customer_id=? AND deleted_at IS NULL", (customer_id,)).fetchone():
            return False
        conn.execute("DELETE FROM shares WHERE customer_id=?", (customer_id,))
        conn.execute("DELETE FROM entries WHERE customer_id=?", (customer_id,))
        conn.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        return True


def balance(customer_id: int) -> int:
    with db() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(CASE type WHEN 'udhaar' THEN amount ELSE -amount END), 0) AS bal "
            "FROM entries WHERE customer_id=? AND deleted_at IS NULL", (customer_id,)).fetchone()
        return int(row["bal"])


def customers_with_balance() -> list[dict]:
    """Every customer with their balance and the earliest open due date, most owed first."""
    with db() as conn:
        rows = conn.execute("""
            SELECT c.*,
              COALESCE(SUM(CASE e.type WHEN 'udhaar' THEN e.amount ELSE -e.amount END), 0) AS balance,
              MIN(CASE WHEN e.type='udhaar' THEN e.due_date END) AS due_date,
              MAX(e.created_at) AS last_activity
            FROM customers c LEFT JOIN entries e ON e.customer_id=c.id AND e.deleted_at IS NULL
            GROUP BY c.id ORDER BY balance DESC, c.name""").fetchall()
        return [dict(r) for r in rows]


def customer_detail(customer_id: int) -> dict | None:
    with db() as conn:
        c = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if not c:
            return None
        entries = [dict(r) for r in conn.execute(
            "SELECT * FROM entries WHERE customer_id=? AND deleted_at IS NULL ORDER BY id DESC", (customer_id,))]
    return {**dict(c), "balance": balance(customer_id), "entries": entries}


def minutes_since_same_entry(customer_id: int, type_: str, amount: int, within: int = 10) -> int | None:
    """Minutes since this exact entry (same customer, type and amount) was last saved, if within `within` minutes."""
    with db() as conn:
        row = conn.execute("SELECT created_at FROM entries WHERE customer_id=? AND type=? AND amount=? AND deleted_at IS NULL "
                           "ORDER BY id DESC LIMIT 1", (customer_id, type_, int(amount))).fetchone()
    if not row:
        return None
    saved = datetime.fromisoformat(row["created_at"])
    if saved.tzinfo is None:  # rows saved before times carried their offset
        saved = saved.replace(tzinfo=clock.SHOP_TZ)
    mins = (clock.now() - saved).total_seconds() / 60
    return max(1, round(mins)) if 0 <= mins <= within else None


def largest_credit(customer_id: int) -> int | None:
    """The biggest udhaar this customer has taken so far (None if they never have)."""
    with db() as conn:
        row = conn.execute("SELECT MAX(amount) AS m FROM entries WHERE customer_id=? AND type='udhaar' AND deleted_at IS NULL",
                           (customer_id,)).fetchone()
    return row["m"]


def share_token(customer_id: int) -> str | None:
    """The customer's private link token (made on first use). Unguessable, so customers can't see each other."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,)).fetchone():
            return None
        row = conn.execute("SELECT token FROM shares WHERE customer_id=?", (customer_id,)).fetchone()
        if row:
            return row["token"]
        token = secrets.token_urlsafe(12)
        conn.execute("INSERT INTO shares (customer_id, token, created_at) VALUES (?,?,?)", (customer_id, token, _now()))
        return token


def customer_view(token: str) -> dict | None:
    """What a customer sees on their own page: their name, balance and entries. Never phone, consent or what was heard."""
    with db() as conn:
        row = conn.execute("SELECT customer_id FROM shares WHERE token=?", (token,)).fetchone()
    if not row:
        return None
    c = customer_detail(row["customer_id"])
    if not c:
        return None
    entries = [{k: e[k] for k in ("type", "amount", "items", "due_date", "created_at")} for e in c["entries"][:30]]
    due = min((e["due_date"] for e in c["entries"] if e["type"] == "udhaar" and e["due_date"]), default=None)
    return {"name": c["name"], "language": c["language"], "balance": c["balance"], "due_date": due if c["balance"] > 0 else None,
            "entries": entries}


def recent_entries(limit: int = 20) -> list[dict]:
    with db() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT e.*, c.name FROM entries e JOIN customers c ON c.id=e.customer_id "
            "WHERE e.deleted_at IS NULL ORDER BY e.id DESC LIMIT ?", (limit,))]


def period_start(period: str, today: date | None = None) -> date | None:
    """today | week (since Monday) | month (since the 1st) | all (None)."""
    today = today or clock.today()
    if period == "today":
        return today
    if period == "week":
        return today - timedelta(days=today.weekday())
    if period == "month":
        return today.replace(day=1)
    return None


def totals(period: str = "month", today: date | None = None) -> dict:
    """Money received (jama) and credit given (udhaar) since the start of the period, from saved entries only."""
    start = period_start(period, today)
    where, args = "deleted_at IS NULL", []
    if start:
        where += " AND created_at >= ?"
        args.append(start.isoformat())
    with db() as conn:
        rows = conn.execute(f"SELECT type, COUNT(*) AS n, COALESCE(SUM(amount), 0) AS total FROM entries "
                            f"WHERE {where} GROUP BY type", args).fetchall()
    out = {"period": period, "since": start.isoformat() if start else None,
           "jama": 0, "jama_count": 0, "udhaar": 0, "udhaar_count": 0}
    for r in rows:
        out[r["type"]], out[f"{r['type']}_count"] = int(r["total"]), int(r["n"])
    return out


def payments(period: str = "all", today: date | None = None) -> dict:
    """Who paid (jama) since the start of the period, most paid first, and who has now cleared their khata."""
    start = period_start(period, today)
    where, args = "e.deleted_at IS NULL AND e.type='jama'", []
    if start:
        where += " AND e.created_at >= ?"
        args.append(start.isoformat())
    with db() as conn:
        rows = conn.execute(f"SELECT c.id, c.name, SUM(e.amount) AS paid, MAX(e.created_at) AS last FROM entries e "
                            f"JOIN customers c ON c.id=e.customer_id WHERE {where} GROUP BY c.id "
                            f"ORDER BY last DESC", args).fetchall()
    bal = {c["id"]: c["balance"] for c in customers_with_balance()}
    payers = [{"id": r["id"], "name": r["name"], "paid": int(r["paid"]), "balance": bal.get(r["id"], 0)} for r in rows]
    return {"period": period, "payers": payers, "cleared": [p for p in payers if p["balance"] <= 0]}


def due_customers(on: date | None = None) -> list[dict]:
    """Customers who still owe money and whose promised date is today or past."""
    day = (on or clock.today()).isoformat()
    return [c for c in customers_with_balance() if c["balance"] > 0 and c["due_date"] and c["due_date"] <= day]


def reset_demo() -> None:
    """Wipes the ledger and loads a few realistic customers so a demo starts from a known state."""
    with db() as conn:
        conn.executescript("DELETE FROM shares; DELETE FROM entries; DELETE FROM customers;")
    today = clock.today()
    # (type, amount, items, due date, written how many days ago): a believable past week, every due date after its entry.
    seed = [
        ("Ramesh", "hi-IN", "919800000001", [("udhaar", 500, "chawal 5 kilo", today - timedelta(days=1), 6)]),
        ("Sunita", "hi-IN", "919800000002", [("udhaar", 1200, "masala, tel", today, 5),
                                             ("jama", 400, None, None, 2)]),
        ("Ramesh doodhwala", "hi-IN", None, [("udhaar", 80, "biscuit", None, 3)]),
        ("Ganesh", "mr-IN", "919800000003", [("udhaar", 300, "poha, cheeni", today + timedelta(days=3), 1)]),
    ]
    now = clock.now()
    written = []
    for name, lang, phone, entries in seed:
        c = add_customer(name, lang, phone)
        update_customer(c["id"], reminder_consent=1 if phone else 0)
        written += [(c["id"], *entry) for entry in entries]
    # Oldest first, so the newest entry also has the highest id (lists and "undo" go by id).
    for cid, t, amt, items, due, days_ago in sorted(written, key=lambda w: -w[-1]):
        e = add_entry(cid, t, amt, items, due.isoformat() if due else None, heard="(demo data)")
        when = (now - timedelta(days=days_ago, hours=1)).isoformat(timespec="seconds")
        with db() as conn:
            conn.execute("UPDATE entries SET created_at=? WHERE id=?", (when, e["id"]))
    # Customers "joined" a little before their first entry.
    with db() as conn:
        conn.execute("UPDATE customers SET created_at=?", ((now - timedelta(days=8)).isoformat(timespec="seconds"),))
