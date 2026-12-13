"""Rule-based understanding of kirana ledger speech (Hindi, Hinglish, a little Marathi, Kannada and English).

Runs with no API key. It is also a second opinion on the LLM: if the two disagree on an
amount, the app asks the owner instead of guessing.
"""
import difflib
import re
from datetime import date, timedelta

from app import clock

# --- numbers -----------------------------------------------------------------------------

UNITS = {
    "ek": 1, "एक": 1, "do": 2, "दो": 2, "teen": 3, "tin": 3, "तीन": 3, "char": 4, "chaar": 4, "चार": 4,
    "paanch": 5, "panch": 5, "pach": 5, "पांच": 5, "पाँच": 5, "chhe": 6, "chhah": 6, "che": 6, "छह": 6, "छः": 6,
    "saat": 7, "सात": 7, "aath": 8, "आठ": 8, "nau": 9, "नौ": 9, "das": 10, "दस": 10,
    "gyarah": 11, "ग्यारह": 11, "barah": 12, "baarah": 12, "बारह": 12, "pandrah": 15, "पंद्रह": 15,
    "bees": 20, "बीस": 20, "pachchis": 25, "pachees": 25, "पच्चीस": 25, "tees": 30, "तीस": 30,
    "chalis": 40, "chaalis": 40, "चालीस": 40, "pachas": 50, "pachaas": 50, "पचास": 50,
    "saath": 60, "साठ": 60, "sattar": 70, "सत्तर": 70, "assi": 80, "अस्सी": 80, "nabbe": 90, "नब्बे": 90,
}
# Hindi 11-99 are irregular words, so list them all (common Roman spellings + Devanagari).
_HINDI_11_99 = """gyarah ग्यारह 11|barah बारह 12|terah तेरह 13|chaudah चौदह 14|pandrah पंद्रह 15|solah सोलह 16|satrah सत्रह 17|
atharah अठारह 18|unnis उन्नीस 19|ikkis इक्कीस 21|bais बाईस 22|teis तेईस 23|chaubis चौबीस 24|pachis पच्चीस 25|chhabbis छब्बीस 26|
sattais सत्ताईस 27|atthais अट्ठाईस 28|untis उनतीस 29|iktis इकतीस 31|battis बत्तीस 32|taintis तैंतीस 33|chautis चौंतीस 34|
paintis पैंतीस 35|chhattis छत्तीस 36|saintis सैंतीस 37|adtis अड़तीस 38|untalis उनतालीस 39|iktalis इकतालीस 41|bayalis बयालीस 42|
taintalis तैंतालीस 43|chavalis चवालीस 44|paintalis पैंतालीस 45|chhiyalis छियालीस 46|saintalis सैंतालीस 47|adtalis अड़तालीस 48|
unchas उनचास 49|ikyavan इक्यावन 51|bavan बावन 52|tirpan तिरपन 53|chauvan चौवन 54|pachpan पचपन 55|chhappan छप्पन 56|
sattavan सत्तावन 57|atthavan अट्ठावन 58|unsath उनसठ 59|iksath इकसठ 61|basath बासठ 62|tirsath तिरसठ 63|chausath चौंसठ 64|
painsath पैंसठ 65|chhiyasath छियासठ 66|sadsath सड़सठ 67|adsath अड़सठ 68|unhattar उनहत्तर 69|ikhattar इकहत्तर 71|bahattar बहत्तर 72|
tihattar तिहत्तर 73|chauhattar चौहत्तर 74|pachhattar पचहत्तर 75|chhihattar छिहत्तर 76|sathattar सतहत्तर 77|athhattar अठहत्तर 78|
unasi उन्यासी 79|ikyasi इक्यासी 81|bayasi बयासी 82|tirasi तिरासी 83|chaurasi चौरासी 84|pachasi पचासी 85|chhiyasi छियासी 86|
sattasi सत्तासी 87|atthasi अट्ठासी 88|navasi नवासी 89|ikyanve इक्यानवे 91|banve बानवे 92|tiranve तिरानवे 93|chauranve चौरानवे 94|
pachanve पचानवे 95|chhiyanve छियानवे 96|sattanve सत्तानवे 97|atthanve अट्ठानवे 98|ninyanve निन्यानवे 99"""
for _row in _HINDI_11_99.replace("\n", "").split("|"):
    _roman, _deva, _n = _row.split()
    UNITS.setdefault(_roman, int(_n))
    UNITS.setdefault(_deva, int(_n))
UNITS.update({"baarah": 12, "bara": 12, "pandra": 15, "pacchis": 25, "pachees": 25, "pachchees": 25, "pachpan": 55,
              "sattar": 70, "nabbe": 90, "pachattar": 75, "pachahattar": 75, "aadha": 0.5, "आधा": 0.5})
# Kannada: 1-10, tens, and the hundreds, which are single words (ಇನ್ನೂರು = 200, ಮುನ್ನೂರು = 300 ...).
# "ಇನ್ನೂರ ಐವತ್ತು" (200 + 50) uses the short form ending in -ರ, so list both.
_KANNADA = """ಒಂದು ondu 1|ಎರಡು eradu 2|ಮೂರು mooru 3|ನಾಲ್ಕು naalku 4|ಐದು aidu 5|ಆರು aaru 6|ಏಳು elu 7|ಎಂಟು entu 8|
ಒಂಬತ್ತು ombattu 9|ಹತ್ತು hattu 10|ಹನ್ನೊಂದು hannondu 11|ಹನ್ನೆರಡು hanneradu 12|ಹದಿನೈದು hadinaidu 15|ಇಪ್ಪತ್ತು ippattu 20|
ಇಪ್ಪತ್ತೈದು ippattaidu 25|ಮೂವತ್ತು moovattu 30|ನಲವತ್ತು nalavattu 40|ಐವತ್ತು aivattu 50|ಅರವತ್ತು aravattu 60|
ಎಪ್ಪತ್ತು eppattu 70|ಎಪ್ಪತ್ತೈದು eppattaidu 75|ಎಂಬತ್ತು embattu 80|ತೊಂಬತ್ತು tombattu 90|ನೂರ noora 100|
ಇನ್ನೂರು innooru 200|ಇನ್ನೂರ innoora 200|ಮುನ್ನೂರು munnooru 300|ಮುನ್ನೂರ munnoora 300|ನಾನೂರು naanooru 400|
ನಾನೂರ naanoora 400|ನಾಲ್ಕುನೂರು naalkunooru 400|ಐನೂರು ainooru 500|ಐನೂರ ainoora 500|ಆರುನೂರು aarunooru 600|
ಏಳುನೂರು elunooru 700|ಎಂಟುನೂರು entunooru 800|ಒಂಬೈನೂರು ombainooru 900"""
for _row in _KANNADA.replace("\n", "").split("|"):
    _kn, _roman, _n = _row.split()
    UNITS.setdefault(_kn, int(_n))
    UNITS.setdefault(_roman, int(_n))
UNITS.update({"innuru": 200, "munnuru": 300, "nanuru": 400, "ainuru": 500})

SCALES = {"sau": 100, "सौ": 100, "hazaar": 1000, "hazar": 1000, "hajar": 1000, "हज़ार": 1000, "हजार": 1000,
          "lakh": 100000, "लाख": 100000, "hundred": 100, "thousand": 1000,
          "ನೂರು": 100, "nooru": 100, "nuru": 100, "ಸಾವಿರ": 1000, "ಸಾವಿರದ": 1000, "saavira": 1000, "savira": 1000,
          "ಲಕ್ಷ": 100000, "laksha": 100000}
