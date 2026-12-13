"""Khata Dost: the voice conversation that turns spoken sentences into confirmed ledger entries.

Trust rules this module enforces:
- Nothing is saved until the owner hears it read back and says yes.
- Spoken numbers in replies come from the database and the draft, never from free LLM text.
- The rule parser and the LLM read every utterance; if they disagree on the amount, we ask.
"""
import json
import os
import re
import time
from datetime import date

from app import brain, clock, ledger, parser

SHOP = os.getenv("SHOP_NAME", "Sharma Store")
TEMPLATE_LANGS = {"hi-IN", "mr-IN", "en-IN", "kn-IN"}
BIG_AMOUNT = 5000  # amounts above this are also read digit by digit
QUICK_DEFAULT = True  # small amounts save at once (said back aloud); "galat" / "wrong" takes them back
QUICK_MAX = 2000   # quick save (no "haan" needed) only below this; bigger amounts always ask
UNDO_WINDOW = 300  # seconds in which "galat" undoes a quick save

# One conversation per browser tab. In-memory is fine for a single-shop prototype.
SESSIONS: dict[str, dict] = {}


def session(sid: str) -> dict:
    return SESSIONS.setdefault(sid, {"draft": None, "awaiting": None, "options": [], "lang": "hi-IN", "turns": 0})


def set_quick(sid: str, on: bool) -> None:
    """Quick save: routine entries save in one sentence (with "galat" to undo). On by default; the owner can turn it off."""
    session(sid)["quick"] = bool(on)


def lock_language(sid: str, ui_lang: str | None) -> None:
    """The screen language decides the reply language: an English screen answers in English even to Hindi speech."""
    if ui_lang in TEMPLATE_LANGS:
        sess = session(sid)
        sess["locked_lang"] = sess["lang"] = ui_lang


def prefer_language(sid: str, ui_lang: str | None) -> None:
    """A fresh conversation starts in the screen's language (the Hindi/English switch)."""
    sess = session(sid)
    if ui_lang in TEMPLATE_LANGS and not sess.get("turns"):
        sess["lang"] = ui_lang


# --- what we say ------------------------------------------------------------------------

