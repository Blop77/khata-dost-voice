<div align="center">

# Khata Dost · बोलो, खाता लिखो

**A voice ledger for kirana udhaar.** Say the entry while you serve. It reads it back and saves only when you say **"haan"**.

[![Live app](https://img.shields.io/badge/Live_app-khata--dost--voice.vercel.app-111?style=for-the-badge&logo=vercel)](https://khata-dost-voice.vercel.app)
[![Demo video](https://img.shields.io/badge/Demo-2:47-ff0000?style=for-the-badge&logo=youtube&logoColor=white)](https://youtu.be/ZpQHA0AzN1M)
[![Pitch deck](https://img.shields.io/badge/Pitch_deck-PPTX-f2c14e?style=for-the-badge&logo=microsoftpowerpoint&logoColor=black)](docs/Khata_Dost_pitch.pptx)
[![Pitch deck PDF](https://img.shields.io/badge/Pitch_deck-PDF-f2c14e?style=for-the-badge&logo=adobeacrobatreader&logoColor=black)](docs/Khata_Dost_pitch.pdf)

[![check](https://github.com/Blop77/khata-dost-voice/actions/workflows/check.yml/badge.svg)](https://github.com/Blop77/khata-dost-voice/actions/workflows/check.yml)
![tests](https://img.shields.io/badge/tests-205_passing-4cc38a)
![languages](https://img.shields.io/badge/speaks-Hindi_·_Hinglish_·_Marathi_·_Kannada_·_English-555)
![keys](https://img.shields.io/badge/API_keys_needed-none-4cc38a)

<img src="docs/img/say-khata.jpg" alt="Say Khata: a glowing triangle on a black stage, with today's udhaar and jama entries on the right" width="820">

*Built for **India Runs on Voice** (Scaler × Wispr Flow) · theme: small business · built solo, dictated with Wispr Flow*

</div>

---

## For judges, in 60 seconds

| | |
|---|---|
| **The problem** | Kirana owners give credit (udhaar) many times a day with both hands busy and a customer waiting. Paper entries get skipped; dues get lost. UPI never sees money that *wasn't* paid. |
| **The product** | A fully spoken loop: say the entry → hear it read back → say "haan" → saved, balance spoken, receipt in the customer's language. |
| **Try it now** | Open the [live app](https://khata-dost-voice.vercel.app) in Chrome, allow the mic, say **"Khata"**, then *"रमेश को ढाई सौ का उधार"*. The demo has two Rameshes, so it asks which one: say *"पहले वाले"*, then *"हाँ"*. |
| **Run it yourself** | `docker compose up --build` → http://localhost:8000. No keys needed. |
| **Why trust it** | The AI never speaks a number; a rule parser cross-checks every amount; nothing saves without a fresh spoken yes. [Details ↓](#why-you-can-trust-the-numbers) |
| **What's not real yet** | WhatsApp Business API sending, login, multiple shops. [Full list ↓](#what-is-real-and-what-is-not) |

**Backup link:** https://blop77.github.io/khata-dost-voice/ checks that the demo server is up and forwards you to it; if it is down, it shows the video and how to run the app yourself. The hosted demo runs on a free server, so after it has been idle it restarts and reloads the demo khata.

## Run it (one command, no keys needed)

```bash
docker compose up --build
```

Open **http://localhost:8000**: it opens Say Khata, the same screen as the live link (the earlier screen is at `/classic`). It starts on a small labelled demo khata (Ramesh, Sunita, Ganesh).

With no keys it still works end to end:
- **Speak** in Chrome (it uses the browser's own speech recognition), or **type** in the box, or tap an example chip.
- Understanding runs on the built-in rule parser (Hindi, Hinglish, Kannada, basic Marathi).
- Replies are spoken with the phone's or laptop's own voice.

The top bar says which mode is active ("key not set" when a key is missing). CI starts this exact container with no keys on every push and checks that the main screen loads and that a typed Hindi entry is understood.

### Optional keys, for the full voice experience

Put them in a `.env` file next to `docker-compose.yml`, or export them in your shell:

| Variable | What it turns on |
|---|---|
| `SARVAM_API_KEY` | Sarvam `saaras:v4` speech-to-text (auto-detects the language) and `bulbul:v3` streaming voice replies |
| `OPENAI_API_KEY` (with `LLM_PROVIDER=openai`) | An AI reader that runs alongside the rule parser and cross-checks it. Set `OPENAI_MODEL` to choose the model; the default is `gpt-4.1-mini` |
| `ANTHROPIC_API_KEY` (with `LLM_PROVIDER=claude`) | The same, using Claude |
| `SHOP_NAME` | Shop name used in receipts and reminders (default: Sharma Store) |

Without Docker: `pip install -r requirements.txt && uvicorn app.main:app --port 8000`.

## Try these

| Say | What happens |
|---|---|
| रमेश को ढाई सौ का उधार, आटा 5 किलो, सोमवार तक | Red UDHAAR card, read back: "Ramesh, उधार 250 रुपये… लिख दूँ?" |
| हाँ | Saved. "Ramesh का कुल बाकी 750 रुपये।" The customer receipt appears with a WhatsApp button |
| Sunita ne 300 jama kiya → nahi, 400 | Only the amount changes, then it reads back again |
| Rmesh ko 50 ka udhaar | Two Rameshes, so it asks "कौन से? Ramesh, Ramesh doodhwala" |
| Mohan ko 2 packet chicks, 40 rupaye udhaar | Asks to confirm a new customer and corrects "chicks → chips" on screen |
| किस किस का पैसा बाकी है? | Speaks the top five who owe the most, and the total |
| aaj kisko yaad dilana hai | Lists who is due today, each with a polite message in that customer's language |
| इस महीने कितना जमा हुआ? / How much did I receive this month? | Speaks the totals received and given on credit today, this week, this month or so far (numbers from the ledger) |
| पिछली entry हटाओ → हाँ | Asks first, then removes the last entry (kept for audit) |
| रमेशला अडीचशे उधार | Marathi: "Ramesh, उधार 250 रुपये. लिहू का?" |
| ರಮೇಶ್‌ಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ → ಹೌದು | Kannada: "Ramesh, ಸಾಲ 250 ರೂಪಾಯಿ. ಬರೆಯಲಾ?", then saved. ಸುನೀತಾ ಮುನ್ನೂರು ಕಟ್ಟಿದರು is a payment |

**हिन्दी / EN switch** (top right) changes all screen text and the starting reply language. The app still answers in whatever language you speak, and English works without keys too ("Sunita paid 400", "Who owes me money?").

**Hands-free answers** are on by default. After every question the app asks ("किसके नाम लिखूँ?", "लिख दूँ?"), the mic opens on its own for 3 to 5 seconds, so an entry takes one tap.

**Several entries in one breath** ("Ramesh ko 200 udhaar aur Sunita ko 100 jama") are read back and saved one at a time.

**Quick save** (in Settings) is off by default. When the owner turns it on, a routine entry (both readers agree, known customer, usual amount, under ₹2,000) is saved in one sentence, and "ग़लत" takes it back.

## Why you can trust the numbers

A ledger is money, so the design is built around not getting amounts wrong:

1. **Nothing is saved until the owner hears the entry and says yes** (unless the owner turns on Quick save). A stray "haan" after some other question never saves an old draft; the app reads the entry back again first.
2. **The AI never speaks a number.** It only extracts the entry. Spoken amounts and balances come from the draft and the SQLite database, through fixed templates.
3. **Two independent readers (when an AI key is set).** The rule parser (`app/parser.py`) and the AI both read every sentence. With no key, the rule parser works alone. If they disagree on the amount, the app asks ("7 रुपये या 60 रुपये? फिर से रकम बोलिए").
4. **Big amounts are also read digit by digit** ("7200 रुपये, यानी 7 2 0 0").
5. **Names match across scripts and spellings** (रमेश = Ramesh = Rmesh). If more than one customer matches, the app asks which one. A new name must be confirmed before it is used.
6. **Misheard items are corrected** against a kirana catalogue, and the correction is shown on screen.
7. **Undo always asks first.** Deleted entries are soft-deleted and kept for audit.

## Reminders, consent and privacy

- Reminders read as an **account statement from the shop**, not a collection notice. WhatsApp's policy bans debt collection.
- They go only to customers whose consent is recorded **with a timestamp**, and only between **8 am and 7 pm**.
- Each message is written in the customer's language (Hindi, Marathi, Kannada or English) and ends with how to stop the messages. The owner turns consent off when a customer asks.
- **Owner key.** Set `OWNER_KEY` on a public server and the ledger, customers' phone numbers, and the paid speech and AI calls need it. The owner opens their link once as `…/?key=YOUR_KEY`; the phone remembers it and drops it from the address bar. Customers' own pages (from the QR) never need it. Left unset, the app stays open, so `docker compose up` works with no setup.
- On a public link, set `RESET_PIN` so visitors can't reset the demo khata. Public endpoints are rate-limited per visitor.
- Not built yet: owner login (phone OTP) and several shops per server; one server is one shop.
- The only data stored is name, phone, language, amounts, items, due dates and the sentence that was heard. Audio is not stored.

## What is real and what is not

| Working end to end | Simulated or not built yet |
|---|---|
| Voice entry, read-back, spoken yes, corrections, undo, balances, dues, reminders (Hindi, Hinglish, Marathi, Kannada, English) | Sending through the WhatsApp Business API. The prototype opens a WhatsApp share link and offers the voice note as an MP3 |
| Customer receipts in the customer's language, consent log, 8 am–7 pm rule | Reply templates for languages beyond Hindi, Marathi, Kannada and English |
| Keyless mode, one-command Docker start, 205 automated tests, CI | Login, multiple shops or staff, offline queue, backups |

Demo customers are synthetic. The ledger is a single-shop SQLite file (`/data/khata.db` in Docker).

## How it works

```
mic ─▶ Sarvam saaras STT (or browser speech) ─▶ rule parser ─┐
                                                              ├─▶ merge + cross-check ─▶ conversation state ─▶ SQLite ledger
                               AI extraction (JSON schema) ───┘            │
                                                                           ▼
                                  reply from templates + DB numbers ─▶ Sarvam bulbul streaming TTS (or device voice)
```

| File | What it does |
|---|---|
| `app/parser.py` | Keyless understanding: Indian number words (ढाई सौ, dedh hazaar, saadhe teen sau, अडीचशे), names, udhaar/jama, due dates, item correction |
| `app/ledger.py` | Customers and entries in SQLite, cross-script name matching, balances, undo, who is due |
| `app/khata.py` | The conversation: draft, follow-up questions, read-back, save on yes, receipts, reminders |
| `app/main.py` | FastAPI routes, rate limits for public links, keyless start |
| `say-khata/` | **Say Khata**, the main UI (home page `/`, and the Vercel link): one glowing mark, the "Khata" wake word |
| `web/` | The earlier Khata Dost UI, now at `/classic`, the customer page `/c.html`, and the original voice starter at `/starter.html` |
| `tests/` | Keyless tests for parsing and the conversation (`pytest`) |
| `docs/` | Pitch deck: `Khata_Dost_pitch.pptx` (built by `make_pptx.js`) and the same deck as `Khata_Dost_pitch.pdf`; the demo script |

## What was built when

- **Round 1 (Nov 2026):** a generic voice pipeline written for this hackathon: Sarvam STT, LLM extraction, Sarvam streaming TTS. That is `app/speech.py`, `app/brain.py`, `app/tracks.py`, `tracks/` and the old UI now at `/starter.html` (about 480 lines).
- **Round 2 (27–30 Nov):** everything that makes this Khata Dost, about 2,000 lines. That is the rule parser, the ledger, the conversation engine, the trust checks, the new UI and motion, reminders and consent, Docker, CI and the tests. `git log` shows each step.

Built solo. The code and prompts were dictated with **Wispr Flow**.