# "dhai sau" = 250, "dedh hazaar" = 1500, "sawa sau" = 125, "paune do sau" = 175, "saadhe teen sau" = 350
FRACTIONS = {"dhai": 2.5, "dhaai": 2.5, "ढाई": 2.5, "dedh": 1.5, "derh": 1.5, "डेढ़": 1.5, "डेढ": 1.5,
             "sawa": 1.25, "sava": 1.25, "सवा": 1.25, "adeech": 2.5, "अडीच": 2.5,
             "deed": 1.5, "did": 1.5, "दीड": 1.5,
             # Kannada "-ವರೆ" = and a half: ಎರಡೂವರೆ ನೂರು = 250
             "ಒಂದೂವರೆ": 1.5, "onduvare": 1.5, "ondoovare": 1.5, "ಎರಡೂವರೆ": 2.5, "eraduvare": 2.5, "eradoovare": 2.5,
             "ಮೂರೂವರೆ": 3.5, "mooruvare": 3.5}
MODIFIERS = {"saadhe": 0.5, "sadhe": 0.5, "साढ़े": 0.5, "साढे": 0.5, "साडे": 0.5, "paune": -0.25, "पौने": -0.25}
NOT_MONEY_AFTER = {"tarikh", "tareekh", "तारीख", "तारीख़", "din", "दिन", "mahine", "महीने", "hafte", "हफ्ते", "baje", "बजे",
                   "saal", "साल", "minute", "मिनट", "ghante", "घंटे", "ತಾರೀಖು", "ದಿನ", "ತಿಂಗಳು", "ಗಂಟೆ"}
# Marathi compounds such as "अडीचशे" (2.5 x 100) or "पाचशे" (5 x 100)
MARATHI_SHE = re.compile(r"^(.+?)(?:शे|she)$")

# Quantities of goods, not money: "aata 5 kilo", "2 packet chips"
QTY_UNITS = {"kg", "kilo", "kilos", "किलो", "g", "gm", "gram", "ग्राम", "litre", "liter", "ltr", "l", "लीटर",
             "packet", "packets", "pkt", "पैकेट", "dozen", "darjan", "दर्जन", "piece", "pcs", "पीस", "bori", "बोरी",
             "ml", "box", "dabba", "डिब्बा", "bottle", "botal", "बोतल", "ಕೆಜಿ", "ಕಿಲೋ", "ಪ್ಯಾಕೆಟ್", "ಲೀಟರ್"}
MONEY_MARKERS = {"rupaye", "rupees", "rupee", "rupay", "rs", "रुपये", "रुपए", "रूपये", "ka", "ki", "ke", "का", "की",
                 "के", "udhaar", "udhar", "उधार", "jama", "जमा", "रुपयांचे", "रुपये", "चे", "ರೂಪಾಯಿ", "ರೂ", "rupayi",
                 "ಸಾಲ", "saala", "ಜಮಾ"}

TOKEN = re.compile(r"₹?\s?\d[\d,]*(?:\.\d+)?|(?:(?![।॥])[\w\u0900-\u0DFF\u200c\u200d])+", re.UNICODE)  # "हाँ।" -> "हाँ"
ZW = re.compile("[\u200c\u200d]")  # Kannada often writes "ರಮೇಶ್‌ಗೆ" with a zero-width joiner


def raw_tokens(text: str) -> list[str]:
    return [ZW.sub("", t) for t in TOKEN.findall(text)]


def tokens(text: str) -> list[str]:
    return [t.replace("₹", "").replace(",", "").strip().lower() for t in raw_tokens(text)]


def _word_value(tok: str) -> float | None:
    if re.fullmatch(r"\d+(?:\.\d+)?", tok):
        return float(tok)
    return UNITS.get(tok)


def find_amounts(text: str) -> list[dict]:
    """All money-like numbers in order: [{"value": int, "start": token index, "money": bool}]."""
    toks = tokens(text)
    found, i = [], 0
    while i < len(toks):
        start, total, current, frac, mod, used = i, 0.0, 0.0, None, 0.0, False
        while i < len(toks):
            tok = toks[i]
            she = MARATHI_SHE.match(tok)
            nxt_tok = toks[i + 1] if i + 1 < len(toks) else ""
            if tok in ("sawa", "sava", "सवा") and _word_value(nxt_tok) is not None:
                mod = 0.25  # "sawa do sau" = 225, but "sawa sau" = 125
            elif tok in FRACTIONS:
                frac = FRACTIONS[tok]
            elif tok in MODIFIERS:
                mod = MODIFIERS[tok]
            elif _word_value(tok) is not None:
                if current and (re.fullmatch(r"[\d.]+", tok) or re.fullmatch(r"[\d.]+", toks[i - 1])):
                    break  # two separate numbers: "250 5", or "100, das din" (a numeral is complete on its own)
                current += _word_value(tok)
            elif tok in SCALES:
                base = frac if frac is not None else (current + mod if current else (1 + mod if mod else 1))
                if SCALES[tok] == 100:
                    current = base * 100
                else:
                    total += base * SCALES[tok]
                    current = 0.0
                frac, mod = None, 0.0
            elif tok == "so" and current:  # speech-to-text often writes "teen sau" as "teen so"
                current *= 100
            elif she and _marathi_hundreds(she.group(1)) is not None:
                current = _marathi_hundreds(she.group(1)) * 100
            else:
                break
            used = True
            i += 1
        if used:
            value = total + current
            if value > 0:
                nxt = toks[i] if i < len(toks) else ""
                prev = toks[start - 1] if start > 0 else ""
                is_qty = nxt in QTY_UNITS or nxt in NOT_MONEY_AFTER
                money = (not is_qty) and (nxt in MONEY_MARKERS or prev in MONEY_MARKERS or value >= 10
                                          or any(t in SCALES or t in FRACTIONS for t in toks[start:i]))
                found.append({"value": int(round(value)), "start": start, "money": money, "qty": is_qty})
        else:
            i += 1
    return found


def _marathi_hundreds(head: str) -> float | None:
    """"अडीच" -> 2.5, "पाच" -> 5, "साडेतीन" -> 3.5 (as in अडीचशे, पाचशे, साडेतीनशे)."""
    extra = {"पाच": 5, "पंधरा": 15, "तीन": 3, "चार": 4, "सहा": 6, "आठ": 8, "नऊ": 9, "दहा": 10, "दोन": 2, "एक": 1, "सात": 7}
    if head.startswith("साडे"):
        rest = _marathi_hundreds(head[4:])
        return rest + 0.5 if rest is not None else None
    return FRACTIONS.get(head) or UNITS.get(head) or extra.get(head)


def parse_amount(text: str) -> int | None:
    # "800 mein se 300 diye": the payment is what comes after "mein se"
    m = re.search(r"(mein se|में से|me se|madhun|मधून)\s", text.lower())
    if m:
        after = [a for a in find_amounts(text[m.end():]) if a["money"]]
        if after:
            return after[0]["value"]
    money = [a for a in find_amounts(text) if a["money"]]
    return money[0]["value"] if money else None


# --- intent words ------------------------------------------------------------------------

def _has(text: str, words) -> bool:
    low = " " + re.sub(r"[,.!?।;:\"'()\-]+", " ", text.lower()) + " "  # "haan, 400" -> " haan 400 "
    low = re.sub(r"\s+", " ", low)
    return any(f" {w} " in low or (len(w) > 3 and w in low) for w in words)


UDHAAR = ["udhaar", "udhar", "udhari", "उधार", "उधारी", "credit", "baaki likh", "likh lo", "khate me", "khate mein",
          "खाते में", "le gaya", "le gayi", "ले गया", "ले गई", "दिया उधार", "baad mein dega", "baad me dega", "बाद में देगा",
          "baad mein degi", "बाद में देगी", "baad mein de dega", "baad mein chuka dega", "baad me chuka dega",
          "बाद में चुका देगा", "नेले", "नेला",
          # Kannada: ಸಾಲ / ಉದ್ರಿ = credit, "took goods", "will give later"
          "ಸಾಲ", "ಸಾಲಾ", "saala", "ಸಾಲವಾಗಿ", "ಸಾಲಕ್ಕೆ", "ಉದ್ರಿ", "ಉಡ್ರಿ", "ಉದರಿ", "udri", "udari", "ಉಧಾರ್", "ಬಾಕಿ ಬರೆ", "baaki bare", "ತಗೊಂಡರು", "ತಗೊಂಡ್ರು",
          "tagondru", "ತೆಗೆದುಕೊಂಡರು", "ಆಮೇಲೆ ಕೊಡ್ತಾರೆ", "ಆಮೇಲೆ ಕೊಡುತ್ತಾರೆ", "amele kodtare"]