DAYS = {"hi-IN": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
        "mr-IN": ["सोमवार", "मंगळवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
        "en-IN": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "kn-IN": ["ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"]}
MONTHS = {"hi-IN": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
          "mr-IN": "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split(),
          "en-IN": "January February March April May June July August September October November December".split(),
          "kn-IN": "ಜನವರಿ ಫೆಬ್ರವರಿ ಮಾರ್ಚ್ ಏಪ್ರಿಲ್ ಮೇ ಜೂನ್ ಜುಲೈ ಆಗಸ್ಟ್ ಸೆಪ್ಟೆಂಬರ್ ಅಕ್ಟೋಬರ್ ನವೆಂಬರ್ ಡಿಸೆಂಬರ್".split()}
TYPE = {"hi-IN": {"udhaar": "उधार", "jama": "जमा"}, "mr-IN": {"udhaar": "उधार", "jama": "जमा"},
        "en-IN": {"udhaar": "credit", "jama": "paid"}, "kn-IN": {"udhaar": "ಸಾಲ", "jama": "ಜಮಾ"}}
PERIOD_WORDS = {"hi-IN": {"today": "आज", "week": "इस हफ्ते", "month": "इस महीने", "all": "अब तक"},
                "mr-IN": {"today": "आज", "week": "या आठवड्यात", "month": "या महिन्यात", "all": "आत्तापर्यंत"},
                "en-IN": {"today": "Today", "week": "This week", "month": "This month", "all": "So far"},
                "kn-IN": {"today": "ಇವತ್ತು", "week": "ಈ ವಾರ", "month": "ಈ ತಿಂಗಳು", "all": "ಇಲ್ಲಿಯವರೆಗೆ"}}
TYPE_BEFORE = {"hi-IN": TYPE["hi-IN"], "mr-IN": TYPE["mr-IN"], "en-IN": {"udhaar": "credit of", "jama": "paid"},
               "kn-IN": TYPE["kn-IN"]}

T = {
    "readback": {"hi-IN": "{name}, {type} {amount}{items}{due}। लिख दूँ?",
                 "mr-IN": "{name}, {type} {amount}{items}{due}. लिहू का?",
                 "en-IN": "{name}, {type} {amount}{items}{due}. Shall I save it?"},
    "due": {"hi-IN": ", {day} {d} {month} तक", "mr-IN": ", {day} {d} {month} पर्यंत", "en-IN": ", due {day} {d} {month}"},
    "saved": {"hi-IN": "लिख दिया। {name} का कुल बाकी {balance}।", "mr-IN": "लिहिले. {name} यांचे एकूण बाकी {balance}.",
              "en-IN": "Saved. {name} now owes {balance} in total."},
    "saved_clear": {"hi-IN": "लिख दिया। {name} का पूरा हिसाब साफ़ है।", "mr-IN": "लिहिले. {name} यांचा हिशोब पूर्ण झाला.",
                    "en-IN": "Saved. {name} has no dues left."},
    "saved_advance": {"hi-IN": "लिख दिया। {name} का {balance} आपके पास जमा है।",
                      "mr-IN": "लिहिले. {name} यांचे {balance} आगाऊ जमा आहेत.",
                      "en-IN": "Saved. You hold {balance} in advance for {name}."},
    "new_customer": {"hi-IN": " नया ग्राहक जुड़ा।", "mr-IN": " नवीन ग्राहक जोडला.", "en-IN": " New customer added."},
    "ask_amount": {"hi-IN": "{name} को कितने का?", "mr-IN": "{name} यांना किती रुपये?", "en-IN": "How much for {name}?"},
    "ask_type": {"hi-IN": "{name} को उधार दिया या पैसे मिले?", "mr-IN": "{name} यांना उधार दिले की पैसे मिळाले?",
                 "en-IN": "Did {name} take credit or pay you?"},
    "ask_name": {"hi-IN": "किसके नाम लिखूँ?", "mr-IN": "कोणाच्या नावावर लिहू?", "en-IN": "Whose account is this for?"},
    "which": {"hi-IN": "कौन से? {options}", "mr-IN": "कोणते? {options}", "en-IN": "Which one? {options}"},
    "customer_twins": {"hi-IN": "{count} {name} हैं: {list} बाकी।", "mr-IN": "{count} {name} आहेत: {list} बाकी.",
                       "en-IN": "There are {count} customers named {name}: {list} due.",
                       "kn-IN": "{name} ಹೆಸರಿನ {count} ಗ್ರಾಹಕರು: {list} ಬಾಕಿ."},
    "confirm_new": {"hi-IN": "{name} नया ग्राहक है। सही?", "mr-IN": "{name} नवीन ग्राहक आहेत. बरोबर?",
                    "en-IN": "{name} is a new customer. Correct?"},
    "amount_check": {"hi-IN": "{a} या {b}? फिर से रकम बोलिए।", "mr-IN": "{a} की {b}? पुन्हा रक्कम सांगा.",
                     "en-IN": "{a} or {b}? Please say the amount again."},
    "cancelled": {"hi-IN": "ठीक है, नहीं लिखा।", "mr-IN": "ठीक आहे, लिहिले नाही.", "en-IN": "Okay, not saved."},
    "dues_none": {"hi-IN": "किसी का पैसा बाकी नहीं है।", "mr-IN": "कोणाचेही पैसे बाकी नाहीत.", "en-IN": "Nobody owes you anything."},
    "paid": {"hi-IN": "{period} {count} लोगों ने पैसे दिए: {list}।{cleared}",
             "mr-IN": "{period} {count} जणांनी पैसे दिले: {list}.{cleared}",
             "en-IN": "{period}, {count} people paid you: {list}.{cleared}"},
    "paid_cleared": {"hi-IN": " {names} का खाता पूरा चुकता है।", "mr-IN": " {names} यांचे खाते पूर्ण चुकते झाले.",
                     "en-IN": " {names} fully cleared their khata."},
    "send_ask": {"hi-IN": "{count} लोगों को याद का मैसेज भेजूँ? {names}।", "mr-IN": "{count} जणांना आठवणीचा मेसेज पाठवू का? {names}.",
                 "en-IN": "Send a reminder note to {count} people? {names}."},
    "send_ask_one": {"hi-IN": "{names} को याद का मैसेज भेजूँ? बाकी {balance}।", "mr-IN": "{names} यांना आठवणीचा मेसेज पाठवू का? बाकी {balance}.",
                     "en-IN": "Send {names} a reminder note? {balance} due.", "kn-IN": "{names} ಅವರಿಗೆ ನೆನಪಿನ ಮೆಸೇಜ್ ಕಳಿಸಲಾ? ಬಾಕಿ {balance}."},
    "send_again": {"hi-IN": "मैसेज भेजूँ? हाँ या नहीं बोलिए।", "mr-IN": "मेसेज पाठवू का? हो किंवा नाही सांगा.",
                   "en-IN": "Shall I send them? Say yes or no.", "kn-IN": "ಮೆಸೇಜ್ ಕಳಿಸಲಾ? ಹೌದು ಅಥವಾ ಬೇಡ ಹೇಳಿ."},
    "undo_kept": {"hi-IN": "ठीक है, नहीं हटाया।", "mr-IN": "ठीक आहे, काढले नाही.", "en-IN": "Okay, I kept it.",
                  "kn-IN": "ಸರಿ, ತೆಗೆಯಲಿಲ್ಲ."},
    "undo_again": {"hi-IN": "हटाऊँ? हाँ या नहीं बोलिए।", "mr-IN": "काढू का? हो किंवा नाही सांगा.", "en-IN": "Remove it? Say yes or no.",
                   "kn-IN": "ತೆಗೆಯಲಾ? ಹೌದು ಅಥವಾ ಬೇಡ ಹೇಳಿ."},
    "send_cancelled": {"hi-IN": "ठीक है, मैसेज नहीं भेजा।", "mr-IN": "ठीक आहे, मेसेज पाठवला नाही.", "en-IN": "Okay, nothing sent.",
                       "kn-IN": "ಸರಿ, ಮೆಸೇಜ್ ಕಳಿಸಲಿಲ್ಲ."},
    "nothing_owed": {"hi-IN": "{name} का कुछ बाकी नहीं है, याद दिलाने की ज़रूरत नहीं।", "mr-IN": "{name} यांचे काही बाकी नाही.",
                     "en-IN": "{name} owes nothing, so there's nothing to remind.", "kn-IN": "{name} ಅವರ ಬಾಕಿ ಏನೂ ಇಲ್ಲ."},
    "send_go": {"hi-IN": "WhatsApp खोल रहा हूँ। {names} के मैसेज तैयार हैं, बस भेजें दबाइए।{skipped}",
                "mr-IN": "WhatsApp उघडतो. {names} यांचे मेसेज तयार आहेत, फक्त पाठवा दाबा.{skipped}",
                "en-IN": "Opening WhatsApp. The notes for {names} are ready, just tap send.{skipped}"},
    "send_skipped": {"hi-IN": " {names} का नंबर या अनुमति नहीं है।", "mr-IN": " {names} यांचा नंबर किंवा परवानगी नाही.",
                     "en-IN": " {names} have no phone number or consent."},
    "send_none_ready": {"hi-IN": "{names} का नंबर या अनुमति नहीं है, इसलिए मैसेज नहीं भेज सकता। खाते में नंबर जोड़िए।",
                        "mr-IN": "{names} यांचा नंबर किंवा परवानगी नाही, म्हणून मेसेज पाठवू शकत नाही.",
                        "en-IN": "I can't send: {names} have no phone number or consent. Add it in their khata."},
    "send_hours": {"hi-IN": "याद के मैसेज सुबह 8 से शाम 7 के बीच ही जाते हैं।", "mr-IN": "आठवणीचे मेसेज सकाळी 8 ते संध्याकाळी 7 मध्येच जातात.",
                   "en-IN": "Reminder notes only go out between 8 am and 7 pm."},
    "paid_none": {"hi-IN": "{period} किसी ने पैसे नहीं दिए।", "mr-IN": "{period} कोणीही पैसे दिले नाहीत.",
                  "en-IN": "{period}, nobody has paid you yet."},
    "dues": {"hi-IN": "{count} लोगों के कुल {total} बाकी। {top}।", "mr-IN": "{count} जणांचे एकूण {total} बाकी. {top}.",
             "en-IN": "{count} people owe you {total} in total. {top}."},
    "customer": {"hi-IN": "{name} का कुल बाकी {balance}।{last}", "mr-IN": "{name} यांचे एकूण बाकी {balance}.{last}",
                 "en-IN": "{name} owes {balance} in total.{last}"},
    "customer_last": {"hi-IN": " आख़िरी: {amount} {type}।", "mr-IN": " शेवटचे: {amount} {type}.", "en-IN": " Last: {amount} {type}."},
    "unknown_customer": {"hi-IN": "{name} नाम का कोई ग्राहक नहीं मिला।", "mr-IN": "{name} नावाचा ग्राहक सापडला नाही.",
                         "en-IN": "I couldn't find a customer called {name}."},
    "undo_confirm": {"hi-IN": "{name} का {amount} {type} हटाऊँ?", "mr-IN": "{name} यांचे {amount} {type} काढू का?",
                     "en-IN": "Remove {name}'s {amount} {type}?"},
    "undone": {"hi-IN": "हटा दिया। {name} का बाकी अब {balance}।", "mr-IN": "काढले. {name} यांचे बाकी आता {balance}.",
               "en-IN": "Removed. {name} now owes {balance}."},
    "nothing_to_undo": {"hi-IN": "हटाने को कोई एंट्री नहीं है।", "mr-IN": "काढण्यासाठी नोंद नाही.", "en-IN": "There is nothing to remove."},
    "reminders_none": {"hi-IN": "आज किसी की तारीख़ नहीं है।", "mr-IN": "आज कोणाचीही तारीख नाही.", "en-IN": "Nobody is due today."},
    "reminders": {"hi-IN": "{count} लोगों की तारीख़ आ गई: {names}। स्क्रीन पर भेजने का बटन है।",
                  "mr-IN": "{count} जणांची तारीख आली: {names}. पाठवण्याचे बटण स्क्रीनवर आहे.",
                  "en-IN": "{count} people are due: {names}. Send buttons are on screen."},
    "one_at_a_time": {"hi-IN": "एक-एक करके बोलिए। पहले {name} का बताइए।", "mr-IN": "एकेक करून सांगा. आधी {name} यांचे सांगा.",
                      "en-IN": "One at a time, please. Tell me {name}'s entry first."},
    "several": {"hi-IN": "{n} एंट्री सुनीं, एक-एक करके लिखता हूँ।", "mr-IN": "{n} नोंदी ऐकल्या, एकेक करून लिहितो.",
                "en-IN": "I heard {n} entries; one at a time.", "kn-IN": "{n} ಎಂಟ್ರಿ ಕೇಳಿದೆ, ಒಂದೊಂದಾಗಿ ಬರೆಯುತ್ತೇನೆ."},
    "next_entry": {"hi-IN": "अब अगली:", "mr-IN": "आता पुढची:", "en-IN": "Next:", "kn-IN": "ಈಗ ಮುಂದಿನದು:"},
    "which_new": {"hi-IN": "{old} या नया ग्राहक {new}?", "mr-IN": "{old} की नवीन ग्राहक {new}?", "en-IN": "{old}, or a new customer {new}?"},
    "summary_jama": {"hi-IN": "{period} आपको कुल {jama} मिले, {jn} एंट्री में।{other}",
                     "mr-IN": "{period} तुम्हाला एकूण {jama} मिळाले, {jn} नोंदींमध्ये.{other}",
                     "en-IN": "{period} you received {jama} in {jn_txt}.{other}"},
    "summary_jama_other": {"hi-IN": " उधार दिया {udhaar}।", "mr-IN": " उधार दिले {udhaar}.", "en-IN": " You gave {udhaar} on credit."},
    "summary_udhaar": {"hi-IN": "{period} कुल {udhaar} उधार दिया, {un} एंट्री में।{other}",
                       "mr-IN": "{period} एकूण {udhaar} उधार दिले, {un} नोंदींमध्ये.{other}",
                       "en-IN": "{period} you gave {udhaar} on credit in {un_txt}.{other}"},
    "summary_udhaar_other": {"hi-IN": " जमा मिले {jama}।", "mr-IN": " जमा मिळाले {jama}.", "en-IN": " You received {jama}."},
    "summary_both": {"hi-IN": "{period} जमा मिले {jama}, और उधार दिया {udhaar}।", "mr-IN": "{period} जमा {jama}, आणि उधार {udhaar}.",
                     "en-IN": "{period} you received {jama} and gave {udhaar} on credit."},
    "summary_none": {"hi-IN": "{period} कोई एंट्री नहीं है।", "mr-IN": "{period} एकही नोंद नाही.", "en-IN": "{period} there are no entries."},
    "unclear": {"hi-IN": "समझ नहीं आया। ऐसे बोलिए: रमेश को ढाई सौ का उधार।",
                "mr-IN": "समजले नाही. असे सांगा: रमेशला अडीचशे उधार.",
                "en-IN": "Sorry, I didn't get that. Try: Ramesh, 250 credit."},
    "quick_saved": {"hi-IN": "लिख दिया: {name}, {type} {amount}{items}। कुल बाकी {balance}।",
                    "mr-IN": "लिहिले: {name}, {type} {amount}{items}. एकूण बाकी {balance}.",
                    "en-IN": "Saved: {name}, {type} {amount}{items}. Total due {balance}.",
                    "kn-IN": "ಬರೆದೆ: {name}, {type} {amount}{items}. ಒಟ್ಟು ಬಾಕಿ {balance}."},
    "undo_hint": {"hi-IN": " ग़लत हो तो \"ग़लत\" बोलिए।", "mr-IN": " चूक असेल तर \"चूक\" म्हणा.",
                  "en-IN": " Say \"wrong\" to undo.", "kn-IN": " ತಪ್ಪಾದರೆ \"ತಪ್ಪು\" ಅನ್ನಿ."},
    "confirm_new_entry": {"hi-IN": "{name} नया ग्राहक है: {type} {amount}। लिख दूँ?",
                          "mr-IN": "{name} नवीन ग्राहक आहेत: {type} {amount}. लिहू का?",
                          "en-IN": "{name} is a new customer: {type} {amount}. Shall I save it?",
                          "kn-IN": "{name} ಹೊಸ ಗ್ರಾಹಕರು: {type} {amount}. ಬರೆಯಲಾ?"},
    "warn_duplicate": {"hi-IN": "ध्यान दें: {name} का यही {amount} {type} {mins} मिनट पहले लिखा जा चुका है।",
                       "mr-IN": "लक्षात घ्या: {name} यांचे हेच {amount} {type} {mins} मिनिटांपूर्वी लिहिले आहे.",
                       "en-IN": "Note: the same {amount} {type} for {name} was saved {mins} min ago.",
                       "kn-IN": "ಗಮನಿಸಿ: {name} ಅವರ ಇದೇ {amount} {type} {mins} ನಿಮಿಷದ ಹಿಂದೆ ಬರೆಯಲಾಗಿದೆ."},
    "warn_big_credit": {"hi-IN": "ध्यान दें: {name} के लिए ये रकम आम से बहुत बड़ी है, अब तक ज़्यादा से ज़्यादा {usual}।",
                        "mr-IN": "लक्षात घ्या: {name} यांच्यासाठी ही रक्कम नेहमीपेक्षा खूप मोठी आहे, आतापर्यंत जास्तीत जास्त {usual}.",
                        "en-IN": "Note: this is much bigger than usual for {name}, up to {usual} so far.",
                        "kn-IN": "ಗಮನಿಸಿ: {name} ಅವರಿಗೆ ಇದು ಸಾಮಾನ್ಯಕ್ಕಿಂತ ತುಂಬಾ ದೊಡ್ಡ ಮೊತ್ತ, ಇಲ್ಲಿಯವರೆಗೆ ಗರಿಷ್ಠ {usual}."},
    "warn_big_payment": {"hi-IN": "ध्यान दें: {name} का बाकी सिर्फ़ {balance} है।",
                         "mr-IN": "लक्षात घ्या: {name} यांचे बाकी फक्त {balance} आहे.",
                         "en-IN": "Note: {name} only owes {balance}.",
                         "kn-IN": "ಗಮನಿಸಿ: {name} ಅವರ ಬಾಕಿ ಕೇವಲ {balance}."},
    "not_heard": {"hi-IN": "आवाज़ साफ़ नहीं आई, फिर से बोलिए।", "mr-IN": "आवाज स्पष्ट आला नाही, पुन्हा सांगा.",
                  "en-IN": "I couldn't hear that clearly, please say it again."},
}
T["send_ask"]["kn-IN"] = "{count} ಜನರಿಗೆ ನೆನಪಿನ ಮೆಸೇಜ್ ಕಳಿಸಲಾ? {names}."
T["send_go"]["kn-IN"] = "WhatsApp ತೆರೆಯುತ್ತಿದ್ದೇನೆ. {names} ಅವರ ಮೆಸೇಜ್ ಸಿದ್ಧ, ಕಳಿಸು ಒತ್ತಿ.{skipped}"
T["send_skipped"]["kn-IN"] = " {names} ಅವರ ನಂಬರ್ ಅಥವಾ ಅನುಮತಿ ಇಲ್ಲ."
T["send_none_ready"]["kn-IN"] = "{names} ಅವರ ನಂಬರ್ ಅಥವಾ ಅನುಮತಿ ಇಲ್ಲ, ಮೆಸೇಜ್ ಕಳಿಸಲು ಆಗದು."
T["send_hours"]["kn-IN"] = "ನೆನಪಿನ ಮೆಸೇಜ್ ಬೆಳಿಗ್ಗೆ 8 ರಿಂದ ಸಂಜೆ 7 ರೊಳಗೆ ಮಾತ್ರ."
T["paid"]["kn-IN"] = "{period} {count} ಜನ ಹಣ ಕೊಟ್ಟಿದ್ದಾರೆ: {list}.{cleared}"
T["paid_cleared"]["kn-IN"] = " {names} ಅವರ ಲೆಕ್ಕ ಪೂರ್ತಿ ಚುಕ್ತಾ."
T["paid_none"]["kn-IN"] = "{period} ಯಾರೂ ಹಣ ಕೊಟ್ಟಿಲ್ಲ."
for _key, _text in {'readback': '{name}, {type} {amount}{items}{due}. ಬರೆಯಲಾ?', 'due': ', {day} {d} {month} ಒಳಗೆ', 'saved': 'ಬರೆದೆ. {name} ಅವರ ಒಟ್ಟು ಬಾಕಿ {balance}.', 'saved_clear': 'ಬರೆದೆ. {name} ಅವರ ಲೆಕ್ಕ ಪೂರ್ತಿ ಚುಕ್ತಾ ಆಯಿತು.', 'saved_advance': 'ಬರೆದೆ. {name} ಅವರ {balance} ಮುಂಗಡ ಜಮಾ ಇದೆ.', 'new_customer': ' ಹೊಸ ಗ್ರಾಹಕರನ್ನು ಸೇರಿಸಿದೆ.', 'ask_amount': '{name} ಅವರಿಗೆ ಎಷ್ಟು?', 'ask_type': '{name} ಸಾಲ ತಗೊಂಡರಾ, ಅಥವಾ ಹಣ ಕೊಟ್ಟರಾ?', 'ask_name': 'ಯಾರ ಹೆಸರಿಗೆ ಬರೆಯಲಿ?', 'which': 'ಯಾರು? {options}', 'confirm_new': '{name} ಹೊಸ ಗ್ರಾಹಕರು. ಸರಿನಾ?', 'amount_check': '{a} ಅಥವಾ {b}? ಮತ್ತೆ ಮೊತ್ತ ಹೇಳಿ.', 'cancelled': 'ಸರಿ, ಬರೆಯಲಿಲ್ಲ.', 'dues_none': 'ಯಾರದ್ದೂ ಬಾಕಿ ಇಲ್ಲ.', 'dues': '{count} ಜನರಿಂದ ಒಟ್ಟು {total} ಬಾಕಿ. {top}.', 'customer': '{name} ಅವರ ಒಟ್ಟು ಬಾಕಿ {balance}.{last}', 'customer_last': ' ಕೊನೆಯದು: {amount} {type}.', 'unknown_customer': '{name} ಎಂಬ ಗ್ರಾಹಕರು ಸಿಗಲಿಲ್ಲ.', 'undo_confirm': '{name} ಅವರ {amount} {type} ತೆಗೆಯಲಾ?', 'undone': 'ತೆಗೆದೆ. {name} ಅವರ ಬಾಕಿ ಈಗ {balance}.', 'nothing_to_undo': 'ತೆಗೆಯಲು ಯಾವುದೇ ಎಂಟ್ರಿ ಇಲ್ಲ.', 'reminders_none': 'ಇವತ್ತು ಯಾರದ್ದೂ ತಾರೀಖು ಇಲ್ಲ.', 'reminders': '{count} ಜನರ ತಾರೀಖು ಬಂದಿದೆ: {names}. ಕಳಿಸುವ ಬಟನ್ ಸ್ಕ್ರೀನ್ ಮೇಲೆ ಇದೆ.', 'one_at_a_time': 'ಒಂದೊಂದಾಗಿ ಹೇಳಿ. ಮೊದಲು {name} ಅವರದ್ದು ಹೇಳಿ.', 'which_new': '{old}, ಅಥವಾ ಹೊಸ ಗ್ರಾಹಕರು {new}?', 'summary_jama': '{period} ನಿಮಗೆ ಒಟ್ಟು {jama} ಬಂದಿದೆ, {jn} ಎಂಟ್ರಿಗಳಲ್ಲಿ.{other}', 'summary_jama_other': ' ಸಾಲ ಕೊಟ್ಟಿದ್ದು {udhaar}.', 'summary_udhaar': '{period} ಒಟ್ಟು {udhaar} ಸಾಲ ಕೊಟ್ಟಿದ್ದೀರಿ, {un} ಎಂಟ್ರಿಗಳಲ್ಲಿ.{other}', 'summary_udhaar_other': ' ಜಮಾ ಬಂದಿದ್ದು {jama}.', 'summary_both': '{period} ಜಮಾ {jama}, ಸಾಲ {udhaar}.', 'summary_none': '{period} ಯಾವುದೇ ಎಂಟ್ರಿ ಇಲ್ಲ.', 'unclear': 'ಅರ್ಥ ಆಗಲಿಲ್ಲ. ಹೀಗೆ ಹೇಳಿ: ರಮೇಶ್\u200cಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ.', 'not_heard': 'ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ, ಮತ್ತೆ ಹೇಳಿ.'}.items():
    T[_key]["kn-IN"] = _text

REMINDER = {
    "hi-IN": "{name} जी, नमस्ते। {shop} में आपका {balance} बाकी है{due}। सुविधा हो तो चुका दीजिए। धन्यवाद। (ये मैसेज बंद करने के लिए \"बंद\" लिखें)",
    "mr-IN": "{name} जी, नमस्कार. {shop} मध्ये तुमचे {balance} बाकी आहे{due}. सोयीने भरा. धन्यवाद. (हे मेसेज बंद करण्यासाठी \"बंद\" लिहा)",
    "en-IN": "Namaste {name} ji. Your balance at {shop} is {balance}{due}. Please pay when convenient. Thank you. (Reply STOP to stop these messages)",
    "kn-IN": "{name} ಅವರೇ, ನಮಸ್ಕಾರ. {shop} ನಲ್ಲಿ ನಿಮ್ಮ {balance} ಬಾಕಿ ಇದೆ{due}. ಅನುಕೂಲವಾದಾಗ ಪಾವತಿಸಿ. ಧನ್ಯವಾದ. (ಈ ಮೆಸೇಜ್ ನಿಲ್ಲಿಸಲು \"ನಿಲ್ಲಿಸಿ\" ಎಂದು ಬರೆಯಿರಿ)",
}
RECEIPT = {
    "hi-IN": "{name} जी, {shop} में आज {amount} {type} लिखा गया। कुल बाकी {balance}।",
    "mr-IN": "{name} जी, {shop} मध्ये आज {amount} {type} लिहिले. एकूण बाकी {balance}.",
    "en-IN": "{name} ji, {shop} recorded {amount} {type} today. Total due {balance}.",
    "kn-IN": "{name} ಅವರೇ, {shop} ನಲ್ಲಿ ಇವತ್ತು {amount} {type} ಬರೆಯಲಾಗಿದೆ. ಒಟ್ಟು ಬಾಕಿ {balance}.",
}


# Languages without reply templates yet: answer in the one the owner most likely reads.
# South Indian speakers get English, North and East Indian speakers get Hindi.
FALLBACK_LANG = {"ta-IN": "en-IN", "te-IN": "en-IN", "ml-IN": "en-IN", "od-IN": "en-IN", "as-IN": "en-IN",
                 "bn-IN": "hi-IN", "gu-IN": "hi-IN", "pa-IN": "hi-IN", "ur-IN": "hi-IN"}


def lang_of(code: str | None) -> str:
    return code if code in TEMPLATE_LANGS else FALLBACK_LANG.get(code, "hi-IN")


def rupees(amount: int, lang: str, spell: bool = False) -> str:
    word = {"hi-IN": "रुपये", "mr-IN": "रुपये", "en-IN": "rupees", "kn-IN": "ರೂಪಾಯಿ"}[lang]
    text = f"{amount:,} {word}".replace(",", "") if lang != "en-IN" else f"{amount:,} {word}"
    if spell and amount > BIG_AMOUNT:  # misheard zeros cost real money: read big amounts digit by digit too
        text += {"hi-IN": ", यानी ", "mr-IN": ", म्हणजे ", "en-IN": ", that is ", "kn-IN": ", ಅಂದರೆ "}[lang] + " ".join(str(amount))
    return text


def say(key: str, lang: str, **kw) -> str:
    return T[key][lang_of(lang)].format(**kw)


def due_phrase(iso: str | None, lang: str, template: str = "due") -> str:
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    lang = lang_of(lang)
    return T[template][lang].format(day=DAYS[lang][d.weekday()], d=d.day, month=MONTHS[lang][d.month - 1])


NEW_TAG = {"hi-IN": "नया ग्राहक", "mr-IN": "नवीन ग्राहक", "en-IN": "new customer", "kn-IN": "ಹೊಸ ಗ್ರಾಹಕರು"}


def readback(draft: dict, lang: str) -> str:
    items = f", {draft['items']}" if draft.get("items") else ""
    if draft.get("lines"):  # "Ramesh, credit 140 rupees: aata 60, cheeni 80"
        items = ": " + ", ".join(f"{l['item']} {l['price']}" for l in draft["lines"])
    name = f"{draft['name']} ({NEW_TAG[lang_of(lang)]})" if draft.get("new_customer") else draft["name"]
    return say("readback", lang, name=name, amount=rupees(draft["amount"], lang_of(lang), spell=True),
               type=TYPE_BEFORE[lang_of(lang)][draft["type"]], items=items, due=due_phrase(draft.get("due_date"), lang))


def reminder_text(customer: dict) -> str:
    lang = lang_of(customer.get("language"))
    due = ""
    if customer.get("due_date"):
        due = {"hi-IN": " ({d} तक का वादा था)", "mr-IN": " ({d} पर्यंत भरायचे होते)", "en-IN": " (promised by {d})",
               "kn-IN": " ({d} ಒಳಗೆ ಕೊಡುವುದಾಗಿ ಹೇಳಿದ್ದರು)"}[lang].format(
            d=due_phrase(customer["due_date"], lang).lstrip(", ").replace(" तक", "").replace(" पर्यंत", "")
            .replace(" ಒಳಗೆ", "").replace("due ", ""))
    return REMINDER[lang].format(name=customer["name"], shop=SHOP, balance=rupees(customer["balance"], lang), due=due)


def receipt_text(customer: dict, entry: dict, balance: int) -> str:
    lang = lang_of(customer.get("language"))
    return RECEIPT[lang].format(name=customer["name"], shop=SHOP, amount=rupees(entry["amount"], lang),
                                type=TYPE[lang][entry["type"]], balance=rupees(max(balance, 0), lang))


# --- understanding ------------------------------------------------------------------------

SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["entry", "confirm", "cancel", "correct", "dues_query",
                                              "customer_query", "summary_query", "paid_query", "undo", "reminders", "send_reminders", "unclear"]},
        "period": {"type": ["string", "null"], "enum": ["today", "week", "month", "all", None],
                   "description": "For summary_query: the time window asked about"},
        "customer_name": {"type": ["string", "null"], "description": "Customer name exactly as spoken, e.g. Ramesh or रमेश"},
        "entry_type": {"type": ["string", "null"], "enum": ["udhaar", "jama", None],
                       "description": "udhaar = goods/money given on credit; jama = customer paid back"},
        "amount_rupees": {"type": ["integer", "null"], "description": "Rupees as an integer. dhai sau=250, dedh hazaar=1500"},
        "items": {"type": ["string", "null"], "description": "Short item list in Roman script, corrected to real kirana items"},
        "due_date": {"type": ["string", "null"], "description": "YYYY-MM-DD promised payment date, or null"},
        "language": {"type": "string", "description": "BCP-47 code of the language the owner spoke, e.g. hi-IN, mr-IN, ta-IN, en-IN"},
    },
    "required": ["intent", "period", "customer_name", "entry_type", "amount_rupees", "items", "due_date", "language"],
    "additionalProperties": False,
}


