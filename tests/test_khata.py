"""Keyless tests: the rule parser and the conversation run with no API keys, exactly as `docker compose up` does."""
import asyncio
import os
from datetime import date

import pytest

os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "openai"

from app import khata, ledger, parser  # noqa: E402

FRI = date(2026, 11, 27)


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch, request):
    monkeypatch.setattr(ledger, "DB_PATH", tmp_path / "khata.db")
    ledger.reset_demo()
    if "shared_names" not in request.keywords:
        # The demo has "Ramesh" and "Ramesh doodhwala", so a bare "Ramesh" asks which one.
        # Most tests are about other things: give them one Ramesh, and a doodhwala with his own name.
        with ledger.db() as conn:
            conn.execute("UPDATE customers SET name='Mukesh doodhwala', name_key=? WHERE name='Ramesh doodhwala'",
                         (ledger.name_key("Mukesh doodhwala"),))
    khata.SESSIONS.clear()


def say(*lines, sid="t"):
    out = None
    for line in lines:
        out = asyncio.run(khata.handle(sid, line))
    return out


# --- numbers and parsing -----------------------------------------------------------------

@pytest.mark.parametrize("text,amount", [
    ("Ramesh ko dhai sau ka udhaar", 250), ("रमेश को ढाई सौ का उधार", 250), ("dedh hazaar", 1500),
    ("sawa sau", 125), ("sava do sau", 225), ("pachpan rupaye", 55), ("barah sau", 1200), ("paune do sau", 175), ("saadhe teen sau", 350), ("do hazaar paanch sau", 2500),
    ("रमेशला अडीचशे उधार", 250), ("₹1,200 udhaar", 1200), ("aata 5 kilo, 60 rupaye", 60),
])
def test_amounts(text, amount):
    assert parser.parse_amount(text) == amount


def test_quantities_are_not_money():
    assert parser.parse_amount("aata 5 kilo aur 2 packet chips") is None


def test_full_sentence():
    r = parser.understand("Ramesh ko dhai sau ka udhaar, aata 5 kilo, Monday tak dega", today=FRI)
    assert r == {"intent": "entry", "customer_name": "Ramesh", "entry_type": "udhaar", "amount_rupees": 250,
                 "items": "aata 5 kilo", "item_fixes": [], "due_date": "2026-11-30"}


def test_misheard_item_is_corrected():
    r = parser.understand("Mohan ko 2 packet chicks, 40 rupaye udhaar")
    assert r["items"] == "chips 2 packet" and r["item_fixes"] == ["chicks -> chips"]


@pytest.mark.parametrize("text,items", [("Ramesh ko 120 rupaye udhaar, chai patti", "chai patti"),
                                        ("Ramesh ko 120 ka udhaar, chai aur doodh", "chai patti, doodh"),
                                        ("Sunita ko 40 udhaar, cold drink", "cold drink")])
def test_two_word_items(text, items):
    assert parser.understand(text)["items"] == items


def test_demo_entries_are_written_oldest_first():
    times = [e["created_at"] for e in ledger.recent_entries(10)]
    assert times == sorted(times, reverse=True)


def test_names_across_scripts():
    assert ledger.name_key("रमेश") == ledger.name_key("Ramesh") == ledger.name_key("Ramessh")
    assert ledger.name_key("सुनीता") == ledger.name_key("Sunita")


# --- the conversation --------------------------------------------------------------------

def test_nothing_saved_until_yes():
    before = ledger.balance(ledger.find_customers("Ramesh")[0]["id"])
    r = say("Ramesh ko dhai sau ka udhaar")
    assert r["awaiting"] == "confirm" and "लिख दूँ" in r["reply"]
    assert ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == before
    r = say("haan")
    assert r["saved"]["balance"] == before + 250
    assert "250" in r["saved"]["receipt"]


def test_correction_changes_only_amount():
    say("Sunita ne 300 jama kiya")
    r = say("nahi, 400")
    assert r["draft"]["amount"] == 400 and r["draft"]["type"] == "jama"
    assert r["lang"] == "hi-IN"  # a short reply keeps the conversation language


@pytest.mark.shared_names
def test_ambiguous_name_asks_which():
    r = say("Rmesh ko 50 ka udhaar")
    assert r["awaiting"] == "which_customer"
    r = say("doodhwala")
    assert r["draft"]["name"] == "Ramesh doodhwala" and r["awaiting"] == "confirm"


@pytest.mark.shared_names
def test_exact_first_name_still_asks_which_when_shared():
    # "Ramesh" is both "Ramesh" and "Ramesh doodhwala": never pick one silently
    r = say("Ramesh ko 50 ka udhaar")
    assert r["awaiting"] == "which_customer" and "doodhwala" in r["reply"]
    assert say("pehla")["draft"]["name"] == "Ramesh"


@pytest.mark.shared_names
def test_full_name_does_not_ask():
    r = say("Ramesh doodhwala ko 50 ka udhaar")
    assert r["awaiting"] == "confirm" and r["draft"]["name"] == "Ramesh doodhwala"


def test_two_customers_with_the_same_name_are_told_apart():
    twin = ledger.add_customer("Sunita")
    ledger.add_entry(twin["id"], "udhaar", 90)
    r = say("Sunita ko 50 ka udhaar")
    assert r["awaiting"] == "which_customer" and "800" in r["reply"] and "90" in r["reply"]
    r = say("dusra")
    assert r["draft"]["customer_id"] == twin["id"]


def test_a_bare_known_name_starts_that_customers_entry():
    r = say("Ganesh")
    assert r["awaiting"] == "amount" and r["draft"]["name"] == "Ganesh"
    assert say("udhaar", "300")["draft"]["amount"] == 300


def test_a_bare_unknown_word_is_not_a_new_customer():
    assert say("hello")["awaiting"] is None and not (say("Mohan").get("draft") or {}).get("name")


def test_new_customer_keeps_amount_and_spells_big_amounts():
    r = say("Vijay ko udhaar")
    assert r["awaiting"] == "amount" and r["draft"]["new_customer"]   # unknown name: new customer, no question
    r = say("saat hazaar do sau")
    assert r["awaiting"] == "confirm" and "नया ग्राहक" in r["reply"] and "7 2 0 0" in r["reply"]
    r = say("haan")
    assert r.get("saved") and ledger.balance(ledger.find_customers("Vijay")[0]["id"]) == 7200


def test_stale_readback_is_never_saved_by_a_stray_yes():
    say("Ramesh ko dhai sau ka udhaar")
    say("kis kis ka paisa baaki hai")
    r = say("haan")
    assert not r.get("saved") and r["awaiting"] == "confirm"  # read back again first
    assert say("haan").get("saved")


def test_undo_asks_first():
    say("Ramesh ko 100 ka udhaar", "haan")
    r = say("pichli entry hatao")
    assert r["awaiting"] == "undo_confirm"
    r = say("haan")
    assert r["undone"]["amount"] == 100


def test_dues_and_reminders():
    r = say("kis kis ka paisa baaki hai")
    assert r["view"] == "dues" and r["dues"][0]["balance"] >= r["dues"][-1]["balance"]
    reminders = khata.reminders()
    assert {x["name"] for x in reminders} == {"Ramesh", "Sunita"}
    assert all(x["consent"] for x in reminders)


def test_marathi():
    r = say("रमेशला अडीचशे उधार")
    assert r["lang"] == "mr-IN" and "लिहू का" in r["reply"]


def test_cancel():
    say("Ramesh ko 100 ka udhaar")
    r = say("नहीं")
    assert r["draft"] is None and r["awaiting"] is None


def test_new_name_starts_a_fresh_entry():
    say("Mohan ko 2 packet chips, 40 rupaye udhaar", "haan")  # confirm new customer -> read-back pending
    r = say("Ramesh ko 100 ka udhaar")
    assert r["draft"]["name"] == "Ramesh" and r["draft"]["amount"] == 100 and not r["draft"].get("items")


def test_english_owner_gets_english():
    r = say("Give Priya credit of 120 rupees")
    assert r["lang"] == "en-IN"


@pytest.mark.shared_names
@pytest.mark.parametrize("answer,name", [("दूधवाला", "Ramesh doodhwala"), ("doodhwala", "Ramesh doodhwala"),
                                         ("pehla", "Ramesh"), ("dusra", "Ramesh doodhwala")])
def test_which_customer_answers(answer, name):
    say("Rmesh ko 50 ka udhaar")
    assert say(answer)["draft"]["name"] == name