# Explicit payment words win over everything.
JAMA = ["jama", "जमा", "paid", "payment", "लौटाए", "lautaye", "chukaya", "चुकाया", "wapas", "वापस", "mile", "मिले",
        "bhar diya", "भर दिया", "kam karo", "कम करो", "ghatao", "घटाओ", "kam kar do", "कम कर दो", "परत", "भरले",
        "ಜಮಾ", "ಕಟ್ಟಿದರು", "ಕಟ್ಟಿದ್ರು", "ಕಟ್ಟಿದ", "kattidru", "kattidaru", "ವಾಪಸ್", "ಪಾವತಿ", "ಹಿಂತಿರುಗಿಸಿದರು"]
# Verbs whose meaning depends on direction: "Ramesh NE 200 diye" = paid you; "Ramesh KO 200 diye" = you gave credit.
GAVE = ["de gaya", "de gayi", "दे गया", "दे गई", "diye", "दिए", "de diye", "दे दिए", "diya", "दिया", "दिले", "dile",
        "ಕೊಟ್ಟ", "ಕೊಟ್ರು", "kottru", "kottaru", "kotru", "kotte"]
TO_CUSTOMER = {"ko", "को", "la", "ला"}
FROM_CUSTOMER = {"ne", "ने"}
# Kannada dative "to X": ರಮೇಶ್‌ಗೆ, ಸುನೀತಾಗೆ, ರಮೇಶನಿಗೆ, Rameshge
KN_DATIVE = re.compile(r"([ಀ-೿]{2,}?)(?:ನಿಗೆ|ಗೆ)")
ROMAN_DATIVE = re.compile(r"([a-z]{3,}?)(?:ige|ge)")


def entry_type(text: str) -> str | None:
    if _has(text, JAMA):
        if _has(text, ["udhaar nahi", "उधार नहीं"]) or not re.search(r"(jama|जमा)\s*(nahi|नहीं)", text.lower()):
            return "jama"
        return "udhaar"  # "jama nahi, udhaar"
    if _has(text, UDHAAR):
        return "udhaar"
    if _has(text, GAVE):
        toks = tokens(text)
        if any(t in FROM_CUSTOMER or re.fullmatch(r"[ऀ-ॿ]{2,}ने", t) for t in toks):
            return "jama"
        if any(t in TO_CUSTOMER or re.fullmatch(r"[ऀ-ॿ]{2,}ला", t) or (KN_DATIVE.fullmatch(t) and t not in STOP)
               for t in toks):
            return "udhaar"
        return "jama"
    return None
YES = ["haan", "han", "ha", "haa", "हाँ", "हां", "हा", "ok", "okay", "ओके", "theek", "thik", "ठीक", "sahi", "सही",
       "likh do", "likho", "लिख दो", "लिखो", "yes", "yeah", "yep", "ji", "जी", "ho", "हो", "बरोबर", "barobar", "save",
       "ಹೌದು", "houdu", "haudu", "ಸರಿ", "sari", "ಹಾ", "ಹಾಂ", "ಹೂಂ", "ಓಕೆ", "ಬರೆ", "ಬರೀರಿ", "ಬರಿ", "bari", "ಆಯ್ತು", "aaytu"]
NO = ["nahi", "nahin", "नहीं", "नही", "na", "ना", "no", "galat", "गलत", "mat", "मत", "cancel", "रहने दो", "rehne do", "nako", "नको",
      "ಇಲ್ಲ", "illa", "ಬೇಡ", "ಬೇಡಾ", "beda", "ग़लत", "wrong", "ತಪ್ಪು", "tappu", "चूक", "chuk"]
# Words that say "that entry was wrong" (not just "no"): a late one offers to remove the last entry.
WRONG = ["galat", "गलत", "ग़लत", "wrong", "mistake", "chuk", "चूक", "ತಪ್ಪು", "tappu", "galti", "गलती", "ग़लती"]
DUES = ["kis kis", "किस किस", "किस-किस", "kiska kiska", "sabka hisaab", "सबका हिसाब", "kaun kaun", "कौन कौन",
        "list", "लिस्ट", "baaki hai", "बाकी है", "बाकी हैं", "who owes", "dues", "kitne log",
        "ಯಾರ್ಯಾರು", "yaaryaaru", "ಯಾರು ಯಾರು", "ಬಾಕಿ ಇದ್ದಾರೆ", "ಬಾಕಿ ಇದೆ", "baaki iddare", "ಯಾರು ಎಷ್ಟು"]
CUSTOMER_QUERY = ["ka hisaab", "का हिसाब", "kitna baaki", "कितना बाकी", "kitne baaki", "कितने बाकी", "ka khata",
                  "का खाता", "chi baki", "ची बाकी", "balance", "how much does", "owe me", "account of",
                  "ಎಷ್ಟು ಬಾಕಿ", "eshtu baaki", "ಲೆಕ್ಕ", "lekka", "हिशोब", "hishob", "hisheb", "किती बाकी", "kiti baki",
                  "account", "khata dikhao", "खाता दिखाओ", "dakhva", "दाखवा"]
UNDO = ["undo", "pichli entry", "पिछली entry", "पिछली एंट्री", "last entry", "galat entry", "गलत एंट्री", "hatao",
        "हटाओ", "mita do", "मिटा दो", "delete", "ಹಿಂದಿನ ಎಂಟ್ರಿ", "ಕೊನೆಯ ಎಂಟ್ರಿ", "ಎಂಟ್ರಿ ತೆಗೆ", "ಎಂಟ್ರಿ ಅಳಿಸು",
        "hindina entry", "entry tegi", "entry alisu"]
SEND = ["bhejo", "bhej do", "bhej de", "bhejna", "भेजो", "भेज दो", "भेज दे", "भेजना", "भेजिए", "send", "पाठव", "पाठवा",
        "ಕಳಿಸು", "ಕಳಿಸಿ", "kalisu", "kalisi", "message kar", "मैसेज कर", "sabko", "सबको", "dila do", "दिला दो", "dilao", "दिलाओ",
        "ಎಲ್ಲರಿಗೂ", "ಎಲ್ಲರಿಗೆ", "ellarigu", "सगळ्यांना", "sagalyanna", "करून द्या", "karun dya", "kar do", "कर दो"]
EVERYONE = {"sab", "sabhi", "sabh", "sabi", "sare", "saare", "sabko", "सब", "सबको", "सभी", "सारे", "everyone", "all",
            "sagle", "सगळे", "सगळ्यांना", "ಎಲ್ಲರಿಗೂ", "ಎಲ್ಲರಿಗೆ", "ellarigu"}


def is_everyone(name: str | None) -> bool:
    return bool(name) and name.strip().lower() in EVERYONE


REMIND = ["yaad dila", "याद दिला", "reminder", "रिमाइंडर", "message bhej", "मैसेज भेज", "sabko bhej", "सबको भेज", "remind",
          "ನೆನಪಿಸ", "nenapisu", "ನೆನಪು ಮಾಡ", "ರಿಮೈಂಡರ್", "आठवण", "athvan", "aathvan", "athavan"]


YES_WORDS = {"haan", "han", "ha", "haa", "haanji", "हाँ", "हां", "हा", "ok", "okay", "ओके", "theek", "thik", "ठीक", "hai", "है",
             "sahi", "सही", "likh", "likho", "लिख", "लिखो", "do", "दो", "lo", "लो", "yes", "ji", "जी", "बरोबर", "barobar",
             "save", "karo", "करो", "kar", "कर", "bilkul", "बिल्कुल", "haanji", "lihi", "लिहा", "हो", "chalega", "चलेगा",
             "ಹೌದು", "houdu", "haudu", "ಸರಿ", "sari", "ಹಾ", "ಹಾಂ", "ಹೂಂ", "ಓಕೆ", "ಬರೆ", "ಬರೀರಿ", "ಬರಿ", "bari", "ಆಯ್ತು", "aaytu",
             "yeah", "yep", "yup", "ya", "sure", "हाँजी", "हांजी"}