def _system(sess: dict) -> str:
    today = clock.today()
    names = [c["name"] for c in ledger.customers_with_balance()][:60]
    return f"""You read what a kirana (Indian grocery) shop owner says to their voice ledger and return one JSON object.
Today is {today.strftime('%A')} {today.isoformat()}. Known customers: {json.dumps(names, ensure_ascii=False)}.
Pending unsaved entry: {json.dumps(sess.get('draft'), ensure_ascii=False)}. The app is waiting for: {sess.get('awaiting') or 'a new command'}.

Intents:
- entry: a new udhaar (credit) or jama (payment) line, e.g. "Ramesh ko dhai sau ka udhaar", "Suresh ne 500 jama kiya".
- confirm: yes to the pending entry (haan, ha, ok, likh do, theek hai, barobar).
- cancel: no, without new details. correct: no/changes WITH a new detail ("nahi, teen sau", "jama tha").
- paid_query: who has PAID the shop / whose udhaar got cleared ("who has paid me", "kisne paise diye",
  "kiski udhari chukti hui"). Never dues_query for these.
- dues_query: who still owes money ("kis kis ka paisa baaki hai"). customer_query: one person's balance ("Ramesh ka hisaab").
- summary_query: totals for a period, e.g. "How much money did I receive this month?", "aaj kitna jama hua",
  "is hafte kitna udhaar diya". Set period (today/week/month/all) and entry_type to what they ask about
  (jama = money received, udhaar = credit given, null = both).
- send_reminders: the owner asks to SEND reminder notes to people who are due ("sabko reminder bhejo", "yaad dila do",
  "send reminders"). reminders (below) only LISTS who is due.
- undo: remove the last saved entry ("pichli entry hatao"). reminders: who to remind today ("aaj kisko yaad dilana hai").
- unclear: anything else, or speech that makes no sense.

Rules:
- Never invent an amount. If no amount was said, amount_rupees is null. Quantities like "5 kilo" or "2 packet" are not amounts.
- Convert Indian number words: sau=100, hazaar=1000, dhai=2.5x, dedh=1.5x, sawa=1.25x, saadhe=+0.5, paune=-0.25, Marathi adeechshe=250.
- Kannada: nooru=100, innooru=200, munnooru=300, naanooru=400, ainooru=500, saavira=1000, eraduvare=2.5x, aivattu=50.
  ಸಾಲ/ಉದ್ರಿ (saala/udri) or "took goods" = udhaar; ಕಟ್ಟಿದರು (kattidaru, paid) = jama. "ರಮೇಶ್‌ಗೆ ... ಕೊಟ್ಟೆ" (I gave to Ramesh) = udhaar,
  "ಸುನೀತಾ ... ಕೊಟ್ಟರು" (Sunita gave) = jama. Return the name without the case ending: ರಮೇಶ್‌ಗೆ -> ರಮೇಶ್.
- Several items each with its own price ("aata 60, cheeni 80"): amount_rupees is their TOTAL (140).\n- If the speaker corrects themselves mid-sentence (nahi nahi, arre nahi, cancel karo, hata do, uski jagah, sorry, ruko, \"A nahi B\"), use ONLY the final version: drop cancelled items and their prices, and use the last amount and name they settled on.
- Speech recognition may mishear item names ("chicks packet" is "chips packet"); correct items to the likely kirana product.
- Keep customer_name as spoken; do not translate or invent surnames. Return only fields from THIS utterance (use null otherwise).
- Resolve relative dates (Monday/somvar, kal tak, parso, agle hafte, mahine ke end) to YYYY-MM-DD after today."""