@pytest.mark.parametrize("text,lang", [("आज किसको याद दिलाना है?", "hi-IN"), ("मुझे पैसे मिला", "hi-IN"),
                                       ("गणेशला तीनशे उधार दिले", "mr-IN"), ("रमेशला अडीचशे उधार", "mr-IN")])
def test_hindi_vs_marathi(text, lang):
    assert parser.script_language(text) == lang


# --- red-team regressions -----------------------------------------------------------------

def test_yes_with_a_change_corrects_instead_of_saving():
    say("Ramesh ko dhai sau ka udhaar")
    r = say("haan, 400 likho")
    assert not r.get("saved") and r["draft"]["amount"] == 400 and r["awaiting"] == "confirm"
    assert r["lang"] == "hi-IN"


def test_chatter_is_not_a_yes():
    say("Ramesh ko dhai sau ka udhaar")
    assert not say("ho gaya").get("saved")


def test_name_correction_keeps_amount():
    say("Ramesh ko 300 ka udhaar")
    r = say("nahi nahi, Suresh")
    assert r["draft"]["name"] == "Suresh" and r["draft"]["amount"] == 300


def test_similar_but_different_name_asks():
    r = say("Sunil ko 100 udhaar")
    assert r["awaiting"] == "which_customer" and "Sunita" in r["reply"] and "Sunil" in r["reply"]
    r = say("naya")
    assert r["draft"]["name"] == "Sunil" and r["draft"].get("new_customer")


def test_two_entries_in_one_breath_are_taken_one_at_a_time():
    r = say("Ramesh ko 200 udhaar aur Sunita ko 100 jama", sid="m1")
    assert "2 एंट्री" in r["reply"] and r["draft"]["name"] == "Ramesh" and r["draft"]["amount"] == 200
    assert r["awaiting"] == "confirm"
    r = say("haan", sid="m1")                       # saves Ramesh, then reads Sunita back
    assert r.get("saved") and r["saved"]["entry"]["amount"] == 200
    assert r["draft"]["name"] == "Sunita" and r["draft"]["amount"] == 100 and r["draft"]["type"] == "jama"
    assert "अगली" in r["reply"] and r["awaiting"] == "confirm"
    r = say("nahi", sid="m1")                       # cancelling the second leaves the first saved
    assert r["draft"] is None and "नहीं लिखा" in r["reply"]


def test_items_stay_with_their_own_entry_when_split():
    from app import parser as P
    assert P.split_entries("Ramesh ko 200 udhaar aata 5 kg aur Sunita ko 100 jama") == [
        "Ramesh ko 200 udhaar aata 5 kg", "Sunita ko 100 jama"]


@pytest.mark.parametrize("text,name,etype,amount", [
    ("Ramesh bhai ko 200 udhaar", "Ramesh", "udhaar", 200),
    ("Ramesh ji ne 200 de diye", "Ramesh", "jama", 200),
    ("Ramesh 200 udhaar", "Ramesh", "udhaar", 200),
    ("Ramesh ko 25 tarikh tak 300 udhaar", "Ramesh", "udhaar", 300),
    ("Sunita ne 800 mein se 300 diye", "Sunita", "jama", 300),
    ("Ramesh ka udhaar 300 kam karo", "Ramesh", "jama", 300),
    ("Ramesh ko 200 udhaar diye", "Ramesh", "udhaar", 200),
    ("सुरेशला दीड हजार उधार", "सुरेश", "udhaar", 1500),
    ("रमेशला साडेतीनशे उधार", "रमेश", "udhaar", 350),
    ("गणेशने पाचशे रुपये दिले", "गणेश", "jama", 500),
    ("Ramesh ko teen so udhaar", "Ramesh", "udhaar", 300),
])
def test_counter_phrasings(text, name, etype, amount):
    r = parser.understand(text)
    assert (r["customer_name"], r["entry_type"], r["amount_rupees"]) == (name, etype, amount)


def test_due_date_phrases():
    assert parser.parse_due("das din mein dega", FRI) == "2026-12-07"
    assert parser.parse_due("Sunday tak, Monday nahi", FRI) == "2026-11-29"


def test_switch_name_while_confirming_new_customer():
    say("Ramesh bhaiya ko 300 ka udhaar")  # bhaiya is dropped -> existing Ramesh, no new-customer question
    say("Vikram ko 300 ka udhaar")
    r = say("nahi nahi, Ganesh")
    assert r["draft"]["name"] == "Ganesh" and r["draft"]["amount"] == 300 and r["awaiting"] == "confirm"


def test_clean_name():
    from app.khata import clean_name
    assert clean_name("Ramesh bhai") == "Ramesh" and clean_name("Sunita ji") == "Sunita"


# --- English screen language ---------------------------------------------------------------

def test_english_mode_conversation():
    khata.prefer_language("en", "en-IN")
    r = say("Ramesh, 250 rupees credit, atta 5 kilo, pay by Monday", sid="en")
    assert r["lang"] == "en-IN" and r["draft"]["amount"] == 250 and "Shall I save it" in r["reply"]
    assert say("yes", sid="en")["saved"]["balance"] == 750


@pytest.mark.parametrize("text,intent,name", [("Who owes me money?", "dues_query", None),
                                              ("Who should I remind today?", "reminders", None),
                                              ("How much does Ramesh owe?", "customer_query", "Ramesh"),
                                              ("Give Priya 120 rupees credit", "entry", "Priya"),
                                              ("Sunita paid 400", "entry", "Sunita")])
def test_english_phrases(text, intent, name):
    r = parser.understand(text)
    assert r["intent"] == intent and r["customer_name"] == name


def test_screen_language_only_sets_the_start():
    khata.prefer_language("mix", "en-IN")
    assert say("रमेश को ढाई सौ का उधार", sid="mix")["lang"] == "hi-IN"  # speaking Hindi still gets Hindi


def test_stt_sends_bare_content_type(monkeypatch):
    """Chrome records 'audio/webm;codecs=opus'; Sarvam rejects the codecs suffix (seen live on 27 Nov)."""
    from app import speech
    sent = {}

    class FakeResp:
        def raise_for_status(self): pass
        def json(self): return {"transcript": "रमेश को 250 का उधार", "language_code": "hi-IN"}

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def post(self, url, headers=None, files=None, data=None):
            sent["type"] = files["file"][2]
            return FakeResp()

    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setattr(speech.httpx, "AsyncClient", FakeClient)
    asyncio.run(speech.transcribe(b"x" * 2000, "speech.webm", "audio/webm;codecs=opus"))
    assert sent["type"] == "audio/webm"


# --- period totals ---------------------------------------------------------------------

@pytest.mark.parametrize("text,period,focus", [
    ("How much money did I receive this month?", "month", "jama"),
    ("is mahine kitna jama hua", "month", "jama"),
    ("आज कितना पैसा मिला?", "today", "jama"),
    ("इस हफ्ते कितना उधार दिया", "week", "udhaar"),
    ("How much credit did I give today?", "today", "udhaar"),
    ("या महिन्यात किती पैसे मिळाले", "month", "jama"),
])
def test_summary_questions(text, period, focus):
    r = parser.understand(text)
    assert (r["intent"], r.get("period"), r["entry_type"]) == ("summary_query", period, focus)


def test_summary_answer_uses_ledger_numbers():
    say("Sunita ne 300 jama kiya", "haan", sid="s")
    r = say("is mahine kitna jama hua", sid="s")
    tot = ledger.totals("month")
    assert r["view"] == "summary" and str(tot["jama"]) in r["reply"].replace(",", "")


def test_dues_questions_are_not_summaries():
    assert parser.understand("kitna baaki hai")["intent"] == "dues_query"
    assert parser.understand("Total kitna udhaar hai")["intent"] == "dues_query"
    assert parser.understand("Ramesh ka kitna baaki hai")["intent"] == "customer_query"


@pytest.mark.parametrize("text", ["is mahine kitna jama hua", "aaj kitna paisa mila", "maine kitna udhaar diya"])
def test_roman_hinglish_is_hindi(text):
    assert parser.script_language(text) == "hi-IN"


def test_hindi_full_stop_from_speech_to_text():
    """Sarvam ends Hindi sentences with '।'. A spoken 'हाँ।' must still confirm (found while rehearsing the video)."""
    say("रमेश को ढाई सौ का उधार।")
    assert say("हाँ।").get("saved")
    say("सुनीता ने तीन सौ जमा किया।")
    assert say("नहीं, चार सौ।")["draft"]["amount"] == 400