# --- period totals ("how much did I receive this month?") ------------------------------------

PERIODS = {
    "today": ["aaj", "आज", "today", "ಇವತ್ತು", "ಇಂದು", "ivattu"],
    "week": ["is hafte", "इस हफ्ते", "इस हफ़्ते", "this week", "hafte mein", "हफ्ते में", "या आठवड्यात", "week", "ಈ ವಾರ", "ee vaara"],
    "month": ["is mahine", "इस महीने", "this month", "mahine mein", "महीने में", "या महिन्यात", "month", "ಈ ತಿಂಗಳು", "ee tingalu"],
    "all": ["ab tak", "अब तक", "so far", "total", "kul", "कुल", "आत्तापर्यंत", "ಇಲ್ಲಿಯವರೆಗೆ", "ಒಟ್ಟು"],
}
ASK_WORDS = ["kitna", "kitne", "कितना", "कितने", "कितनी", "how much", "how many", "total", "kul", "कुल", "किती", "kiti",
             "ಎಷ್ಟು", "eshtu"]
RECEIVED = ["mila", "mile", "मिला", "मिले", "receive", "received", "collect", "collected", "aaya", "aaye", "आया", "आए",
            "jama hua", "jama hue", "जमा हुआ", "जमा हुए", "वसूल", "vasool", "मिळाले", "got", "payment",
            "ಬಂತು", "ಬಂದಿದೆ", "ಬಂದಿತು", "ಸಿಕ್ಕಿತು", "ಜಮಾ ಆಯಿತು", "ಜಮಾ ಆಯ್ತು", "bantu"]
GIVEN = ["udhaar diya", "udhaar gaya", "उधार दिया", "उधार गया", "credit given", "gave credit", "given on credit",
         "udhaar", "उधार", "credit", "ಸಾಲ ಕೊಟ್ಟೆ", "ಸಾಲ ಕೊಟ್ಟಿದ್ದು", "ಸಾಲ", "saala"]


PAID_ASK = ["who has paid", "who paid", "who all paid", "who has cleared", "who cleared", "who settled", "paid me",
            "kisne diya", "kisne diye", "kisne paise", "kisne paisa", "kisne jama", "kisne chuka", "kis kis ne",
            "किसने", "किस किस ने", "किस-किस ने", "kaun kaun ne", "कौन कौन ने", "chukti", "chukta", "chukaya", "chukay",
            "चुकती", "चुकता", "चुकाया", "चुकाई", "चुकाए", "चुकी", "chuki", "kiski udhari", "किसकी उधारी", "kiska udhaar",
            "कोणी दिले", "कोणी पैसे", "ಯಾರು ಕೊಟ್ಟರು", "ಯಾರು ಹಣ ಕೊಟ್ಟ", "ಯಾರು ಜಮಾ", "ಚುಕ್ತಾ"]
PAID_HINT = ["paid", "diya", "diye", "दिया", "दिए", "दिये", "jama", "जमा", "paise", "पैसे", "paisa", "पैसा", "chuk",
             "चुक", "udhari", "उधारी", "cleared", "settled", "दिले", "ಕೊಟ್ಟ", "ಜಮಾ", "ಚುಕ್ತಾ"]
WHO = ["who", "kisne", "kis ", "kiski", "kiska", "kaun", "किसने", "किस ", "किसकी", "किसका", "कौन", "कोणी", "ಯಾರು"]


def is_paid_query(text: str) -> bool:
    """"Who has paid me?", "kiski udhari chukti hui", "kisne paise diye": a question about payments received,
    not a list of who still owes."""
    low = " " + re.sub(r"[,.!?।]+", " ", text.lower()) + " "
    if any(w in low for w in ("baaki", "बाकी", "owe", "ಬಾಕಿ")) and not any(w in low for w in ("chuk", "चुक", "paid")):
        return False
    strong = ("chukti", "chukta", "चुकती", "चुकता", "who has paid", "who paid", "paid me", "kisne", "किसने", "ಚುಕ್ತಾ")
    return (any(w in low for w in PAID_ASK) and (any(w in low for w in strong) or any(w in low for w in PAID_HINT))) \
        or (any(w in low for w in WHO) and any(w in low for w in PAID_HINT) and "udhaar diya" not in low)


def parse_summary(text: str) -> dict | None:
    """Questions about totals for a period: "is mahine kitna jama hua", "How much money did I receive this month?"."""
    low = " " + re.sub(r"[,.!?।]+", " ", text.lower()) + " "
    if not any(w in low for w in ASK_WORDS):
        return None
    period = next((p for p in ("today", "week", "month", "all") if any(w in low for w in PERIODS[p])), None)
    focus = "jama" if _has(text, RECEIVED) else ("udhaar" if _has(text, GIVEN) else None)
    if not period and not focus:
        return None
    if "baaki" in low or "बाकी" in low or "ಬಾಕಿ" in low or "owe" in low:
        return None  # "kitna baaki hai" is about dues, not a period total
    if period in (None, "all") and focus == "udhaar" and re.search(r" (hai|है|आहे|ಇದೆ) ", low):
        return {"dues": True}  # "total kitna udhaar hai" = how much is owed right now
    return {"period": period or "month", "focus": focus}


def is_yes(text: str) -> bool:
    """Strict: EVERY word must be a yes-word. "haan, 400" or "haan Sunita ka" is a correction, never a save.
    A lone Marathi "हो" counts; Hinglish "ho gaya" does not."""
    toks = tokens(text)
    if not toks or len(toks) > 4 or _has(text, NO):
        return False
    if toks == ["ho"]:
        return False
    return all(t in YES_WORDS for t in toks) and any(t not in {"hai", "है", "do", "दो", "lo", "लो", "karo", "करो", "kar", "कर", "ji", "जी"} for t in toks)


def is_no(text: str) -> bool:
    return _has(text, NO)


# --- names -------------------------------------------------------------------------------

STOP = set(UNITS) | set(SCALES) | set(FRACTIONS) | set(MODIFIERS) | QTY_UNITS | {
    "ko", "को", "ne", "ने", "ka", "ki", "ke", "का", "की", "के", "se", "से", "aur", "और", "tak", "तक", "hai", "है",
    "ji", "जी", "bhai", "भाई", "bhaiya", "भैया", "aaj", "आज", "kal", "कल", "abhi", "अभी", "mera", "मेरा", "likh",
    "लिख", "do", "दो", "la", "ला", "ना", "नी", "ni", "chi", "ची", "रुपये", "rupaye", "rs", "kya", "क्या",
    "kis", "किस", "kiska", "किसका", "kaun", "कौन", "paisa", "पैसा", "paise", "पैसे", "hisaab", "हिसाब", "sab", "सब",
    "sabka", "सबका", "batao", "बताओ", "aaj", "kisko", "किसको", "entry", "एंट्री", "pichli", "पिछली",
    # Kannada particles and question words
    "ಗೆ", "ge", "ಅವರಿಗೆ", "avarige", "ಅವರು", "avaru", "ಅವರ", "avara", "ರೂಪಾಯಿ", "rupayi", "ರೂ", "ಬಾಕಿ", "ಇದೆ", "ಎಷ್ಟು",
    "ಯಾರು", "ಯಾರ್ಯಾರು", "ಯಾರಿಗೆ", "ಯಾರ", "ಈ", "ಇವತ್ತು", "ಇಂದು", "ತಿಂಗಳು", "ವಾರ", "ಎಂಟ್ರಿ", "ಹಿಂದಿನ", "ಕೊನೆಯ", "ಆಮೇಲೆ",
    "ಸಾಮಾನು", "ಹಣ", "ದುಡ್ಡು", "ನಾನು", "ಅವನು", "ಅವಳು"
} | {w for w in YES + NO + UDHAAR + JAMA if " " not in w}
NAME_AFTER = {"ko", "को", "ne", "ने", "ka", "का", "ki", "की", "ke", "के", "la", "ला", "ni", "नी", "chi", "ची", "से", "se",
              "ಗೆ", "ge", "ಅವರಿಗೆ", "avarige", "ಅವರ", "avara"}