async def understand(sess: dict, text: str) -> tuple[dict, dict | None]:
    rules = parser.understand(text, has_draft=bool(sess.get("draft")))
    try:
        ai = await brain.extract(_system(sess), [{"role": "user", "content": text}], SCHEMA, "ledger_turn")
    except Exception:  # network or quota trouble: keep working on rules alone
        ai = None
    return rules, ai


def clean_name(name: str | None) -> str | None:
    """Drop honorifics the model sometimes keeps: "Ramesh bhai" -> "Ramesh", "Sunita ji" -> "Sunita"."""
    if not name:
        return name
    words = [w for w in name.split() if w.lower().strip(".,") not in parser.HONORIFIC]
    return parser.strip_case(" ".join(words) or name)  # "রমেশকে" (to Ramesh) -> "রমেশ"


def merge(rules: dict, ai: dict | None) -> dict:
    if not ai:
        return {**rules, "customer_name": clean_name(rules.get("customer_name")), "source": "rules"}
    out = {"source": "ai+rules", "item_fixes": rules.get("item_fixes", []), "language": ai.get("language")}
    out["intent"] = ai["intent"]
    # a bare yes/no is unambiguous: trust the rules if the model hedges
    if rules["intent"] in ("confirm", "cancel") and ai["intent"] in ("unclear", "entry"):
        out["intent"] = rules["intent"]
    if ai["intent"] == "confirm" and rules["intent"] != "confirm":
        out["intent"] = "correct" if rules["intent"] in ("correct", "entry") else rules["intent"]
    if rules["intent"] == "multiple":
        out["intent"] = "multiple"
    for k in ("customer_name", "entry_type", "items", "due_date"):
        out[k] = ai.get(k) or rules.get(k)
    out["customer_name"] = clean_name(out["customer_name"])
    if rules.get("lines"):  # the item list and its prices always come from the rules, never from the model
        out["lines"], out["items"] = rules["lines"], rules["items"]
    r_name, a_name = rules.get("customer_name"), out["customer_name"]
    for suffix in ("ला", "ने", "नी", "la", "ne", "ni"):
        if r_name and a_name and a_name.endswith(suffix) and \
                ledger.name_key(a_name[:-len(suffix)]) == ledger.name_key(r_name) and \
                any(c["name_key"] == ledger.name_key(r_name) for c in ledger.find_customers(r_name)):
            out["customer_name"] = r_name  # the model kept a Marathi case ending: "रमेशला" / "Rameshla" is Ramesh
            break
    out["period"] = ai.get("period") or rules.get("period")
    if rules.get("force_new"):
        out["force_new"], out["customer_name"] = True, rules["customer_name"]
    if rules["intent"] == "send_reminders" and ai["intent"] in ("reminders", "unclear", "entry", "dues_query"):
        out["intent"] = "send_reminders"
    if rules["intent"] == "paid_query" and ai["intent"] != "confirm":
        out["intent"] = "paid_query"  # "who has paid me" must never read out who still owes
    if rules["intent"] == "summary_query" and ai["intent"] in ("unclear", "dues_query", "entry"):
        out["intent"] = "summary_query"  # the rules recognised a clear period-total question
    if ai["intent"] == "unclear" and rules["intent"] == "entry" and rules.get("customer_name") and rules.get("amount_rupees"):
        out["intent"] = "entry"  # "Ramesh 200": a name and an amount are an entry; the app asks udhaar or jama
    if ai["intent"] == "cancel" and (rules["intent"] == "correct" or (rules["intent"] == "entry" and rules.get("amount_rupees"))):
        out["intent"] = "correct"  # "nahi nahi, Ganesh" / "I made a mistake, 400" change the draft; they don't cancel
    a, r = ai.get("amount_rupees"), rules.get("amount_rupees")
    if rules.get("lines") and r:
        a = r  # each item had its own price: the total is their sum, worked out by code, not the model's guess
    out["amount_rupees"] = a if a else r
    if a and r and a != r:
        out["amount_conflict"] = sorted({a, r})
    return out