def test_hindi_words_ending_in_ne_are_not_marathi_names():
    assert parser.understand("इस महीने कितना जमा हुआ?")["intent"] == "summary_query"


def test_ping_allows_the_github_pages_link():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/api/ping")
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert r.headers["access-control-allow-origin"] == "https://blop77.github.io"


def test_baad_mein_chuka_dega_means_udhaar():
    assert parser.entry_type("Mohan ko sau rupaye, baad mein chuka dega") == "udhaar"
    assert parser.entry_type("मोहन को सौ रुपये, बाद में चुका देगा") == "udhaar"


@pytest.mark.parametrize("fix", [
    "Hey, I made a mistake. Actually, I wanted to say 400.",
    "Sorry, I meant 400",
    "Oh wait, it should be 400",
])
def test_english_correction_changes_amount_not_customer(fix):
    say("Sunita ne teen sau jama kiya")
    out = say(fix)
    assert out["draft"]["name"] == "Sunita" and out["draft"]["amount"] == 400


def test_ai_cancel_with_a_new_amount_is_a_correction():
    rules = {"intent": "correct", "amount_rupees": 400, "customer_name": None, "entry_type": None,
             "items": None, "due_date": None, "item_fixes": []}
    ai = {"intent": "cancel", "amount_rupees": 400, "customer_name": None, "entry_type": None,
          "items": None, "due_date": None, "period": None, "language": "en-IN"}
    assert khata.merge(rules, ai)["intent"] == "correct"
    assert khata.merge({**rules, "intent": "entry"}, ai)["intent"] == "correct"
    ai_plain_no = {**ai, "amount_rupees": None}
    assert khata.merge({**rules, "intent": "cancel", "amount_rupees": None}, ai_plain_no)["intent"] == "cancel"


@pytest.mark.parametrize("text", ["दूधवाला को पचास का उधार", "सब्ज़ीवाला ने 200 जमा किया"])
def test_hindi_wala_words_are_not_marathi(text):
    assert parser.script_language(text) == "hi-IN"


def test_marathi_la_suffix_still_marathi():
    assert parser.script_language("रमेशला 250 उधार") == "mr-IN"


def test_ai_name_with_marathi_suffix_uses_the_rules_name():
    rules = {"intent": "entry", "amount_rupees": 250, "customer_name": "रमेश", "entry_type": "udhaar",
             "items": None, "due_date": None, "item_fixes": []}
    ai = {"intent": "entry", "amount_rupees": 250, "customer_name": "Rameshla", "entry_type": "udhaar",
          "items": None, "due_date": None, "period": None, "language": "mr-IN"}
    assert khata.merge(rules, ai)["customer_name"] == "रमेश"
    assert khata.merge(rules, {**ai, "customer_name": "रमेशला"})["customer_name"] == "रमेश"
    assert khata.merge(rules, {**ai, "customer_name": "Ramesh"})["customer_name"] == "Ramesh"
    # a real name that merely ends in "la" is left alone
    assert khata.merge({**rules, "customer_name": "Kama"}, {**ai, "customer_name": "Kamala"})["customer_name"] == "Kamala"


def test_name_and_amount_only_asks_credit_or_payment():
    out = say("Ramesh 200")
    assert out["awaiting"] == "type" and out["draft"]["amount"] == 200


def test_english_she_is_not_marathi():
    assert parser.script_language("Give Priya 120 credit, she'll pay Friday") == "en-IN"
    assert parser.script_language("Ramesh la don she udhaar") == "mr-IN"  # Roman Marathi "don she" = 200


def test_pichli_entry_hatao_is_hinglish():
    assert parser.script_language("pichli entry hatao") == "hi-IN"


def test_ai_unclear_does_not_drop_a_clear_name_and_amount():
    rules = {"intent": "entry", "amount_rupees": 200, "customer_name": "Ramesh", "entry_type": None,
             "items": None, "due_date": None, "item_fixes": []}
    ai = {"intent": "unclear", "amount_rupees": None, "customer_name": None, "entry_type": None,
          "items": None, "due_date": None, "period": None, "language": "hi-IN"}
    assert khata.merge(rules, ai)["intent"] == "entry"
    assert khata.merge({**rules, "intent": "unclear", "amount_rupees": None, "customer_name": None}, ai)["intent"] == "unclear"


# --- Kannada -----------------------------------------------------------------------------

@pytest.mark.parametrize("text,amount", [
    ("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರು ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", 250), ("ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ", 250), ("ಎರಡೂವರೆ ನೂರು ರೂಪಾಯಿ ಸಾಲ", 250),
    ("ಮುನ್ನೂರು ಕಟ್ಟಿದರು", 300), ("ನಾನೂರು ರೂಪಾಯಿ", 400), ("ಐನೂರು ಉದ್ರಿ", 500), ("ಒಂದು ಸಾವಿರ ಐನೂರು ಸಾಲ", 1500),
    ("ಎರಡೂವರೆ ಸಾವಿರ ಸಾಲ", 2500), ("ನೂರ ಐವತ್ತು ರೂಪಾಯಿ", 150), ("Rameshge innooru aivattu saala", 250),
])
def test_kannada_amounts(text, amount):
    assert parser.parse_amount(text) == amount


@pytest.mark.parametrize("text,etype", [
    ("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರು ಸಾಲ", "udhaar"), ("ಮೋಹನ್‌ಗೆ ನೂರು ರೂಪಾಯಿ ಉದ್ರಿ", "udhaar"),
    ("ಸುನೀತಾ ಮುನ್ನೂರು ಕಟ್ಟಿದರು", "jama"), ("ಸುನೀತಾ ಮುನ್ನೂರು ಕೊಟ್ಟರು", "jama"), ("ರಮೇಶ್‌ಗೆ ಮುನ್ನೂರು ಕೊಟ್ಟೆ", "udhaar"),
    ("ರಮೇಶ್ ಸಾಮಾನು ತಗೊಂಡರು ನೂರು ರೂಪಾಯಿ", "udhaar"),
])
def test_kannada_entry_type(text, etype):
    assert parser.entry_type(text) == etype


@pytest.mark.parametrize("text,name", [
    ("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರು ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", "ರಮೇಶ್"), ("ಸುನೀತಾಗೆ ನೂರು ಸಾಲ", "ಸುನೀತಾ"), ("ರಮೇಶನಿಗೆ ನೂರು ಸಾಲ", "ರಮೇಶ"),
    ("ಸುನೀತಾ ಮುನ್ನೂರು ಕಟ್ಟಿದರು", "ಸುನೀತಾ"), ("ಸುನೀತಾ ಅವರು ಮುನ್ನೂರು ಕಟ್ಟಿದರು", "ಸುನೀತಾ"), ("Rameshge innooru saala", "Ramesh"),
])
def test_kannada_names(text, name):
    assert parser.parse_name(text) == name


def test_kannada_names_match_existing_customers():
    assert [c["name"] for c in ledger.find_customers("ರಮೇಶ್")] == ["Ramesh"]
    assert [c["name"] for c in ledger.find_customers("ಸುನೀತಾ")] == ["Sunita"]


def test_kannada_language_detection_and_yes_no():
    assert parser.script_language("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರು ಸಾಲ") == "kn-IN"
    assert parser.script_language("Rameshge innooru saala") == "kn-IN"
    assert parser.script_language("Ramesh la don she udhaar") == "mr-IN"
    assert parser.is_yes("ಹೌದು") and parser.is_yes("ಸರಿ") and parser.is_yes("houdu")
    assert parser.is_no("ಇಲ್ಲ") and not parser.is_yes("ಇಲ್ಲ")


def test_kannada_conversation_save_and_correct():
    out = say("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರು ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", sid="kn1")
    assert out["draft"]["name"] == "Ramesh" and out["draft"]["amount"] == 250 and out["awaiting"] == "confirm"
    assert "ಬರೆಯಲಾ" in out["reply"] and "250" in out["reply"]
    out = say("ಇಲ್ಲ, ಮುನ್ನೂರು", sid="kn1")
    assert out["draft"]["amount"] == 300 and "ಬರೆಯಲಾ" in out["reply"]
    out = say("ಹೌದು", sid="kn1")
    assert out["draft"] is None and "ಬರೆದೆ" in out["reply"]
    assert ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == 800