# English words that are never customer names ("Give Priya 120", "How much does Ramesh owe?")
EN_STOP = {"give", "gave", "add", "write", "put", "please", "how", "much", "does", "do", "did", "who", "what", "whose", "is",
           "are", "the", "a", "an", "to", "for", "of", "me", "my", "i", "should", "today", "delete", "remove", "last",
           "entry", "owe", "owes", "money", "rupees", "rupee", "credit", "paid", "pay", "by", "due", "remind", "show",
           "tell", "account", "balance", "yes", "no", "okay", "new", "customer", "and", "with", "on", "has", "have", "from",
           "total", "this", "week", "month", "much", "did", "receive", "received", "got", "money",
           # filler in spoken corrections: "Hey, I made a mistake, I meant 400"
           "hey", "hi", "hello", "oh", "oops", "wait", "sorry", "actually", "mistake", "made", "meant", "mean", "wanted",
           "want", "say", "said", "it", "was", "be", "wrong", "not",
           # Hindi/Marathi period and question words are never names either
           "is", "इस", "kul", "कुल", "kitna", "kitne", "कितना", "कितने", "कितनी", "hafte", "हफ्ते", "हफ़्ते", "mahine",
           "महीने", "aaj", "आज", "ab", "अब", "या", "किती", "kiti", "आठवड्यात", "महिन्यात"}

HONORIFIC = {"bhai", "भाई", "bhaiya", "भैया", "ji", "जी", "didi", "दीदी", "seth", "सेठ", "sahab", "साहब", "saab", "aunty",
             "आंटी", "uncle", "अंकल", "chacha", "चाचा", "kaka", "काका", "tai", "ताई", "mausi", "मौसी", "bhabhi", "भाभी",
             "dada", "दादा", "anna", "अण्णा", "madam", "मैडम", "ಅವರು", "avaru", "ಅಣ್ಣ", "ಅಕ್ಕ", "akka", "ಸಾರ್", "sir"}


def _is_word(tok: str) -> bool:
    return (tok not in STOP and tok not in HONORIFIC and tok not in EN_STOP and not re.fullmatch(r"[\d.]+", tok)
            and len(tok) > 1)


def parse_name(text: str, has_draft: bool = False) -> str | None:
    """The customer is the word before ko/ne/ka ("Ramesh ko ...", "सुरेश ने ..."), skipping honorifics
    ("Ramesh bhai ko"), or a Marathi "-ला"/"-ने" suffix, or a bare leading name ("Ramesh 200 udhaar")."""
    raw = raw_tokens(text)
    toks = tokens(text)
    for i, tok in enumerate(toks[1:], start=1):
        if tok in NAME_AFTER:
            j = i - 1
            while j >= 0 and toks[j] in HONORIFIC:
                j -= 1
            if j >= 0 and _is_word(toks[j]):
                name = raw[j]
                # two-word names at the start: "Ramesh doodhwala ko", "रमेश दूधवाले को"
                if j == 1 and _is_word(toks[0]):
                    name = f"{raw[0]} {name}"
                return name.strip(" ,.")
    if _has(text, CUSTOMER_QUERY):
        # Marathi "गणेशचा हिशोब" / "Ganeshcha hishob", English "Sunita's account": the owner's name for an account
        for i, tok in enumerate(toks[:4]):
            m = re.fullmatch(r"([ऀ-ॿ]{2,})(?:चा|ची|चे)|([a-z]{3,})(?:cha|chi|che)", tok)
            if m and tok not in STOP and tok not in {"बचा", "सोचा", "पहुँचा", "पहुंचा", "acha", "accha", "achha", "bacha"}:
                return (m.group(1) or raw[i][:-3]).strip(" ,.")
        m = re.search(r"\b([A-Za-z]{2,})['’]s\b", text)
        if m:
            return m.group(1)
    money_talk = parse_amount(text) is not None or entry_type(text) is not None or _has(text, REMIND)
    for i, tok in enumerate(toks[:3]):
        if re.search(r"(wala|vala|वाला|वाले|wali|वाली)$", tok) or not money_talk:
            continue  # "doodhwala" is a nickname, not Marathi "Ramesh-la"
        # "-ला" anywhere near the start; "-ने"/"-नी" only as the first word, and never Hindi words like महीने, अपने, देने
        hindi_ne = {"महीने", "अपने", "सामने", "पहले", "कहने", "देने", "लेने", "होने", "करने", "रहने", "जाने", "आने",
                    "मैंने", "उसने", "किसने", "जिसने", "इसने", "हमने", "तुमने", "आपने", "उन्होंने", "पैसे", "पुराने"}
        m = re.fullmatch(r"([ऀ-ॿ]{2,})ला|([a-z]{3,})la", tok)
        if not m and i == 0 and tok not in hindi_ne:
            m = re.fullmatch(r"([ऀ-ॿ]{2,})(?:ने|नी)()", tok)
        if m and tok not in STOP:
            return (m.group(1) or raw[i][:-2]).strip()
        # Kannada dative "ರಮೇಶ್‌ಗೆ" / "Rameshge" = to Ramesh
        k = KN_DATIVE.fullmatch(tok)
        if k and tok not in STOP:
            return k.group(1)
        k = ROMAN_DATIVE.fullmatch(tok)
        if k and i == 0 and tok not in STOP:
            return raw[i][:len(k.group(1))]
    # A bare name: "Ramesh 200 udhaar", or a correction "nahi nahi, Suresh"
    content = [(raw[i], t) for i, t in enumerate(toks) if t not in NO and t not in HONORIFIC and t not in EN_STOP]
    if content and (money_talk or (has_draft and _has(text, NO)) or _has(text, CUSTOMER_QUERY)):
        word, tok = content[0]
        if _is_word(tok) and not match_item(tok) and (word[:1].isupper() or re.match(r"[\u0900-\u0DFF]", word)
                                                       or (has_draft and len(content) == 1)):
            return word.strip(" ,.")
    return None


# Case endings that stick to a name in languages without full rule support ("to Ramesh", "Ramesh's"),
# so "রমেশকে", "ரமேஷுக்கு" or "రమేష్‌కి" still find the customer Ramesh. Longest first.
CASE_ENDINGS = ["வுக்கு", "ுக்கு", "க்கு",        # Tamil -kku
                "య్క్క్", "కు", "కి",               # Telugu -ku / -ki
                "യ്ക്ക്", "ിന്", "ക്ക്",             # Malayalam -kku / -inu
                "কে", "ের",                       # Bengali -ke, -er
                "નું", "ને",                       # Gujarati -ne, -nu
                "ਨੂੰ", "କୁ"]                        # Punjabi -nu, Odia -ku


def strip_case(name: str | None) -> str | None:
    if not name:
        return name
    bare = re.sub("[\u200c\u200d]", "", name.strip())
    for end in CASE_ENDINGS:
        if bare.endswith(end) and len(bare) - len(end) >= 2:
            return bare[: -len(end)]
    return bare


def split_entries(text: str) -> list[str]:
    """Splits "Ramesh ko 200 aur Sunita ko 100 jama" into one phrase per customer entry. A piece with no name or
    no amount ("aata 5 kg") stays with the entry before it."""
    out: list[str] = []
    for p in re.split(r"\s(?:aur|और|ani|आणि|and|,)\s", text):
        if out and (parse_amount(p) is None or parse_name(p) is None):
            out[-1] += " " + p
        else:
            out.append(p)
    return [p.strip() for p in out if p.strip()]


def count_entries(text: str) -> int:
    """How many separate customer entries are in one sentence ("Ramesh ko 200 aur Sunita ko 100")."""
    parts = re.split(r"\s(?:aur|और|ani|आणि|and|,)\s", text)
    return sum(1 for p in parts if parse_amount(p) is not None and parse_name(p) is not None) or 1