def trace(rules: dict, ai: dict | None, merged: dict) -> dict:
    """What each reader understood and how they were combined: shown on screen as "How it decided"."""
    fields = ("intent", "customer_name", "entry_type", "amount_rupees")
    brief = lambda d: {k: d.get(k) for k in fields} if d else None
    differ = []
    if ai:
        if rules.get("amount_rupees") and ai.get("amount_rupees") and rules["amount_rupees"] != ai["amount_rupees"]:
            differ.append("amount")
        if rules.get("entry_type") and ai.get("entry_type") and rules["entry_type"] != ai["entry_type"]:
            differ.append("type")
        r_name, a_name = rules.get("customer_name"), ai.get("customer_name")
        if r_name and a_name and ledger.name_key(r_name) != ledger.name_key(clean_name(a_name) or ""):
            differ.append("name")
    return {"rules": brief(rules), "ai": brief(ai), "used": brief(merged), "differ": differ,
            "asked_amount": bool(merged.get("amount_conflict")), "item_fixes": merged.get("item_fixes") or []}


# --- the conversation ---------------------------------------------------------------------

def _reply(sess: dict, text: str, **extra) -> dict:
    return {"reply": text, "lang": sess["lang"], "draft": sess.get("draft"), "awaiting": sess.get("awaiting"),
            "options": sess.get("options", []), **extra}


def _resolve_customer(sess: dict) -> dict | None:
    """Sets draft customer_id, or asks which customer / confirms a new one. Returns a reply if we must ask."""
    draft, lang = sess["draft"], sess["lang"]
    if draft.get("customer_id") or draft.get("new_customer"):
        return None
    matches = ledger.find_customers(draft["name"])
    spoken = draft["name"].strip()
    said = {ledger.name_key(spoken).split(" ")[0]}
    if spoken.endswith(("ு", "ు", "ു")):  # Tamil/Telugu/Malayalam joining "u": "ரமேஷு" is still Ramesh
        said.add(ledger.name_key(spoken[:-1]).split(" ")[0])
    if len(matches) == 1 and ledger.name_key(matches[0]["name"]).split(" ")[0] not in said:
        # "Sunil" sounds like "Sunita": never move money to a different person silently
        sess["awaiting"] = "which_customer"
        sess["options"] = [{"id": matches[0]["id"], "name": matches[0]["name"]}, {"id": None, "name": draft["name"], "new": True}]
        return _reply(sess, say("which_new", lang, old=matches[0]["name"], new=draft["name"]))
    if len(matches) == 1:
        draft["customer_id"], draft["name"] = matches[0]["id"], matches[0]["name"]
        return None
    if len(matches) > 1:
        sess["awaiting"], sess["options"] = "which_customer", _options(matches[:3], lang)
        return _reply(sess, say("which", lang, options=", ".join(o["label"] for o in sess["options"])))
    # Nobody with a similar name: it's a new customer. Don't ask; the read-back says "(new customer)".
    draft["new_customer"] = True
    return None


ORDINAL = {"hi-IN": ["पहले वाले", "दूसरे वाले", "अगले"], "mr-IN": ["पहिले", "दुसरे", "पुढचे"],
           "en-IN": ["the first", "the second", "the next"], "kn-IN": ["ಮೊದಲನೆಯವರು", "ಎರಡನೆಯವರು", "ಮುಂದಿನವರು"]}


def _options(matches: list[dict], lang: str) -> list[dict]:
    """The customers to choose from. Two with the very same name are told apart by what they owe."""
    keys = [m["name_key"] for m in matches]
    out = []
    for m in matches:
        label = m["name"]
        bal = ledger.balance(m["id"])
        if keys.count(m["name_key"]) > 1:
            label += {"hi-IN": ", बाकी ", "mr-IN": ", बाकी ", "en-IN": ", owing "}.get(lang, ", ") + rupees(max(bal, 0), lang_of(lang))
        out.append({"id": m["id"], "name": m["name"], "label": label, "balance": bal})
    return out


def _drop_if_new_and_empty(entry: dict) -> None:
    """Undoing the only entry of a customer who was added with it leaves no ₹0 customer behind.
    A customer who was there before (with a phone, consent, history) is never removed."""
    from datetime import datetime
    c = ledger.customer_detail(entry["customer_id"])
    if not c or c["entries"]:
        return
    try:
        gap = (datetime.fromisoformat(entry["created_at"]) - datetime.fromisoformat(c["created_at"])).total_seconds()
    except (TypeError, ValueError):
        return
    if 0 <= gap <= 120:  # the customer was created by this very entry
        ledger.delete_customer_if_empty(c["id"])


def _ask_new_customer(sess: dict) -> dict:
    """"Mohan is a new customer: credit 100. Save?": one question instead of two when the entry is complete."""
    d, lang = sess["draft"], sess["lang"]
    if d.get("amount") and d.get("type"):
        return _reply(sess, say("confirm_new_entry", lang, name=d["name"], type=TYPE_BEFORE[lang_of(lang)][d["type"]],
                                amount=rupees(d["amount"], lang_of(lang), spell=True)))
    return _reply(sess, say("confirm_new", lang, name=d["name"]))


def pick_option(text: str, options: list[dict]) -> dict | None:
    """Which of the offered customers did the owner mean? "doodhwala", "दूधवाला", "pehla", or the full name."""
    import difflib
    said = ledger.name_key(text)
    if not said or not options:
        return None
    new_opt = next((o for o in options if o.get("new")), None)
    if new_opt and re.search(r"naya|naye|नया|नए|new|नवीन|navin", text.lower()):
        return new_opt
    said_amount = parser.parse_amount(text)
    by_balance = [o for o in options if said_amount and o.get("balance") == said_amount]
    if len(by_balance) == 1:  # "नब्बे वाले": the one who owes 90
        return by_balance[0]
    if re.search(r"pehl|पहल|first|pahil|पहिल", text.lower()):
        return options[0]
    if re.search(r"dusr|दूसर|second|dusra", text.lower()) and len(options) > 1:
        return options[1]
    if re.search(r"teesr|tisr|तीसर|third", text.lower()) and len(options) > 2:
        return options[2]
    best, best_score = None, 0.0
    for opt in options:
        key = ledger.name_key(opt["name"])
        parts = key.split()
        # Distinguishing words count most: "doodhwala" picks "Ramesh doodhwala", not plain "Ramesh".
        candidates = [key] + parts[1:] + ([parts[0]] if len(parts) == 1 else [])
        score = max(difflib.SequenceMatcher(None, said, c).ratio() for c in candidates)
        if score > best_score:
            best, best_score = opt, score
    return best if best_score >= 0.72 else None