def test_kannada_payment_and_questions():
    out = say("ಸುನೀತಾ ಮುನ್ನೂರು ಕಟ್ಟಿದರು", sid="kn2")
    assert out["draft"]["type"] == "jama" and out["draft"]["name"] == "Sunita"
    assert "ಜಮಾ" in out["reply"]
    out = say("ಯಾರ್ಯಾರು ಬಾಕಿ ಇದ್ದಾರೆ?", sid="kn3")
    assert "ಬಾಕಿ" in out["reply"] and "Ramesh" in out["reply"]
    assert parser.understand("ಈ ತಿಂಗಳು ಎಷ್ಟು ಜಮಾ ಆಯಿತು?")["intent"] == "summary_query"
    assert parser.understand("ಈ ತಿಂಗಳು ಎಷ್ಟು ಜಮಾ ಆಯಿತು?")["period"] == "month"
    assert parser.understand("ಇವತ್ತು ಯಾರಿಗೆ ನೆನಪಿಸಬೇಕು?")["intent"] == "reminders"
    assert parser.understand("ಹಿಂದಿನ ಎಂಟ್ರಿ ತೆಗೆ")["intent"] == "undo"


def test_kannada_due_date():
    monday = parser.parse_due("ರಮೇಶ್‌ಗೆ ನೂರು ಸಾಲ, ಸೋಮವಾರ ಕೊಡ್ತಾರೆ", today=date(2026, 12, 12))
    assert monday == "2026-12-14"