# --- dates -------------------------------------------------------------------------------

WEEKDAYS = {
    0: ["monday", "somvar", "सोमवार", "सोमवारी", "ಸೋಮವಾರ"], 1: ["tuesday", "mangalvar", "मंगलवार", "मंगळवारी", "ಮಂಗಳವಾರ"],
    2: ["wednesday", "budhvar", "बुधवार", "बुधवारी", "ಬುಧವಾರ"], 3: ["thursday", "guruvar", "गुरुवार", "गुरुवारी", "ಗುರುವಾರ"],
    4: ["friday", "shukravar", "शुक्रवार", "शुक्रवारी", "ಶುಕ್ರವಾರ"], 5: ["saturday", "shanivar", "शनिवार", "शनिवारी", "ಶನಿವಾರ"],
    6: ["sunday", "ravivar", "इतवार", "रविवार", "रविवारी", "itvar", "ಭಾನುವಾರ"],
}


def parse_due(text: str, today: date | None = None) -> str | None:
    today = today or clock.today()
    low = text.lower()
    # the FIRST weekday mentioned wins: "Sunday tak, Monday nahi" -> Sunday
    hits = [(low.find(w), wd) for wd, words in WEEKDAYS.items() for w in words if w in low]
    if hits:
        wd = min(hits)[1]
        days = (wd - today.weekday()) % 7 or 7
        return (today + timedelta(days=days)).isoformat()
    m = re.search(r"(\S+)\s+(?:din|दिन|divas|दिवस)", low)  # "das din mein", "3 din mein"
    if m:
        n = _word_value(m.group(1).replace(",", ""))
        if n and 0 < n <= 365:
            return (today + timedelta(days=int(n))).isoformat()
    if any(w in low for w in ["agle mahine", "अगले महीने", "next month", "पुढच्या महिन्यात"]):
        y, mo = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        try:
            return date(y, mo, today.day).isoformat()
        except ValueError:
            return date(y, mo, 28).isoformat()
    if any(w in low for w in ["parso", "परसों"]):
        return (today + timedelta(days=2)).isoformat()
    if re.search(r"\b(kal|tomorrow|naale)\b|कल|उद्या|ನಾಳೆ", low) and any(w in low for w in ["tak", "तक", "dega", "देगा", "degi", "देगी", "dene", "पर्यंत", "ಒಳಗೆ", "ಕೊಡ್ತಾರೆ", "ಕೊಡುತ್ತಾರೆ", "kodtare"]):
        return (today + timedelta(days=1)).isoformat()
    if any(w in low for w in ["agle hafte", "अगले हफ्ते", "next week", "ek hafte", "एक हफ्ते"]):
        return (today + timedelta(days=7)).isoformat()
    if any(w in low for w in ["mahine ke end", "month end", "महीने के अंत", "महीने के आखिर", "mahine ke aakhir"]):
        nxt = (today.replace(day=28) + timedelta(days=4))
        return (nxt - timedelta(days=nxt.day)).isoformat()
    m = re.search(r"(\d{1,2})\s*(?:tarikh|तारीख|tareekh|तारीख़)", low)
    if m:
        d = int(m.group(1))
        y, mo = today.year, today.month
        if d <= today.day:
            mo, y = (1, y + 1) if mo == 12 else (mo + 1, y)
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


# --- items -------------------------------------------------------------------------------

CATALOG = ["aata", "chawal", "daal", "cheeni", "chai patti", "tel", "doodh", "dahi", "paneer", "ghee", "namak",
           "masala", "haldi", "mirch", "besan", "maida", "sooji", "poha", "biscuit", "chips", "maggi", "namkeen",
           "bread", "anda", "sabun", "surf", "shampoo", "toothpaste", "agarbatti", "matchbox", "cold drink",
           "pani bottle", "cigarette", "gutka", "kurkure", "chocolate", "rusk", "atta", "sugar", "rice", "oil", "milk"]
CATALOG_HI = {"आटा": "aata", "चावल": "chawal", "दाल": "daal", "चीनी": "cheeni", "शक्कर": "cheeni", "तेल": "tel",
              "दूध": "doodh", "दही": "dahi", "घी": "ghee", "नमक": "namak", "बिस्कुट": "biscuit", "चिप्स": "chips",
              "मैगी": "maggi", "साबुन": "sabun", "अंडा": "anda", "अंडे": "anda", "ब्रेड": "bread", "चाय": "chai patti",
              "पोहा": "poha", "बेसन": "besan", "मैदा": "maida", "नमकीन": "namkeen",
              "ಅಕ್ಕಿ": "chawal", "ಸಕ್ಕರೆ": "cheeni", "ಎಣ್ಣೆ": "tel", "ಹಾಲು": "doodh", "ಮೊಸರು": "dahi", "ಬೇಳೆ": "daal",
              "ಹಿಟ್ಟು": "aata", "ಉಪ್ಪು": "namak", "ಬಿಸ್ಕತ್": "biscuit", "ಸೋಪು": "sabun", "ಮೊಟ್ಟೆ": "anda", "ಟೀ": "chai patti"}


# Roman words for catalog items whose catalog name is two words or a different word.
CATALOG_ALIAS = {"chai": "chai patti", "chaipatti": "chai patti", "tea": "chai patti", "colddrink": "cold drink",
                 "pepsi": "cold drink", "coke": "cold drink", "bisleri": "pani bottle"}


def match_item(word: str) -> tuple[str, bool] | None:
    """Returns (catalog item, corrected?) for a heard word, e.g. "chicks" -> ("chips", True)."""
    w = word.lower()
    if w in CATALOG_HI:
        return CATALOG_HI[w], False
    if w in CATALOG_ALIAS:
        return CATALOG_ALIAS[w], False
    if w in CATALOG:
        return w, False
    if len(w) < 4 or w in STOP or not re.fullmatch(r"[a-z]+", w):
        return None
    close = difflib.get_close_matches(w, CATALOG, n=1, cutoff=0.72)
    return (close[0], True) if close else None


def parse_items(text: str) -> tuple[str | None, list[str]]:
    """Returns ("aata 5 kilo, chips 2 packet", ["chicks -> chips"])."""
    raw = raw_tokens(text)
    toks = tokens(text)
    items, fixes, i = [], [], 0
    while i < len(toks):
        pair = f"{toks[i]} {toks[i + 1]}".lower() if i + 1 < len(toks) else ""
        if pair in CATALOG:  # two-word items: "chai patti", "cold drink", "pani bottle"
            hit = (pair, False)
            i += 1  # the quantity is looked for around the item's last word
        else:
            hit = match_item(toks[i]) if not re.fullmatch(r"[\d.,₹ ]+", toks[i]) else None
        if hit:
            name, fixed = hit
            if fixed:
                fixes.append(f"{raw[i]} -> {name}")
            qty = ""
            for k in (i + 1, i - 2):  # "aata 5 kilo" or "5 kilo aata"
                if 0 <= k < len(toks) - 1 and _word_value(toks[k]) is not None and toks[k + 1] in QTY_UNITS:
                    n = _word_value(toks[k])
                    qty = f" {int(n) if n == int(n) else n} {toks[k + 1]}"  # "पाँच किलो" -> "5 किलो"
                    break
            if name not in [x.split(" ")[0] for x in items]:
                items.append(name + qty)
        i += 1
    return (", ".join(items) or None), fixes


# --- whole utterance ---------------------------------------------------------------------

LIST_SPLIT = re.compile(r"\s*(?:,|।|;|\baur\b|और|\band\b|\bani\b|आणि|ಮತ್ತು)\s*", re.IGNORECASE)