def _same_person(a: str, b: str) -> bool:
    ka, kb = ledger.name_key(a), ledger.name_key(b)
    return ka == kb or ka.split(" ")[0] == kb.split(" ")[0]


def session_reply(sid: str, key: str) -> dict:
    sess = session(sid)
    return _reply(sess, say(key, sess["lang"]))


def entry_checks(d: dict, lang: str) -> list[tuple[str, str]]:
    """Sanity checks on a complete draft, from the shop's own ledger: a repeat of something just saved, or an amount
    far outside this customer's history (often a misheard zero). Spoken before the read-back; the owner still decides."""
    cid, amount, typ = d.get("customer_id"), d.get("amount"), d.get("type")
    if not (cid and amount and typ):
        return []
    lang = lang_of(lang)
    found = []
    mins = ledger.minutes_since_same_entry(cid, typ, amount)
    if mins is not None:
        found.append(("duplicate", say("warn_duplicate", lang, name=d["name"], amount=rupees(amount, lang),
                                       type=TYPE[lang][typ], mins=mins)))
    if typ == "udhaar":
        usual = ledger.largest_credit(cid)
        if usual and amount >= max(5 * usual, 1000):
            found.append(("unusual_amount", say("warn_big_credit", lang, name=d["name"], usual=rupees(usual, lang))))
    else:
        owed = max(ledger.balance(cid), 0)
        if amount >= 1000 and amount >= 2 * owed + 1000:
            found.append(("unusual_amount", say("warn_big_payment", lang, name=d["name"], balance=rupees(owed, lang))))
    return found


def _confirm_reply(sess: dict) -> dict:
    """The read-back, with any sanity warnings spoken first. A routine entry that passed every check saves at once."""
    d, lang = sess["draft"], sess["lang"]
    found = entry_checks(d, lang)
    if (sess.get("quick_candidate") and sess.get("quick", QUICK_DEFAULT) and not found
            and not sess.get("queue") and not sess.get("from_queue")  # several entries in one breath: each one asks
            and (d.get("customer_id") or d.get("new_customer")) and d.get("amount") and d["amount"] < QUICK_MAX):
        return _save(sess, d.get("heard") or "", quick=True)
    text = " ".join([w for _, w in found] + [readback(d, lang)])
    return _reply(sess, text, warnings=[k for k, _ in found])


def _next_question(sess: dict) -> dict:
    """Ask for the first missing piece, else read the entry back for confirmation."""
    d, lang = sess["draft"], sess["lang"]
    if not d.get("name"):
        sess["awaiting"] = "name"
        return _reply(sess, say("ask_name", lang))
    if (asked := _resolve_customer(sess)) is not None:
        return asked
    if not d.get("amount"):
        sess["awaiting"] = "amount"
        return _reply(sess, say("ask_amount", lang, name=d["name"]))
    if not d.get("type"):
        sess["awaiting"] = "type"
        return _reply(sess, say("ask_type", lang, name=d["name"]))
    sess["awaiting"] = "confirm"
    return _confirm_reply(sess)


def _apply(draft: dict, u: dict) -> None:
    if u.get("customer_name") and u["customer_name"] != draft.get("name"):
        draft.update(name=u["customer_name"], customer_id=None, new_customer=False)
    for src, dst in (("amount_rupees", "amount"), ("entry_type", "type"), ("items", "items"), ("due_date", "due_date"),
                     ("lines", "lines")):
        if u.get(src):
            draft[dst] = u[src]
    if u.get("force_new") and u.get("customer_name"):
        draft.update(customer_id=None, new_customer=True)  # the owner said "naya grahak": never the existing one


def _save(sess: dict, heard: str, quick: bool = False) -> dict:
    d, lang = sess["draft"], sess["lang"]
    new = False
    if not d.get("customer_id"):
        c = ledger.add_customer(d["name"], language=lang)
        d["customer_id"], new = c["id"], True
    entry = ledger.add_entry(d["customer_id"], d["type"], d["amount"], d.get("items"), d.get("due_date"), heard)
    bal = ledger.balance(d["customer_id"])
    customer = ledger.customer_detail(d["customer_id"])
    if bal > 0:
        text = say("saved", lang, name=d["name"], balance=rupees(bal, lang_of(lang)))
    elif bal == 0:
        text = say("saved_clear", lang, name=d["name"])
    else:
        text = say("saved_advance", lang, name=d["name"], balance=rupees(-bal, lang_of(lang)))
    if new:
        text += T["new_customer"][lang_of(lang)]
    if quick:  # nobody said "haan", so say exactly what was written, and how to take it back
        L = lang_of(lang)
        # Nobody looked at a read-back, so say the items too: "(aata 60, cheeni 80)" or "(chips 2 packet)".
        said_items = (", ".join(f"{l['item']} {l['price']}" for l in d["lines"]) if d.get("lines") else d.get("items"))
        text = say("quick_saved", lang, name=d["name"], type=TYPE_BEFORE[L][d["type"]], amount=rupees(d["amount"], L),
                   items=f" ({said_items})" if said_items else "", balance=rupees(max(bal, 0), L)) + (T["new_customer"][L] if new else "") + T["undo_hint"][L]
        sess["quick_saved"] = {"entry_id": entry["id"], "at": time.time(), "new_customer_id": d["customer_id"] if new else None}
    sess.update(draft=None, awaiting=None, options=[])
    return _reply(sess, text, quick=quick, saved={"entry": entry, "balance": bal, "customer": customer,
                                                  "receipt": receipt_text(customer, entry, bal)})


async def handle(sid: str, text: str, language_code: str | None = None) -> dict:
    """One turn. Several entries in one breath ("Ramesh ko 200 aur Sunita ko 100 jama") are taken one at a time:
    the first is read back now, the rest wait, and each starts as soon as the one before is saved or cancelled."""
    sess = session(sid)
    lang = sess["lang"]
    parts = parser.split_entries(text or "") if not sess.get("draft") and parser.count_entries(text or "") > 1 else []
    if len(parts) > 1:
        sess["queue"] = parts[1:]
        out = await _handle(sid, parts[0], language_code)
        return {**out, "reply": say("several", sess["lang"], n=len(parts)) + " " + out["reply"]}
    had_draft = bool(sess.get("draft"))
    if not had_draft:
        sess.pop("queue", None)  # the owner moved on to something else
    out = await _handle(sid, text, language_code)
    if had_draft and not sess.get("draft") and sess.get("queue"):
        sess["from_queue"] = True
        try:
            nxt = await _handle(sid, sess["queue"].pop(0))
        finally:
            sess.pop("from_queue", None)
        out = {**nxt, "saved": nxt.get("saved") or out.get("saved"),
               "reply": f'{out["reply"]} {say("next_entry", sess["lang"] or lang)} {nxt["reply"]}'}
    return out