def test_kannada_screen_hints_kannada_speech(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main, speech
    seen = {}
    async def fake(audio, filename, content_type, language_code="unknown"):
        seen["hint"] = language_code
        return {"transcript": "ರಮೇಶ್‌ಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", "language_code": "kn-IN"}
    monkeypatch.setattr(speech, "transcribe", fake)
    client = TestClient(main.app)
    r = client.post("/api/khata/turn", data={"session": "kn-ui", "ui_lang": "kn-IN"},
                    files={"audio": ("a.webm", b"x" * 4000, "audio/webm")}).json()
    assert seen["hint"] == "kn-IN" and "ಬರೆಯಲಾ" in r["reply"]
    client.post("/api/khata/turn", data={"session": "hi-ui", "ui_lang": "hi-IN"},
                files={"audio": ("a.webm", b"x" * 4000, "audio/webm")})
    assert seen["hint"] == "unknown"


def test_fresh_kannada_screen_session_replies_in_kannada():
    khata.prefer_language("kn-fresh", "kn-IN")
    out = asyncio.run(khata.handle("kn-fresh", "xyz"))
    assert "ಅರ್ಥ ಆಗಲಿಲ್ಲ" in out["reply"]


@pytest.mark.parametrize("heard", ["ರಮೇಶ್ಗೆ 250 ರೂಪಾಯಿ ಸಾಲಾ.", "ಮೋಹಾಂಗೆ 100 ರೂಪಾಯಿ ಉಡ್ರಿ.", "ರಮೇಶ್ಗೆ 250 ರೂಪಾಯಿ ಸಾಲ."])
def test_kannada_speech_to_text_spelling_variants(heard):
    # what Sarvam actually wrote for a non-native speaker reading the Roman line
    assert parser.entry_type(heard) == "udhaar" and parser.parse_amount(heard) in (100, 250)


# --- "How it decided" trace ----------------------------------------------------------------

def test_trace_without_ai_shows_the_rule_reading():
    out = say("Ramesh ko dhai sau ka udhaar", sid="tr1")
    t = out["trace"]
    assert t["ai"] is None and t["rules"]["amount_rupees"] == 250 and t["rules"]["entry_type"] == "udhaar"
    assert t["used"]["amount_rupees"] == 250 and t["differ"] == [] and not t["asked_amount"]


def test_trace_shows_when_rules_and_ai_disagree(monkeypatch):
    async def fake(sess, text):
        rules = parser.understand(text, has_draft=bool(sess.get("draft")))
        ai = {"intent": "entry", "customer_name": "Ramesh", "entry_type": "udhaar", "amount_rupees": 60,
              "items": None, "due_date": None, "period": None, "language": "hi-IN"}
        return rules, ai
    monkeypatch.setattr(khata, "understand", fake)
    out = say("Ramesh ko saat rupaye udhaar", sid="tr2")
    t = out["trace"]
    assert t["rules"]["amount_rupees"] == 7 and t["ai"]["amount_rupees"] == 60
    assert t["differ"] == ["amount"] and t["asked_amount"] and out["awaiting"] == "amount_check"


def test_trace_agrees_across_scripts(monkeypatch):
    async def fake(sess, text):
        rules = parser.understand(text)
        ai = {"intent": "entry", "customer_name": "Ramesh", "entry_type": "udhaar", "amount_rupees": 250,
              "items": None, "due_date": None, "period": None, "language": "kn-IN"}
        return rules, ai
    monkeypatch.setattr(khata, "understand", fake)
    t = say("ರಮೇಶ್‌ಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", sid="tr3")["trace"]
    assert t["differ"] == [] and t["rules"]["customer_name"] == "ರಮೇಶ್" and t["ai"]["customer_name"] == "Ramesh"


# --- customer's own balance page (QR at the counter) -----------------------------------------

def test_share_link_is_private_and_stable():
    ramesh = ledger.find_customers("Ramesh")[0]
    sunita = ledger.find_customers("Sunita")[0]
    t1, t2 = ledger.share_token(ramesh["id"]), ledger.share_token(ramesh["id"])
    assert t1 == t2 and len(t1) >= 16 and t1 != ledger.share_token(sunita["id"])
    assert ledger.share_token(999999) is None


def test_customer_view_shows_only_their_own_entries_and_no_private_fields():
    ramesh = ledger.find_customers("Ramesh")[0]
    view = ledger.customer_view(ledger.share_token(ramesh["id"]))
    assert view["name"] == "Ramesh" and view["balance"] == 500 and len(view["entries"]) == 1
    assert "phone" not in view and all("heard" not in e for e in view["entries"])
    assert ledger.customer_view("not-a-real-token") is None


def test_customer_page_and_qr_endpoints():
    from fastapi.testclient import TestClient
    from app import main
    client = TestClient(main.app)
    cid = ledger.find_customers("Sunita")[0]["id"]
    token = client.get(f"/api/khata/customer/{cid}/share").json()["token"]
    page = client.get(f"/api/khata/c/{token}").json()
    assert page["name"] == "Sunita" and page["balance"] == 800 and page["shop"]
    assert client.get("/api/khata/c/nope").status_code == 404
    qr = client.get(f"/api/khata/customer/{cid}/qr.png", headers={"x-forwarded-proto": "https"})
    assert qr.status_code == 200 and qr.content[:8] == b"\x89PNG\r\n\x1a\n" and qr.headers["content-type"] == "image/png"
    assert client.get("/c.html").status_code == 200


def test_reset_clears_old_share_links():
    cid = ledger.find_customers("Ramesh")[0]["id"]
    old = ledger.share_token(cid)
    ledger.reset_demo()
    assert ledger.customer_view(old) is None


# --- other Indian languages: match the right customer, reply in a language the owner reads -------

@pytest.mark.parametrize("name", ["রমেশ", "રમેશ", "ரமேஷ்", "రమేష్", "രമേഷ്", "ਰਮੇਸ਼"])
def test_names_in_other_scripts_match_ramesh(name):
    assert ledger.name_key(name) == ledger.name_key("Ramesh")


@pytest.mark.parametrize("spoken,bare", [
    ("রমেশকে", "রমেশ"), ("রমেশের", "রমেশ"), ("રમેશને", "રમેશ"), ("ரமேஷுக்கு", "ரமேஷ"), ("சுனிதாவுக்கு", "சுனிதா"),
    ("రమేష్‌కి", "రమేష్"), ("సునీతకు", "సునీత"), ("രമേഷിന്", "രമേഷ"), ("സുനിതയ്ക്ക്", "സുനിത"), ("Ramesh", "Ramesh"),
])
def test_case_endings_are_stripped_from_names(spoken, bare):
    assert parser.strip_case(spoken) == bare


@pytest.mark.parametrize("code,reply", [("ta-IN", "en-IN"), ("te-IN", "en-IN"), ("ml-IN", "en-IN"), ("bn-IN", "hi-IN"),
                                        ("gu-IN", "hi-IN"), ("pa-IN", "hi-IN"), ("kn-IN", "kn-IN"), (None, "hi-IN")])
def test_reply_language_for_languages_without_templates(code, reply):
    assert khata.lang_of(code) == reply


@pytest.mark.parametrize("text,code,name,lang_word", [
    ("রমেশকে দুশো টাকা ধার", "bn-IN", "রমেশকে", "उधार"),
    ("ரமேஷுக்கு இருநூறு ரூபாய் கடன்", "ta-IN", "ரமேஷுக்கு", "credit"),
    ("રમેશને બસો રૂપિયા ઉધાર", "gu-IN", "રમેશ", "उधार"),
])
def test_other_language_entry_goes_to_the_existing_customer(monkeypatch, text, code, name, lang_word):
    async def fake(sess, t):
        rules = parser.understand(t)
        ai = {"intent": "entry", "customer_name": name, "entry_type": "udhaar", "amount_rupees": 200,
              "items": None, "due_date": None, "period": None, "language": code}
        return rules, ai
    monkeypatch.setattr(khata, "understand", fake)
    out = asyncio.run(khata.handle("ol-" + code, text, code))
    assert out["draft"]["name"] == "Ramesh" and out["draft"]["amount"] == 200 and out["awaiting"] == "confirm"
    assert lang_word in out["reply"]


def test_typed_text_in_other_scripts_is_detected():
    assert parser.script_language("রমেশকে দুশো টাকা ধার") == "bn-IN"
    assert parser.script_language("ரமேஷுக்கு இருநூறு ரூபாய்") == "ta-IN"
    assert parser.script_language("రమేష్‌కి రెండు వందలు") == "te-IN"


def test_times_are_indian_time_with_offset():
    from app import clock
    ramesh = ledger.find_customers("Ramesh")[0]
    entry = ledger.add_entry(ramesh["id"], "udhaar", 10, None, None, "test")
    assert entry["created_at"].endswith("+05:30")
    assert clock.now().utcoffset().total_seconds() == 5.5 * 3600
    assert clock.today() == clock.now().date()


def test_tamil_joining_vowel_still_finds_the_customer():
    # what the live AI returned for "ரமேஷுக்கு": the -kku ending cut, the joining "u" kept
    assert [c["name"] for c in ledger.find_customers("ரமேஷு")] == ["Ramesh"]
    ramu = ledger.add_customer("Ramu")
    assert [c["name"] for c in ledger.find_customers("ராமு")] == ["Ramu"]  # a real name ending in "u" still wins


def test_tamil_name_with_joining_vowel_goes_straight_to_ramesh(monkeypatch):
    async def fake(sess, t):
        ai = {"intent": "entry", "customer_name": "ரமேஷு", "entry_type": "udhaar", "amount_rupees": 200,
              "items": None, "due_date": None, "period": None, "language": "ta-IN"}
        return parser.understand(t), ai
    monkeypatch.setattr(khata, "understand", fake)
    out = asyncio.run(khata.handle("ta-live", "ரமேஷுக்கு 200 ரூபாய் கடன்.", "ta-IN"))
    assert out["draft"]["name"] == "Ramesh" and out["awaiting"] == "confirm" and "credit" in out["reply"]


# --- duplicate-entry guard and unusual-amount alert -----------------------------------------

def test_same_entry_twice_warns_but_owner_still_decides():
    say("Ramesh ko dhai sau ka udhaar", "haan", sid="dup1")
    out = say("Ramesh ko dhai sau ka udhaar", sid="dup2")
    assert out["warnings"] == ["duplicate"] and "पहले लिखा" in out["reply"] and out["reply"].endswith("लिख दूँ?")
    say("haan", sid="dup2")  # the owner heard the warning and said yes: it is saved again
    assert ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == 1000


def test_different_amount_is_not_a_duplicate():
    say("Ramesh ko dhai sau ka udhaar", "haan", sid="dup3")
    out = say("Ramesh ko teen sau ka udhaar", sid="dup4")
    assert out.get("warnings", []) == []


def test_much_bigger_credit_than_usual_is_flagged():
    out = say("Ramesh ko 25000 ka udhaar", sid="big1")          # Ramesh has only ever taken up to 500
    assert out["warnings"] == ["unusual_amount"] and "आम से" in out["reply"] and "2 5 0 0 0" in out["reply"]
    assert say("Ramesh ko 600 ka udhaar", sid="big2").get("warnings", []) == []


def test_payment_far_above_the_balance_is_flagged():
    out = say("Sunita ne 8000 jama kiya", sid="big3")           # Sunita owes 800: 8000 is likely a misheard 800
    assert out["warnings"] == ["unusual_amount"] and "800" in out["reply"]
    assert say("Sunita ne 800 jama kiya", sid="big4").get("warnings", []) == []


def test_warnings_in_english_and_new_customers_are_not_flagged():
    out = say("Ramesh 25000 credit", sid="big5")
    assert "bigger than usual" in out["reply"]
    assert say("Mohan ko 5000 udhaar", "haan", sid="big6").get("warnings", []) == []


# --- quick save: one sentence for routine entries, "galat" to undo ---------------------------

def _ai_agrees(monkeypatch, **override):
    """A stand-in AI that reads exactly what the rules read (both readers agree), unless told otherwise."""
    async def fake(sess, text):
        rules = parser.understand(text, has_draft=bool(sess.get("draft")))
        ai = {"intent": rules["intent"], "customer_name": rules.get("customer_name"), "entry_type": rules.get("entry_type"),
              "amount_rupees": rules.get("amount_rupees"), "items": None, "due_date": None, "period": None,
              "language": "hi-IN", **override}
        return rules, ai
    monkeypatch.setattr(khata, "understand", fake)
    # Quick save is off by default; these tests are about what happens once the owner turns it on.
    monkeypatch.setattr(khata, "QUICK_DEFAULT", True)


def test_small_amounts_quick_save_by_default_big_ones_ask(monkeypatch):
    async def fake(sess, text):
        rules = parser.understand(text, has_draft=bool(sess.get("draft")))
        return rules, {"intent": rules["intent"], "customer_name": rules.get("customer_name"), "entry_type": rules.get("entry_type"),
                       "amount_rupees": rules.get("amount_rupees"), "items": None, "due_date": None, "period": None, "language": "hi-IN"}
    monkeypatch.setattr(khata, "understand", fake)
    out = say("Ramesh ko dhai sau ka udhaar", sid="q-default")
    assert out.get("saved") and out.get("quick")                       # small: saved at once, said back aloud
    out = say("galat", sid="q-default")
    assert out.get("undone")                                           # "galat" takes it back
    out = say("Ramesh ko teen hazaar ka udhaar", sid="q-default")
    assert not out.get("saved") and out["awaiting"] == "confirm"       # big: waits for a yes


def test_late_wrong_offers_to_undo_the_last_entry(monkeypatch):
    say("Ramesh ko dhai sau ka udhaar", sid="late")
    say("haan", sid="late")
    say("kis kis ka baaki hai", sid="late")
    out = say("wrong", sid="late")
    assert out["awaiting"] == "undo_confirm"


def test_routine_entry_saves_in_one_sentence(monkeypatch):
    _ai_agrees(monkeypatch)
    out = say("Ramesh ko dhai sau ka udhaar", sid="q1")
    assert out.get("saved") and out.get("quick") and out["awaiting"] is None
    assert "लिख दिया" in out["reply"] and "250" in out["reply"] and "ग़लत" in out["reply"]
    assert ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == 750


def test_galat_right_after_a_quick_save_removes_it(monkeypatch):
    _ai_agrees(monkeypatch)
    say("Ramesh ko dhai sau ka udhaar", sid="q2")
    out = say("galat", sid="q2")
    assert "हटा दिया" in out["reply"] and ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == 500


def test_correction_right_after_a_quick_save_reopens_the_entry(monkeypatch):
    _ai_agrees(monkeypatch)
    say("Ramesh ko dhai sau ka udhaar", sid="q3")
    out = say("nahi, teen sau", sid="q3")
    assert ledger.balance(ledger.find_customers("Ramesh")[0]["id"]) == 500   # the 250 was taken back
    assert out["draft"]["amount"] == 300 and out["awaiting"] == "confirm"    # and 300 waits for a yes


def test_quick_save_still_asks_when_anything_is_risky(monkeypatch):
    _ai_agrees(monkeypatch)
    assert say("Ramesh ko 2500 ka udhaar", sid="q4")["awaiting"] == "confirm"            # big amount
    say("nahi", sid="q4")
    _ai_agrees(monkeypatch, amount_rupees=350)
    assert say("Ramesh ko dhai sau ka udhaar", sid="q5")["awaiting"] == "amount_check"  # readers disagree
    _ai_agrees(monkeypatch)
    khata.set_quick("q6", False)
    assert say("Ramesh ko dhai sau ka udhaar", sid="q6")["awaiting"] == "confirm"       # owner turned it off


def test_no_quick_save_without_the_ai_cross_check():
    assert say("Ramesh ko dhai sau ka udhaar", sid="q7")["awaiting"] == "confirm"


def test_fresh_demo_data_does_not_look_like_a_duplicate():
    # the example chip "Sunita ne 400 jama kiya" right after a reset must not say "already written a minute ago"
    ledger.reset_demo()
    assert say("Sunita ne 400 jama kiya", sid="fresh").get("warnings", []) == []


# --- unknown name = new customer, no question; similar name = still ask ----------------------

def test_unknown_name_becomes_a_new_customer_without_asking():
    out = say("Mohan ko sau rupaye udhaar", sid="nc1")             # no AI: still one yes, but no "new customer?" question
    assert out["awaiting"] == "confirm" and out["draft"]["new_customer"] and "नया ग्राहक" in out["reply"]
    out = say("haan", sid="nc1")
    assert out.get("saved") and ledger.balance(ledger.find_customers("Mohan")[0]["id"]) == 100


def test_unknown_name_quick_saves_in_one_sentence(monkeypatch):
    _ai_agrees(monkeypatch)
    out = say("Mohan ko sau rupaye udhaar", sid="nc2")
    assert out.get("saved") and out.get("quick") and "नया ग्राहक" in out["reply"]
    assert ledger.balance(ledger.find_customers("Mohan")[0]["id"]) == 100


def test_galat_after_a_quick_new_customer_removes_the_customer_too(monkeypatch):
    _ai_agrees(monkeypatch)
    say("Mohan ko sau rupaye udhaar", sid="nc3")
    say("galat", sid="nc3")
    assert ledger.find_customers("Mohan") == []                     # no junk customer left behind


def test_similar_name_still_asks():
    out = say("Sunil ne 300 jama kiya", sid="nc4")                  # Sunil sounds like Sunita
    assert out["awaiting"] == "which_customer" and "Sunita" in out["reply"]
    out = say("Rmesh ko 50 ka udhaar", sid="nc5")                   # two Rameshes
    assert out["awaiting"] == "which_customer"


# --- itemized entries: each item on its own line, with an automatic total ----------------------

def test_items_with_their_own_prices_are_listed_and_totalled():
    u = parser.understand("Ramesh ko aata 5 kilo saath rupaye, cheeni 2 kilo assi rupaye, aur ek Maggi baarah rupaye")
    assert u["amount_rupees"] == 152 and u["customer_name"] == "Ramesh"
    assert [(l["item"], l["price"]) for l in u["lines"]] == [("aata", 60), ("cheeni", 80), ("maggi", 12)]
    assert u["lines"][0]["qty"] == "5 kilo" and u["lines"][1]["qty"] == "2 kilo"


def test_itemized_entry_in_devanagari():
    u = parser.understand("रमेश को आटा 5 किलो 60 रुपये, चीनी 2 किलो 80 रुपये")
    assert u["amount_rupees"] == 140 and [l["price"] for l in u["lines"]] == [60, 80]


def test_a_single_item_entry_is_unchanged():
    u = parser.understand("Ramesh ko aata 5 kilo, 60 rupaye udhaar")
    assert u["amount_rupees"] == 60 and not u.get("lines")
    assert parser.understand("800 mein se 300 diye")["amount_rupees"] == 300


def test_itemized_read_back_and_save():
    out = say("Ramesh ko aata 5 kilo saath rupaye, cheeni 2 kilo assi rupaye udhaar", sid="li1")
    assert out["draft"]["amount"] == 140 and len(out["draft"]["lines"]) == 2
    assert "140" in out["reply"] and "aata 60" in out["reply"] and "cheeni 80" in out["reply"]
    out = say("haan", sid="li1")
    assert out["saved"]["entry"]["amount"] == 140 and "cheeni" in out["saved"]["entry"]["items"]


def test_itemized_entry_can_quick_save_when_both_readers_agree(monkeypatch):
    _ai_agrees(monkeypatch)
    out = say("Ramesh ko aata saath rupaye, cheeni assi rupaye udhaar", sid="li2")
    assert out.get("quick") and out["saved"]["entry"]["amount"] == 140


# --- the screen language decides the reply language ---------------------------------------------

def test_english_screen_replies_in_english_even_to_hindi():
    khata.lock_language("lk1", "en-IN")
    out = say("रमेश को ढाई सौ का उधार", sid="lk1")
    assert "credit of 250 rupees" in out["reply"] and "Shall I save it?" in out["reply"]


def test_kannada_screen_replies_in_kannada_even_to_hinglish():
    khata.lock_language("lk2", "kn-IN")
    out = say("Sunita ne teen sau jama kiya", sid="lk2")
    assert "ಬರೆಯಲಾ" in out["reply"] and "ಜಮಾ" in out["reply"]


def test_hindi_screen_replies_in_hindi_even_to_english():
    khata.lock_language("lk3", "hi-IN")
    out = say("Ramesh paid 300", sid="lk3")
    assert "लिख दूँ" in out["reply"]


def test_api_locks_replies_to_the_screen_language():
    from fastapi.testclient import TestClient
    from app import main
    r = TestClient(main.app).post("/api/khata/turn", data={"session": "lk-api", "text": "रमेश को ढाई सौ का उधार",
                                                           "ui_lang": "en-IN"}).json()
    assert "credit of 250 rupees" in r["reply"] and r["lang"] == "en-IN"


def test_quick_save_reply_says_the_items(monkeypatch):
    _ai_agrees(monkeypatch)
    out = say("Ramesh ko aata saath rupaye, cheeni assi rupaye udhaar", sid="qi1")
    assert out.get("quick") and "(aata 60, cheeni 80)" in out["reply"]
    out = say("Sunita ko 2 packet chips, 40 rupaye udhaar", sid="qi2")     # one item: named, no prices to list
    assert out.get("quick") and "(chips 2 packet)" in out["reply"]
    out = say("Ganesh ko 100 rupaye udhaar", sid="qi3")                     # no items: nothing extra
    assert out.get("quick") and "(" not in out["reply"].split("ग़लत")[0]


def test_other_front_ends_can_call_the_api():
    # e.g. a second front end built on Emergent calls this same backend from its own domain
    from fastapi.testclient import TestClient
    from app import main
    client = TestClient(main.app)
    origin = "https://khata-dost.preview.emergentagent.com"
    pre = client.options("/api/khata/turn", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    assert pre.status_code == 200 and pre.headers.get("access-control-allow-origin") in ("*", origin)
    r = client.get("/api/khata/ledger", headers={"Origin": origin})
    assert r.headers.get("access-control-allow-origin") in ("*", origin)


# --- self-corrections said in one breath --------------------------------------------------------

@pytest.mark.parametrize("text, name, amount, has_item, lacks_item", [
    ("रमेश को आटा 60 रुपये, अरे नहीं आटा नहीं, चावल 90 रुपये उधार", "रमेश", 90, "chawal", "aata"),
    ("Ramesh ko 200 rupaye udhaar, nahi 300", "Ramesh", 300, None, None),
    ("Ramesh ko 200 nahi 300 rupaye udhaar", "Ramesh", 300, None, None),
    ("Ramesh ko do sau, nahi nahi, teen sau udhaar", "Ramesh", 300, None, None),
    ("Ramesh ko aata 60 rupaye, cheeni 80 rupaye, cheeni hata do, udhaar", "Ramesh", 60, "aata", "cheeni"),
    ("Ganesh ko 150 udhaar, ruko, Ganesh nahi Ramesh ko", "Ramesh", 150, None, "rusk"),
    ("Ramesh ko do kilo aata udhaar, nahi nahi aata cancel karo, uski jagah ek kilo cheeni pachaas rupaye", "Ramesh", 50, "cheeni", "aata"),
])
def test_self_corrections_keep_only_the_final_version(text, name, amount, has_item, lacks_item):
    u = parser.understand(text)
    assert u["intent"] == "entry" and u["self_corrected"]
    assert u["customer_name"] == name and u["amount_rupees"] == amount and u["entry_type"] == "udhaar"
    if has_item:
        assert has_item in (u["items"] or "")
    if lacks_item:
        assert lacks_item not in (u["items"] or "")


@pytest.mark.parametrize("text", ["Ramesh ko 250 udhaar", "Sunita ne 400 jama kiya", "Ramesh ko aata 60 rupaye, cheeni 80 rupaye udhaar",
                                  "Ramesh ne paise nahi diye, 250 udhaar likho"])
def test_plain_sentences_are_not_marked_corrected(text):
    assert not parser.understand(text).get("self_corrected")


def test_no_with_a_new_amount_still_corrects_the_open_draft():
    assert parser.understand("nahi, 300", has_draft=True)["intent"] == "correct"
    assert parser.understand("nahi nahi", has_draft=True)["intent"] == "cancel"


def test_a_self_corrected_sentence_is_always_read_back_never_quick_saved(monkeypatch):
    _ai_agrees(monkeypatch)
    out = say("Ramesh ko 200 rupaye udhaar, nahi 300", sid="sc-quick")
    assert not out.get("quick") and out["awaiting"] == "confirm" and "300" in out["reply"]


def test_ledger_carries_todays_totals_for_the_day_summary_card():
    from fastapi.testclient import TestClient
    from app import main
    ledger.reset_demo()
    c = TestClient(main.app)
    before = c.get("/api/khata/ledger").json()["today"]
    assert set(before) >= {"jama", "jama_count", "udhaar", "udhaar_count"}
    say("Sunita ko 120 udhaar", sid="today1"); say("haan", sid="today1")
    after = c.get("/api/khata/ledger").json()["today"]
    assert after["udhaar"] == before["udhaar"] + 120 and after["udhaar_count"] == before["udhaar_count"] + 1


# --- owner key and per-visitor rate limit ------------------------------------------------------

def test_owner_key_locks_the_owner_side_but_not_customer_pages(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    token = c.get("/api/khata/customer/1/share").json()["token"]   # open while OWNER_KEY is unset
    monkeypatch.setenv("OWNER_KEY", "s3cret")
    assert c.get("/api/config").json()["locked"] is True
    for path in ("/api/khata/ledger", "/api/khata/customer/1", "/api/khata/customer/1/share", "/api/khata/customer/1/qr.png"):
        assert c.get(path).status_code == 401, path
        assert c.get(path + "?key=wrong").status_code == 401, path
    assert c.post("/api/khata/turn", data={"session": "k1", "text": "Ramesh ko 50 udhaar"}).status_code == 401
    assert c.post("/api/khata/customer/1", data={"phone": "9999999999"}).status_code == 401
    assert c.get("/api/khata/ledger?key=s3cret").status_code == 200
    assert c.get("/api/khata/ledger", headers={"X-Owner-Key": "s3cret"}).status_code == 200
    assert c.get(f"/api/khata/c/{token}").status_code == 200       # the customer's own page needs no key


def test_rate_limit_counts_each_visitor_behind_a_proxy():
    from starlette.requests import Request
    from app.main import _visitor_ip
    def req(client, xff=None):
        headers = [(b"x-forwarded-for", xff.encode())] if xff else []
        return Request({"type": "http", "client": (client, 1234), "headers": headers})
    assert _visitor_ip(req("10.1.2.3", "1.1.1.1, 203.0.113.9")) == "203.0.113.9"   # the proxy's own entry, not a spoofed one
    assert _visitor_ip(req("10.1.2.3", "198.51.100.7")) != _visitor_ip(req("10.1.2.3", "203.0.113.9"))
    assert _visitor_ip(req("8.8.4.4", "1.1.1.1")) == "8.8.4.4"          # no proxy: ignore the header


def test_home_is_say_khata_and_classic_stays():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/say/"
    page = c.get("/say/")
    assert page.status_code == 200 and "app.js" in page.text
    assert "Say Khata" in c.get("/say/app.js").text
    assert c.get("/classic").status_code == 200 and "khata.js" in c.get("/classic").text
    assert c.get("/c.html").status_code == 200


def test_priced_item_list_total_comes_from_the_prices_not_the_model(monkeypatch):
    async def fake(sess, text):
        rules = parser.understand(text, has_draft=bool(sess.get("draft")))
        return rules, {"intent": "entry", "customer_name": "Sunita", "entry_type": "udhaar", "amount_rupees": 95,
                       "items": None, "due_date": None, "period": None, "language": "hi-IN"}
    monkeypatch.setattr(khata, "understand", fake)
    out = say("Sunita ko aata 5 kilo saath rupaye, cheeni 2 kilo assi rupaye", sid="lines1")
    assert out["awaiting"] != "amount_check" and out["draft"]["amount"] == 140


def test_a_bare_name_starts_an_entry_even_if_the_model_reads_an_account_query(monkeypatch):
    async def fake(sess, text):
        rules = parser.understand(text, has_draft=bool(sess.get("draft")))
        ai = {"intent": "customer_query", "customer_name": "Ganesh", "entry_type": None, "amount_rupees": None,
              "items": None, "due_date": None, "period": None, "language": "hi-IN"}
        return rules, (ai if text == "Ganesh" else None)
    monkeypatch.setattr(khata, "understand", fake)
    out = say("Ganesh", sid="bare1")
    assert out["awaiting"] == "amount" and out["draft"]["name"] == "Ganesh"


def test_a_plain_no_with_nothing_pending_does_not_offer_to_delete():
    say("kis kis ka baaki hai", sid="plainno")
    assert say("nahi", sid="plainno")["awaiting"] != "undo_confirm"
    assert say("galat", sid="plainno")["awaiting"] == "undo_confirm"


def test_entries_said_together_each_wait_for_their_own_yes(monkeypatch):
    _ai_agrees(monkeypatch)  # quick save would otherwise save a routine entry at once
    out = say("Ganesh ko 100 udhaar aur Sunita ko 200 udhaar", sid="two")
    assert out["awaiting"] == "confirm" and not out.get("saved")
    out = say("nahi", sid="two")  # cancelling the first must not save the next one on its own
    assert out["awaiting"] == "confirm" and not out.get("saved") and out["draft"]["name"] == "Sunita"
    say("nahi", sid="two")
    assert ledger.balance(ledger.find_customers("Sunita")[0]["id"]) == 800


# --- the same name twice --------------------------------------------------------------------

def _twins():
    a = ledger.add_customer("Ramesh Kumar"); ledger.add_entry(a["id"], "udhaar", 400)
    b = ledger.add_customer("Ramesh Kumar"); ledger.add_entry(b["id"], "udhaar", 90)
    return a, b


@pytest.mark.shared_names
def test_nickname_split_by_speech_to_text_is_joined_again():
    # Speech-to-text writes "दूधवाले" as "दूध वाले": that must not become a customer called "वाले"
    out = say("रमेश दूध वाले को 50 का उधार", sid="split")
    assert out["draft"]["name"] == "Ramesh doodhwala" and not out["draft"].get("new_customer")
    assert parser.join_wala("नब्बे वाले") == "नब्बे वाले"  # "the one owing 90" stays apart


def test_same_full_name_is_told_apart_by_what_they_owe():
    a, b = _twins()
    out = say("Ramesh Kumar ko 100 udhaar", sid="tw1")
    assert out["awaiting"] == "which_customer" and "400" in out["reply"] and "90" in out["reply"]
    assert [o["label"] for o in out["options"]][1].endswith("90 रुपये")
    out = say("नब्बे वाले", sid="tw1")
    assert out["draft"]["customer_id"] == b["id"]


@pytest.mark.parametrize("answer,which", [("pehla", 0), ("dusra", 1)])
def test_same_full_name_buttons_answer_by_position(answer, which):
    twins = _twins()
    say("Ramesh Kumar ko 100 udhaar", sid="tw2")
    assert say(answer, sid="tw2")["draft"]["customer_id"] == twins[which]["id"]


def test_balance_question_reads_both_customers_with_the_same_name():
    _twins()
    out = say("Ramesh Kumar ka kitna baaki hai", sid="tw3")
    assert "2 Ramesh Kumar" in out["reply"] and "400" in out["reply"] and "90" in out["reply"]


def test_naya_grahak_adds_a_second_person_with_a_taken_name():
    before = len(ledger.customers_with_balance())
    out = say("naya grahak Sunita ko 100 udhaar", sid="nn")
    assert out["draft"]["new_customer"] and out["draft"]["name"] == "Sunita" and out["awaiting"] == "confirm"
    assert say("haan", sid="nn").get("saved")
    assert len(ledger.customers_with_balance()) == before + 1
    out = say("Sunita ko 50 udhaar", sid="nn2")
    assert out["awaiting"] == "which_customer" and len(out["options"]) == 2


# --- reminders by voice -------------------------------------------------------------------

@pytest.fixture
def window_open(monkeypatch):
    monkeypatch.setattr(khata, "reminder_window_open", lambda now=None: True)


def test_naming_one_customer_reminds_only_them(window_open):
    out = say("Sunita ko reminder bhejo", sid="r1")
    assert out["awaiting"] == "send_confirm" and "Sunita" in out["reply"] and "Ramesh" not in out["reply"]
    out = say("haan", sid="r1")
    assert [r["name"] for r in out["send"]] == ["Sunita"]


def test_a_named_customer_who_is_not_due_yet_can_still_be_reminded_in_their_language(window_open):
    say("Ganeshla athvan karun dya", sid="r2")
    out = say("haan", sid="r2")
    assert [r["name"] for r in out["send"]] == ["Ganesh"] and "बाकी आहे" in out["send"][0]["text"]


def test_everyone_words_are_not_customer_names(window_open):
    for line in ("sab ko reminder bhejo", "सगळ्यांना आठवण पाठवा"):
        khata.SESSIONS.clear()
        out = say(line, sid="r3")
        assert out["awaiting"] == "send_confirm" and "2" in out["reply"]


def test_saying_no_to_sending_says_nothing_was_sent(window_open):
    say("sabko reminder bhejo", sid="r4")
    out = say("nahi", sid="r4")
    assert out["reply"] == "ठीक है, मैसेज नहीं भेजा।" and not out.get("send")


def test_reminding_someone_who_owes_nothing_or_does_not_exist(window_open):
    assert "नहीं मिला" in say("Mohan ko reminder bhejo", sid="r5")["reply"]
    ganesh = ledger.find_customers("Ganesh")[0]
    ledger.add_entry(ganesh["id"], "jama", 300)
    assert say("Ganesh ko reminder bhejo", sid="r6")["awaiting"] is None


def test_kannada_remind_everyone_answers_in_kannada(window_open):
    out = say("ಎಲ್ಲರಿಗೂ ನೆನಪಿಸು", sid="r7")
    assert out["awaiting"] == "send_confirm" and "ಕಳಿಸಲಾ" in out["reply"]


def test_no_reminders_after_7pm(monkeypatch):
    monkeypatch.setattr(khata, "reminder_window_open", lambda now=None: False)
    out = say("Sunita ko reminder bhejo", sid="r8")
    assert out["awaiting"] is None and "शाम 7" in out["reply"]


@pytest.mark.parametrize("yes", ["हो, पाठवा", "haan bhej do", "ಹೌದು ಕಳಿಸು", "bhejo", "हाँ"])
def test_a_yes_to_sending_may_name_the_action(window_open, yes):
    say("Sunita ko reminder bhejo", sid="sy")
    assert [r["name"] for r in say(yes, sid="sy")["send"]] == ["Sunita"]


@pytest.mark.parametrize("no", ["nahi", "mat bhejo", "नको पाठवू", "दो"])
def test_anything_but_a_clear_yes_sends_nothing(window_open, no):
    say("Sunita ko reminder bhejo", sid="sn")
    assert not say(no, sid="sn").get("send")


def test_an_unclear_answer_to_sending_asks_once_more_then_gives_up(window_open):
    say("Sunita ko reminder bhejo", sid="sa")
    out = say("2.", sid="sa")  # speech-to-text heard a Marathi "हो" as "2."
    assert out["awaiting"] == "send_confirm" and not out.get("send")
    assert [r["name"] for r in say("हो", sid="sa")["send"]] == ["Sunita"]
    say("Sunita ko reminder bhejo", sid="sb")
    say("hmm", sid="sb")
    out = say("hmm", sid="sb")
    assert out["awaiting"] is None and not out.get("send")


def test_moving_on_from_the_send_question_sends_nothing(window_open):
    say("Sunita ko reminder bhejo", sid="sc")
    out = say("Ganesh ko 100 udhaar", sid="sc")
    assert not out.get("send") and out["draft"]["name"] == "Ganesh"


# --- undo by voice ---------------------------------------------------------------------------

def test_undo_naming_a_customer_removes_their_entry_not_the_latest():
    say("Sunita ko 100 udhaar", "haan", sid="u1")
    say("Ganesh ko 50 udhaar", "haan", sid="u2")
    out = say("Sunita ki entry hatao", sid="u3")
    assert out["awaiting"] == "undo_confirm" and "Sunita" in out["reply"] and "100" in out["reply"]
    say("haan", sid="u3")
    assert ledger.balance(ledger.find_customers("Sunita")[0]["id"]) == 800
    assert ledger.balance(ledger.find_customers("Ganesh")[0]["id"]) == 350


def test_undo_removes_the_entry_it_asked_about_even_if_another_was_written_since():
    say("Sunita ko 100 udhaar", "haan", sid="u4")
    say("pichli entry hatao", sid="u5")  # asks about Sunita's 100
    say("Ganesh ko 50 udhaar", "haan", sid="u6")  # another phone writes an entry meanwhile
    say("haan", sid="u5")
    assert ledger.balance(ledger.find_customers("Sunita")[0]["id"]) == 800
    assert ledger.balance(ledger.find_customers("Ganesh")[0]["id"]) == 350


def test_undoing_a_new_customers_only_entry_leaves_no_empty_customer():
    say("Mohan ko 40 udhaar", "haan", sid="u7")
    say("kis kis ka baaki hai", sid="u7")
    say("pichli entry hatao", "haan", sid="u7")
    assert not ledger.find_customers("Mohan")


def test_undoing_an_old_customers_only_entry_keeps_the_customer():
    ganesh = ledger.find_customers("Ganesh")[0]
    say("pichli entry hatao", "haan", sid="u8")  # Ganesh's seed entry is the latest one
    assert ledger.customer_detail(ganesh["id"]) is not None


def test_saying_no_to_undo_keeps_the_entry_and_says_so():
    out = say("pichli entry hatao", "nahi", sid="u9")
    assert out["reply"] == "ठीक है, नहीं हटाया।" and ledger.balance(ledger.find_customers("Ganesh")[0]["id"]) == 300


def test_a_misheard_answer_to_undo_asks_once_more():
    say("pichli entry hatao", sid="u10")
    assert say("Huh?", sid="u10")["awaiting"] == "undo_confirm"
    assert say("yeah", sid="u10").get("undone")


# --- the customer's account by voice ---------------------------------------------------------

@pytest.mark.parametrize("line,name", [("गणेशचा हिशोब दाखवा", "Ganesh"), ("Show me Sunita's account", "Sunita"),
                                       ("सुनीता का खाता दिखाओ", "Sunita"), ("ಸುನೀತಾ ಲೆಕ್ಕ ತೋರಿಸು", "Sunita")])
def test_asking_for_an_account_opens_that_customer(line, name):
    out = say(line, sid="acct")
    assert out["view"] == "customer" and out["customer"]["name"] == name


@pytest.mark.shared_names
def test_asking_for_a_shared_first_name_mentions_both():
    out = say("Ramesh ka hisaab batao", sid="acct2")
    assert "Ramesh 500" in out["reply"] and "Ramesh doodhwala 80" in out["reply"]
    assert out["customer"]["name"] == "Ramesh"


def test_customer_page_shows_only_what_the_customer_should_see():
    from fastapi.testclient import TestClient
    from app import main
    c = TestClient(main.app)
    sunita = ledger.find_customers("Sunita")[0]
    say("Sunita ko 100 udhaar", "haan", sid="cp")
    say("pichli entry hatao", "haan", sid="cp")  # an undone entry must not show on her page
    token = c.get(f"/api/khata/customer/{sunita['id']}/share").json()["token"]
    page = c.get(f"/api/khata/c/{token}").json()
    assert page["balance"] == 800 and len(page["entries"]) == 2
    assert not {"phone", "reminder_consent", "heard"} & (set(page) | set().union(*page["entries"]))
    assert c.get("/api/khata/c/not-a-real-token").status_code == 404