def parse_line_items(text: str) -> list[dict]:
    """A shopping list said in one breath, each item with its own price:
    "aata 5 kilo saath rupaye, cheeni 2 kilo assi rupaye, aur ek Maggi baarah rupaye"
    -> [{item: aata, qty: "5 kilo", price: 60}, {item: cheeni, ...}, {item: maggi, ...}].
    Only returned for two or more priced items, so a plain single entry is read exactly as before."""
    lines = []
    for part in LIST_SPLIT.split(text):
        toks = tokens(part)
        item = next((hit[0] for t in toks if not re.fullmatch(r"[\d.]+", t) and (hit := match_item(t))), None)
        if not item:
            continue
        found = find_amounts(part)
        prices = [a["value"] for a in found if a["money"]]
        if len(prices) != 1:
            continue
        qty = next((f"{a['value']} {toks[a['start'] + 1]}" for a in found if a["qty"] and a["start"] + 1 < len(toks)), None)
        lines.append({"item": item, "qty": qty, "price": prices[0]})
    return lines if len(lines) >= 2 else []


# --- self-corrections said in one breath ---------------------------------------------------
# "aata 60, arre nahi aata nahi, chawal 90" / "200 rupaye, nahi 300" / "Ganesh ko 150, ruko, Ganesh nahi Ramesh ko":
# people fix themselves mid-sentence. The rules keep only the final version; the AI is told the same, and a
# corrected sentence is always read back (never quick-saved).

NEG = {"nahi", "nahin", "नहीं", "नही", "not", "no", "nako", "नको", "illa", "ಇಲ್ಲ", "alla", "ಅಲ್ಲ"}
CANCEL_ITEM = NEG | {"hata", "हटा", "hatao", "हटाओ", "cancel", "kaat", "काट", "kaato", "काटो", "mat", "मत", "remove",
                     "ಬೇಡ", "beda", "tegi", "ತೆಗಿ"}
FILLERS = {"ruko", "रुको", "ruk", "रुक", "wait", "arre", "अरे", "are", "sorry", "सॉरी", "matlab", "मतलब", "actually",
           "hmm", "uski", "उसकी", "jagah", "जगह", "instead", "karo", "करो", "kar", "do", "दो", "ek", "minute", "मिनट"}
CASE_MARKS = {"ko", "को", "ne", "ने", "ka", "का", "ki", "की", "ke", "के", "la", "ला", "ge", "ಗೆ"}
RUPEE_WORDS = {"rupaye", "rupees", "rupee", "rupay", "rs", "रुपये", "रुपए", "रूपये", "rupe", "ರೂಪಾಯಿ", "rupayi"}
CLAUSE_SPLIT = re.compile(r"\s*(?:,|।|;|\.\.\.|…|—|\s-\s)\s*")
_NUMISH = lambda t: _word_value(t) is not None or t in SCALES or t in FRACTIONS or t in MODIFIERS or t in ("so", "sawa", "सवा")


def _amount_span(toks: list[str], start: int) -> int:
    """End (exclusive) of the money amount that begins at toks[start], swallowing a following "rupaye"."""
    i = start
    while i < len(toks) and _NUMISH(toks[i]):
        i += 1
    while i < len(toks) and toks[i] in RUPEE_WORDS:
        i += 1
    return i


def _without(raw: list[str], drop: set[int]) -> list[str]:
    return [t for k, t in enumerate(raw) if k not in drop]


def resolve_corrections(text: str) -> tuple[str, bool]:
    """Returns (the sentence with only its final version kept, whether anything was corrected)."""
    clauses = [c for c in CLAUSE_SPLIT.split(text) if c.strip()]
    kept: list[list[str]] = []          # raw tokens of the clauses kept so far
    corrected, pending_neg = False, False
    for clause in clauses:
        raw = raw_tokens(clause)
        toks = [t.replace("₹", "").replace(",", "").strip().lower() for t in raw]
        if any(t in ("ruko", "रुको", "wait", "sorry", "सॉरी", "arre", "अरे", "matlab", "मतलब") for t in toks):
            corrected = True
        # 1. "A nahi B" inside a clause: amounts, names or items -> keep B
        k = 1
        while k < len(toks) - 1:
            if toks[k] in NEG and toks[k + 1] not in NEG | FILLERS:
                before = [a for a in find_amounts(" ".join(toks[:k])) if _amount_span(toks, a["start"]) >= k]
                after = find_amounts(" ".join(toks[k + 1:]))
                if before and after and after[0]["start"] == 0:
                    drop = set(range(before[-1]["start"], k + 1))
                    raw, toks, corrected = _without(raw, drop), _without(toks, drop), True
                    k = max(1, before[-1]["start"])
                    continue
                a = k - 2 if toks[k - 1] in CASE_MARKS and k >= 2 else k - 1
                A, B = toks[a], toks[k + 1]
                said_before = any(A in [t.lower() for t in r] for r in kept)
                if (said_before and A not in STOP and B not in STOP and not _NUMISH(A) and not _NUMISH(B)
                        and re.fullmatch(r"[\w\u0900-\u0DFF]+", B)):
                    for r in kept:  # "Ganesh nahi Ramesh": every earlier Ganesh becomes Ramesh
                        r[:] = [raw[k + 1] if t.lower() == A else t for t in r]
                    drop = set(range(a, k + 1))
                    raw, toks, corrected = _without(raw, drop), _without(toks, drop), True
                    continue
            k += 1
        # 2. a clause that cancels an item: "cheeni hata do", "आटा नहीं", "aata cancel karo"
        item = next((h[0] for t in toks if not re.fullmatch(r"[\d.]+", t) and (h := match_item(t))), None)
        has_money = any(a["money"] for a in find_amounts(" ".join(toks)))
        if item and not has_money and any(t in CANCEL_ITEM for t in toks):
            for r in kept:
                rt = [t.replace("₹", "").replace(",", "").strip().lower() for t in r]
                hits = [j for j, t in enumerate(rt) if (h := match_item(t)) and h[0] == item]
                if not hits:
                    continue
                drop = set(hits)
                for j in hits:  # its quantity ("2 kilo") and, when it was priced on its own, its price
                    for q in (j - 2, j + 1):
                        if 0 <= q < len(rt) - 1 and _word_value(rt[q]) is not None and rt[q + 1] in QTY_UNITS:
                            drop |= {q, q + 1}
                priced = [a for a in find_amounts(" ".join(rt)) if a["money"]]
                if len(priced) == 1 and len([1 for t in rt if match_item(t)]) == 1:
                    drop |= set(range(priced[0]["start"], _amount_span(rt, priced[0]["start"])))
                r[:] = _without(r, drop)
            corrected = True
            continue
        # 3. a clause that is only "nahi" / "nahi nahi" / "ruko": the next amount replaces the earlier one
        content = [t for t in toks if t not in NEG and t not in FILLERS]
        lead_neg = bool(toks) and toks[0] in NEG
        if not content and any(t in NEG for t in toks) and kept:
            pending_neg = True
            continue
        if not content:
            continue
        if (lead_neg or pending_neg) and kept:
            new = find_amounts(" ".join(content))
            if any(a["money"] for a in new):
                for r in reversed(kept):
                    rt = [t.replace("₹", "").replace(",", "").strip().lower() for t in r]
                    old = [a for a in find_amounts(" ".join(rt)) if a["money"]]
                    if old:
                        r[:] = _without(r, set(range(old[-1]["start"], _amount_span(rt, old[-1]["start"]))))
                        corrected = True
                        break
            raw = [t for t in raw if t.replace(",", "").lower() not in NEG and t.lower() not in FILLERS]
        pending_neg = False
        kept.append([t for t in raw if t.lower() not in FILLERS or t.lower() in ("do", "दो", "ek", "kar", "karo")])
    if not corrected:
        return text, False
    return ", ".join(" ".join(r) for r in kept if r), True


WALA = re.compile(r"(\S+)\s+(वाले|वाला|वाली|wale|wala|wali|vale|vala|vali)(?=[\s,।.?!]|$)", re.IGNORECASE)
NEW_CUSTOMER = re.compile(r"(?:^|\s)(?:naya|naye|nayi|नया|नए|नई|new)\s+(?:grahak|grahaak|ग्राहक|customer)"
                          r"(?:\s+(?:hai|है))?\s*[,।]?", re.IGNORECASE)