async def _handle(sid: str, text: str, language_code: str | None = None) -> dict:
    sess = session(sid)
    text = (text or "").strip()
    if not text:
        return _reply(sess, say("not_heard", sess["lang"]))

    sess["turns"] = sess.get("turns", 0) + 1
    sess["quick_candidate"] = False
    # Right after a quick save, "galat" takes it back; "nahi, teen sau" takes it back and re-opens it with 300.
    qs = sess.pop("quick_saved", None)
    if qs and time.time() - qs["at"] < UNDO_WINDOW and parser.is_no(text) and parser.parse_name(text) is None:
        gone = ledger.delete_entry(qs["entry_id"])
        if gone:
            lang = sess["lang"]
            if qs.get("new_customer_id") and not parser.parse_amount(text):
                ledger.delete_customer_if_empty(qs["new_customer_id"])  # a misheard name leaves no junk customer
            new_amount = parser.parse_amount(text)
            if new_amount:
                sess.update(awaiting="confirm", options=[], draft={
                    "name": gone["name"], "customer_id": gone["customer_id"], "new_customer": False, "type": gone["type"],
                    "amount": new_amount, "items": gone.get("items"), "due_date": gone.get("due_date"), "heard": text})
                return _confirm_reply(sess)
            return _reply(sess, say("undone", lang, name=gone["name"],
                                    balance=rupees(max(ledger.balance(gone["customer_id"]), 0), lang_of(lang))), undone=gone)
    rules, ai = await understand(sess, text)
    u = merge(rules, ai)
    if (rules["intent"] == "unclear" and u["intent"] in ("unclear", "customer_query", "entry")
            and not rules.get("customer_name") and not sess.get("awaiting")):
        # Just a name ("Ganesh", "Sunita ji"): if that customer exists, start their entry and ask what happened.
        # (The model may read a bare name as "show Ganesh's account"; at the counter it's the start of an entry.)
        words = [w for w in parser.raw_tokens(text) if w.lower() not in parser.HONORIFIC]
        bare = " ".join(words).strip(" ,.?!")
        if 0 < len(words) <= 3 and bare and any(
                ledger.name_key(bare) in (c["name_key"], c["name_key"].split(" ")[0]) for c in ledger.find_customers(bare)):
            u.update(intent="entry", customer_name=bare)
    # Short replies ("haan", "nahi, 400", "doodhwala") say little about language: keep the conversation's.
    if sess.get("locked_lang"):
        sess["lang"] = sess["locked_lang"]  # the owner picked a screen language: always answer in it
    elif len(parser.tokens(text)) >= 3 or (parser.script_language(text) == "kn-IN" and not parser.is_yes(text)):
        guess = parser.script_language(text)
        # Speech recognition knows the spoken language best; for typed text the word-based guess beats the model,
        # which tends to call Roman-script Hinglish ("is mahine kitna jama hua") English.
        sess["lang"] = lang_of(language_code or guess)
    lang, awaiting = sess["lang"], sess.get("awaiting")
    meta = {"source": u["source"], "item_fixes": u.get("item_fixes") or [], "heard": text, "trace": trace(rules, ai, u)}
    # Quick save needs one complete sentence that BOTH readers understood the same way.
    sess["quick_candidate"] = bool(
        ai and u["intent"] == "entry" and not meta["trace"]["differ"] and not u.get("amount_conflict")
        and not rules.get("self_corrected")  # "200, nahi 300": a sentence that changed its mind is always read back
        and u.get("customer_name") and u.get("amount_rupees") and u.get("entry_type")
        and rules.get("amount_rupees") == ai.get("amount_rupees") and rules.get("entry_type") == ai.get("entry_type"))

    # A different customer's name means a brand-new entry: never carry the old draft's items or amount over.
    draft = sess.get("draft")
    if (draft and draft.get("name") and u.get("customer_name") and u["intent"] in ("entry", "unclear")
            and awaiting not in ("name", "which_customer", "confirm_new_customer")
            and not _same_person(draft["name"], u["customer_name"])):
        sess.update(draft={"name": None, "heard": text}, awaiting=None, options=[])
        awaiting = None

    # Questions the app asked last time take priority over fresh intent guesses.
    if awaiting == "amount_check":
        if u.get("amount_rupees"):
            sess["draft"]["amount"] = u["amount_rupees"]
            return {**_next_question(sess), **meta}
    if awaiting == "which_customer":
        opt = pick_option(text, sess["options"])
        if opt and opt.get("new"):
            sess["draft"].update(customer_id=None, name=opt["name"], new_customer=True)
            sess["options"] = []
            return {**_next_question(sess), **meta}
        if opt:
            sess["draft"].update(customer_id=opt["id"], name=opt["name"])
            sess["options"] = []
            return {**_next_question(sess), **meta}
        if u["intent"] not in ("dues_query", "customer_query", "summary_query", "paid_query", "undo", "reminders", "send_reminders", "cancel") and not u.get("amount_rupees"):
            names = ", ".join(o.get("label", o["name"]) for o in sess["options"])
            return {**_reply(sess, say("which", lang, options=names)), **meta}
    if awaiting == "confirm_new_customer":
        if u["intent"] == "confirm" or parser.is_yes(text):
            sess["draft"]["new_customer"] = True
            d = sess["draft"]
            if d.get("amount") and d.get("type"):  # the one question already read the entry back
                return {**_save(sess, text), **meta}
            return {**_next_question(sess), **meta}
        if parser.is_no(text) and not u.get("customer_name"):
            sess["draft"]["name"] = None
            sess["awaiting"] = "name"
            return {**_reply(sess, say("ask_name", lang)), **meta}
        if u.get("customer_name") and not _same_person(u["customer_name"], sess["draft"]["name"]):
            # "nahi nahi, Ganesh": same entry, different person
            sess["draft"].update(name=u["customer_name"], customer_id=None, new_customer=False)
            _apply(sess["draft"], {k: v for k, v in u.items() if k != "customer_name"})
            sess["awaiting"] = None
            return {**_next_question(sess), **meta}
        if any(u.get(k) for k in ("amount_rupees", "entry_type", "items", "due_date")) and not u.get("customer_name"):
            _apply(sess["draft"], u)  # keep the extra detail, but still need a yes on the new name
            return {**_ask_new_customer(sess), **meta}
    if awaiting == "send_confirm":
        sess["awaiting"] = None
        ids = sess.pop("remind_ids", None)
        asked_again = sess.pop("asked_send_again", False)
        if (u["intent"] == "confirm" and not parser.is_no(text)) or parser.is_yes(text) or _send_yes(text):
            rem = reminders(ids)
            ready = [r for r in rem if r["phone"] and r["consent"]]
            skipped = [r["name"] for r in rem if not (r["phone"] and r["consent"])]
            if ready and reminder_window_open():
                sk = say("send_skipped", lang, names=", ".join(skipped)) if skipped else ""
                return {**_reply(sess, say("send_go", lang, names=", ".join(r["name"] for r in ready), skipped=sk)),
                        **meta, "view": "reminders", "send": ready}
            return {**_reply(sess, say("send_hours" if ready else "reminders_none", lang)), **meta}
        if parser.is_no(text):
            return {**_reply(sess, say("send_cancelled", lang)), **meta}
        if u["intent"] in ("unclear", "confirm") and not u.get("customer_name") and not asked_again:
            # Neither yes nor no (misheard, "2.", a cough): ask once more instead of giving up
            sess.update(awaiting="send_confirm", remind_ids=ids, asked_send_again=True)
            return {**_reply(sess, say("send_again", lang)), **meta}
        if u["intent"] in ("unclear", "confirm"):
            return {**_reply(sess, say("send_cancelled", lang)), **meta}
        awaiting = None  # the owner moved on ("Ramesh ko 200 udhaar"): nothing is sent, and the new request is handled
    if awaiting == "undo_confirm":
        sess["awaiting"] = None
        undo_id, asked_again = sess.pop("undo_id", None), sess.pop("asked_undo_again", False)
        if (u["intent"] == "confirm" and not parser.is_no(text)) or parser.is_yes(text):
            # Remove exactly the entry the question named, even if another was written since
            gone = ledger.delete_entry(undo_id) if undo_id else ledger.undo_last()
            if gone:
                _drop_if_new_and_empty(gone)
                return {**_reply(sess, say("undone", lang, name=gone["name"],
                                           balance=rupees(max(ledger.balance(gone["customer_id"]), 0), lang))),
                        **meta, "undone": gone}
            return {**_reply(sess, say("nothing_to_undo", lang)), **meta}
        if not parser.is_no(text) and u["intent"] in ("unclear", "confirm") and not asked_again:
            sess.update(awaiting="undo_confirm", undo_id=undo_id, asked_undo_again=True)  # misheard: ask once more
            return {**_reply(sess, say("undo_again", lang)), **meta}
        if parser.is_no(text) or u["intent"] in ("unclear", "confirm", "cancel"):
            return {**_reply(sess, say("undo_kept", lang)), **meta}
        awaiting = None  # the owner moved on to something else: nothing is removed
    if awaiting in ("amount", "type", "name") and sess.get("draft") and u["intent"] in ("entry", "correct", "unclear"):
        if awaiting == "name" and not u.get("customer_name") and u["intent"] == "unclear":
            u["customer_name"] = text.strip(" ।.?")
        _apply(sess["draft"], u)
        return {**_next_question(sess), **meta}

    intent = u["intent"]
    if intent in ("cancel", "unclear") and not sess.get("draft") and parser._has(text, parser.WRONG) \
            and not parser.parse_amount(text) and parser.parse_name(text) is None:
        intent = "undo"  # a late "galat" / "wrong": offer to remove the last entry (it still asks before removing)
    if intent == "multiple":
        return {**_reply(sess, say("one_at_a_time", lang, name=u.get("customer_name") or "")), **meta}
    if intent == "confirm" and sess.get("draft") and awaiting == "confirm":
        return {**_save(sess, sess["draft"].get("heard", text)), **meta}
    if intent == "confirm" and sess.get("draft"):
        # A yes that isn't answering a read-back (e.g. after a balance question) never saves silently.
        return {**_next_question(sess), **meta}
    if intent == "cancel" and sess.get("draft"):
        sess.update(draft=None, awaiting=None, options=[])
        return {**_reply(sess, say("cancelled", lang)), **meta}
    if intent in ("entry", "correct") and (u.get("amount_rupees") or u.get("entry_type") or u.get("customer_name")):
        if intent == "entry" and u.get("customer_name") and (not sess.get("draft") or awaiting != "confirm"):
            sess["draft"] = {"name": None, "heard": text}
        sess["draft"] = sess.get("draft") or {"name": None, "heard": text}
        _apply(sess["draft"], u)
        if u.get("amount_conflict"):
            a, b = u["amount_conflict"]
            sess["awaiting"] = "amount_check"
            return {**_reply(sess, say("amount_check", lang, a=rupees(a, lang), b=rupees(b, lang))), **meta}
        return {**_next_question(sess), **meta}
    if intent in ("dues_query", "customer_query", "summary_query", "paid_query", "undo", "reminders", "send_reminders") and awaiting == "confirm":
        sess["awaiting"] = None  # the read-back is stale now; it must be heard again before saving
    if intent == "dues_query":
        owing = [c for c in ledger.customers_with_balance() if c["balance"] > 0]
        if not owing:
            return {**_reply(sess, say("dues_none", lang)), **meta, "view": "dues"}
        top = ", ".join(f"{c['name']} {rupees(c['balance'], lang)}" for c in owing[:5])
        total = sum(c["balance"] for c in owing)
        return {**_reply(sess, say("dues", lang, count=len(owing), total=rupees(total, lang), top=top)), **meta,
                "view": "dues", "dues": owing}
    if intent == "paid_query":
        rep = ledger.payments(u.get("period") or "all")
        period = PERIOD_WORDS[lang][rep["period"]]
        if not rep["payers"]:
            return {**_reply(sess, say("paid_none", lang, period=period)), **meta, "view": "dues"}
        lst = ", ".join(f"{p['name']} {rupees(p['paid'], lang)}" for p in rep["payers"][:5])
        cl = say("paid_cleared", lang, names=", ".join(p["name"] for p in rep["cleared"][:5])) if rep["cleared"] else ""
        return {**_reply(sess, say("paid", lang, period=period, count=len(rep["payers"]), list=lst, cleared=cl)),
                **meta, "view": "dues", "payments": rep}
    if intent == "summary_query":
        tot = ledger.totals(u.get("period") or "month")
        period = PERIOD_WORDS[lang][tot["period"]]
        money = {"jama": rupees(tot["jama"], lang), "udhaar": rupees(tot["udhaar"], lang),
                 "jn": tot["jama_count"], "un": tot["udhaar_count"],
                 "jn_txt": f"{tot['jama_count']} entr{'y' if tot['jama_count'] == 1 else 'ies'}",
                 "un_txt": f"{tot['udhaar_count']} entr{'y' if tot['udhaar_count'] == 1 else 'ies'}"}
        focus = u.get("entry_type")
        if not tot["jama_count"] and not tot["udhaar_count"]:
            text = say("summary_none", lang, period=period)
        elif focus == "jama":
            other = T["summary_jama_other"][lang].format(**money) if tot["udhaar_count"] else ""
            text = say("summary_jama", lang, period=period, other=other, **money)
        elif focus == "udhaar":
            other = T["summary_udhaar_other"][lang].format(**money) if tot["jama_count"] else ""
            text = say("summary_udhaar", lang, period=period, other=other, **money)
        else:
            text = say("summary_both", lang, period=period, **money)
        return {**_reply(sess, text), **meta, "view": "summary", "summary": tot}
    if intent == "customer_query":
        matches = ledger.find_customers(u.get("customer_name") or "")
        if not matches:
            return {**_reply(sess, say("unknown_customer", lang, name=u.get("customer_name") or "")), **meta}
        twins = [m for m in matches if m["name_key"] == matches[0]["name_key"]]
        if len(twins) > 1:  # two customers with the very same name: say both
            lst = ", ".join(f'{ORDINAL[lang_of(lang)][min(i, 2)]} {rupees(max(ledger.balance(m["id"]), 0), lang_of(lang))}'
                            for i, m in enumerate(twins))
            return {**_reply(sess, say("customer_twins", lang, count=len(twins), name=twins[0]["name"], list=lst)), **meta}
        if len(matches) > 1:
            # "Ramesh ka hisaab" with Ramesh and Ramesh doodhwala: say both, open the one whose name was said exactly
            lst = ", ".join(f'{m["name"]} {rupees(max(ledger.balance(m["id"]), 0), lang_of(lang))}' for m in matches[:3])
            c = ledger.customer_detail(matches[0]["id"])
            return {**_reply(sess, say("customer_twins", lang, count=len(matches[:3]), name=u.get("customer_name") or matches[0]["name"],
                                       list=lst)), **meta, "view": "customer", "customer": c}
        c = ledger.customer_detail(matches[0]["id"])
        last = ""
        if c["entries"]:
            e = c["entries"][0]
            last = T["customer_last"][lang].format(amount=rupees(e["amount"], lang), type=TYPE[lang][e["type"]])
        return {**_reply(sess, say("customer", lang, name=c["name"], balance=rupees(max(c["balance"], 0), lang), last=last)),
                **meta, "view": "customer", "customer": c}
    if intent == "undo":
        last = ledger.recent_entries(1)
        name = u.get("customer_name")
        if name and not parser.is_everyone(name):
            # "Sunita ki entry hatao": Sunita's latest entry, even if someone else's was written after it
            ids = {m["id"] for m in ledger.find_customers(name)}
            last = [e for e in ledger.recent_entries(200) if e["customer_id"] in ids][:1]
            if not ids:
                return {**_reply(sess, say("unknown_customer", lang, name=name)), **meta}
        if not last:
            return {**_reply(sess, say("nothing_to_undo", lang)), **meta}
        e = last[0]
        sess["awaiting"], sess["undo_id"] = "undo_confirm", e["id"]
        return {**_reply(sess, say("undo_confirm", lang, name=e["name"], amount=rupees(e["amount"], lang),
                                   type=TYPE[lang][e["type"]])), **meta}
    if intent == "send_reminders" and u.get("customer_name") and not parser.is_everyone(u["customer_name"]):
        # "Sunita ko reminder bhejo": only Sunita, even if she isn't due yet, as long as she owes something
        matches = ledger.find_customers(u["customer_name"])
        if not matches:
            return {**_reply(sess, say("unknown_customer", lang, name=u["customer_name"])), **meta}
        owing = [m for m in matches if ledger.balance(m["id"]) > 0]  # "Ramesh": every Ramesh who owes, each named in the question
        if not owing:
            return {**_reply(sess, say("nothing_owed", lang, name=matches[0]["name"])), **meta}
        rem = reminders([m["id"] for m in owing])
        ready = [r for r in rem if r["phone"] and r["consent"]]
        if not ready:
            return {**_reply(sess, say("send_none_ready", lang, names=", ".join(r["name"] for r in rem))), **meta,
                    "view": "reminders", "reminders": rem}
        if not reminder_window_open():
            return {**_reply(sess, say("send_hours", lang)), **meta, "view": "reminders", "reminders": rem}
        sess["awaiting"], sess["remind_ids"] = "send_confirm", [r["customer_id"] for r in ready]
        if len(ready) == 1:
            text = say("send_ask_one", lang, names=ready[0]["name"], balance=rupees(ready[0]["balance"], lang_of(lang)))
        else:
            text = say("send_ask", lang, count=len(ready), names=", ".join(
                f'{r["name"]} {rupees(r["balance"], lang_of(lang))}' for r in ready))
        return {**_reply(sess, text), **meta, "view": "reminders", "reminders": rem}
    if intent == "send_reminders":
        sess.pop("remind_ids", None)
        rem = reminders()
        if not rem:
            return {**_reply(sess, say("reminders_none", lang)), **meta, "view": "reminders", "reminders": []}
        ready = [r for r in rem if r["phone"] and r["consent"]]
        if not ready:
            return {**_reply(sess, say("send_none_ready", lang, names=", ".join(r["name"] for r in rem))), **meta,
                    "view": "reminders", "reminders": rem}
        if not reminder_window_open():
            return {**_reply(sess, say("send_hours", lang)), **meta, "view": "reminders", "reminders": rem}
        sess["awaiting"] = "send_confirm"   # messages go out in the owner's name: a spoken yes first
        return {**_reply(sess, say("send_ask", lang, count=len(ready), names=", ".join(r["name"] for r in ready))),
                **meta, "view": "reminders", "reminders": rem}
    if intent == "reminders":
        due = ledger.due_customers()
        if not due:
            return {**_reply(sess, say("reminders_none", lang)), **meta, "view": "reminders", "reminders": []}
        return {**_reply(sess, say("reminders", lang, count=len(due), names=", ".join(c["name"] for c in due))),
                **meta, "view": "reminders", "reminders": reminders()}
    if sess.get("draft") and awaiting == "confirm":
        return {**_confirm_reply(sess), **meta}
    return {**_reply(sess, say("unclear", lang)), **meta}


SEND_YES = {"bhejo", "bhej", "bhejna", "bhejiye", "do", "de", "भेजो", "भेज", "भेजिए", "दो", "दे", "पाठवा", "पाठव", "pathva", "पाठा",
            "send", "it", "them", "ಕಳಿಸು", "ಕಳಿಸಿ", "kalisu", "kalisi", "करो", "karo"}


def _send_yes(text: str) -> bool:
    """A yes to "send the reminders?" may name the action: "हो, पाठवा", "haan bhej do", "ಹೌದು ಕಳಿಸು", "bhejo"."""
    toks = parser.tokens(text)
    if not toks or len(toks) > 4 or parser.is_no(text):
        return False
    weak = {"do", "दो", "de", "दे", "hai", "है", "ji", "जी", "karo", "करो", "kar", "कर", "lo", "लो", "it", "them"}
    strong = {"bhejo", "भेजो", "पाठवा", "पाठा", "pathva", "send", "ಕಳಿಸು", "ಕಳಿಸಿ", "kalisu", "kalisi", "bhejiye", "भेजिए"}
    return all(t in parser.YES_WORDS or t in SEND_YES for t in toks) and any(
        (t in parser.YES_WORDS and t not in weak) or t in strong for t in toks)


def reminder_window_open(now=None) -> bool:
    """Reminders go out 8 am - 7 pm only (the RBI fair-practice hours, adopted voluntarily), shop time."""
    return 8 <= (now or clock.now()).hour < 19


def reminders(ids: list[int] | None = None) -> list[dict]:
    """Everyone due today or earlier (or the customers asked for by name, if they owe anything),
    with a ready-to-send message in the customer's language."""
    out = []
    chosen = [c for c in ledger.customers_with_balance() if c["id"] in ids and c["balance"] > 0] if ids else None
    for c in (chosen if ids else ledger.due_customers()):
        text = reminder_text(c)
        out.append({"customer_id": c["id"], "name": c["name"], "balance": c["balance"], "due_date": c["due_date"],
                    "phone": c["phone"], "consent": bool(c["reminder_consent"]), "language": lang_of(c["language"]),
                    "text": text})
    return out