def join_wala(text: str) -> str:
    """Speech-to-text often splits nicknames: "दूध वाले" -> "दूधवाले", so it isn't read as a customer called "वाले".
    A number before it stays apart ("नब्बे वाले" = the one owing 90)."""
    return WALA.sub(lambda m: m.group(0) if _word_value(m.group(1).lower()) is not None or
                    re.fullmatch(r"[\d.,₹]+", m.group(1)) else m.group(1) + m.group(2), text)


def understand(text: str, has_draft: bool = False, today: date | None = None) -> dict:
    """Best-effort parse of one utterance into an intent plus fields. Never raises."""
    text = join_wala(text)
    # "naya grahak Sunita Kumari ko 100 udhaar": a second person whose name is already in the khata
    force_new = bool(NEW_CUSTOMER.search(text))
    if force_new:
        text = NEW_CUSTOMER.sub(" ", text).strip(" ,")
    original = text
    if not has_draft:
        text, corrected = resolve_corrections(text)
    else:
        corrected = False
    amount = parse_amount(text)
    name = parse_name(text, has_draft=has_draft)
    etype = entry_type(text)
    items, fixes = parse_items(text)
    lines = parse_line_items(text)
    if lines:  # several priced items: the entry is their total, and the list is kept item by item
        amount = sum(l["price"] for l in lines)
        items = ", ".join(f"{l['item']}{' ' + l['qty'] if l['qty'] else ''} ₹{l['price']}" for l in lines)
    due = parse_due(text, today)
    if amount is None and not has_draft and is_paid_query(text):
        period = next((p for p in ("today", "week", "month") if any(w in " " + text.lower() + " " for w in PERIODS[p])), None)
        return {"intent": "paid_query", "customer_name": None, "entry_type": "jama", "amount_rupees": None,
                "items": None, "item_fixes": [], "due_date": None, "period": period or "all"}
    summary = parse_summary(text) if amount is None and not name else None
    if summary and summary.get("dues"):
        return {"intent": "dues_query", "customer_name": None, "entry_type": None, "amount_rupees": None,
                "items": None, "item_fixes": [], "due_date": None}
    if summary and not (has_draft and is_yes(text)):
        return {"intent": "summary_query", "customer_name": None, "entry_type": summary["focus"], "amount_rupees": None,
                "items": None, "item_fixes": [], "due_date": None, "period": summary["period"]}
    if count_entries(text) > 1:
        return {"intent": "multiple", "customer_name": name, "entry_type": etype, "amount_rupees": amount,
                "items": items, "item_fixes": fixes, "due_date": due}

    if has_draft and is_yes(text):
        intent = "confirm"
    elif has_draft and is_no(text) and (amount or name or etype):
        intent = "correct"
    elif has_draft and is_no(text):
        intent = "cancel"
    elif _has(text, UNDO):
        intent = "undo"
    elif _has(text, REMIND) and _has(text, SEND):
        intent = "send_reminders"
    elif _has(text, REMIND):
        intent = "reminders"
    elif _has(text, CUSTOMER_QUERY) and name and not amount:
        intent = "customer_query"
    elif _has(text, DUES) and not amount:
        intent = "dues_query"
    elif has_draft and (amount or etype or due or items) and not name:
        intent = "correct"
    elif has_draft and _has(text, YES) and (amount or name or etype):
        intent = "correct"  # "haan, 400" / "haan Sunita ka": a yes that changes something is a correction
    elif amount or etype or name:
        intent = "entry"
    else:
        intent = "unclear"
    return {"intent": intent, "customer_name": name, "entry_type": etype, "amount_rupees": amount,
            "items": items, "item_fixes": fixes, "due_date": due, **({"lines": lines} if lines else {}),
            **({"self_corrected": True} if corrected else {}), **({"force_new": True} if force_new and name else {})}


def script_language(text: str) -> str:
    """Guess the reply language from typed text: Kannada, Marathi, Hindi (Devanagari or Roman Hinglish) or English."""
    if re.search(r"[ಀ-೿]", text):
        return "kn-IN"
    for lo, code in ((0x0980, "bn-IN"), (0x0A00, "pa-IN"), (0x0A80, "gu-IN"), (0x0B00, "od-IN"), (0x0B80, "ta-IN"),
                     (0x0C00, "te-IN"), (0x0D00, "ml-IN")):
        if re.search(f"[{chr(lo)}-{chr(lo + 0x7F)}]", text):
            return code
    if re.search(r"[ऀ-ॿ]", text):
        end = r"(?=[\s,।.?!]|$)"  # Devanagari matras break \b, so mark word ends by hand
        if "ळ" in text:  # ळ is everyday Marathi (मिळाले, मंगळवार) and almost never Hindi
            return "mr-IN"
        marathi = (rf"(आहे|नको|दिले|झाले|पर्यंत|उद्या|अडीच|लिहू|बरोबर|किती|महिन्यात|आठवड्यात|नाही{end}|[ऀ-ॿ]+शे{end}|"
                   rf"[ऀ-ॿ]{{2,}}(?<!वा)ला{end})")  # "रमेशला" is Marathi; "दूधवाला" is Hindi
        # "-ला" alone is also Hindi ("मिला", "दिला"), so it only counts next to money talk
        m = re.search(marathi, text)
        if m and (not m.group(0).endswith("ला") or parse_amount(text) or _has(text, UDHAAR + JAMA)):
            return "mr-IN"
        return "hi-IN"
    low = " " + re.sub(r"\s+", " ", re.sub(r"[,.!?।;:\"'()\-]+", " ", text.lower())) + " "
    hinglish = ["ko", "ne", "ka", "ki", "hai", "udhaar", "udhar", "jama", "sau", "hazaar", "haan", "nahi", "tak",
                "dega", "kis", "baaki", "hisaab", "rameshla", "lihu", "likho", "likh", "theek", "rupaye", "diye",
                "kitna", "kitne", "kitni", "mahine", "hafte", "hua", "hue", "mila", "mile", "diya", "aaj", "paisa",
                "paise", "batao", "kya", "mujhe", "maine", "kal", "abhi", "wala", "gaya", "kiya", "karo", "aur", "bhi",
                "pichli", "pichla", "hatao", "hata", "mitao", "bhejo", "bhej", "sabko", "sab", "yaad", "dila", "dilao",
                "kisko", "kisne", "dena"]
    # Roman Kannada ("Rameshge innooru saala") comes before Roman Marathi: "saala" also ends in "-la"
    kn_words = {"saala", "udri", "houdu", "haudu", "illa", "beda", "eshtu", "kattidru", "kattidaru", "kottru", "kottaru",
                "innooru", "munnooru", "naanooru", "ainooru", "nooru", "saavira", "aivattu", "ippattu", "ivattu",
                "tingalu", "yaaryaaru", "lekka", "amele", "rupayi", "nenapisu"}
    if any(w in kn_words for w in low.split()):
        return "kn-IN"
    # Roman Marathi: "Rameshla", "lihu ka", "adeechshe". Hindi words that also end in "-la" don't count.
    hindi_la = {"mila", "wala", "wali", "chala", "kala", "pehla", "pahla", "gala", "bola", "khula", "mela", "sala",
                "tala", "pala", "hila", "dila", "kila", "jala", "bhala", "akela", "thela", "kela", "dala", "nikla"}
    # "she" is Marathi for hundred only after a number ("don she" = 200), never English "she'll"
    roman_marathi = (re.search(r"\b(?:ek|don|teen|tin|char|chaar|paach|pach|saha|saat|aath|nau)\s?she\b|lihu|\baahe\b|"
                               r"\bnako\b|\bkiti\b|milale|adeech", low)
                     or any(w.endswith("la") and len(w) > 3 and w not in hindi_la and not w.endswith(("wala", "vala"))
                            for w in low.split()))
    if roman_marathi:
        return "mr-IN"
    if any(f" {w} " in low for w in hinglish):
        return "hi-IN"
    return "en-IN"
