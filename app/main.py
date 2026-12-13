"""Voice turn pipeline: audio -> transcript (Sarvam) -> understanding + reply (Claude) -> speech (Sarvam)."""
import hmac
import ipaddress
import json
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app import brain, khata, ledger, speech  # noqa: E402
from app.tracks import load_tracks  # noqa: E402

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
SAY_DIR = Path(__file__).resolve().parent.parent / "say-khata"  # the "Say Khata" front end, same files as on Vercel

app = FastAPI(title="Khata Dost")


# Any front end may call this API (e.g. a second UI built on Emergent). There are no cookies or logins to protect;
# public endpoints are rate-limited and reset needs the PIN.
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


@app.middleware("http")
async def _revalidate_static(request: Request, call_next):
    # Browsers must re-check the UI files on each load, so nobody runs a stale mix of old and new scripts.
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.on_event("startup")
def _seed_if_empty():
    # A fresh install (e.g. `docker compose up`) opens on a small demo khata instead of an empty screen.
    if not ledger.customers_with_balance():
        ledger.reset_demo()


@app.get("/api/config")
def config():
    tracks = load_tracks()
    return {
        "tracks": {k: {"title": t["title"], "greeting": t["greeting"]} for k, t in tracks.items()},
        "speech": speech.speech_enabled(),
        "llm": brain.provider() if brain.llm_enabled() else None,
        "shop": khata.SHOP,
        "locked": bool(os.getenv("OWNER_KEY")),  # the owner's screens need ?key=… on this server
    }


@app.get("/api/ping")
def ping(response: Response):
    """Lets the fixed demo link on GitHub Pages check that this server is up before sending a judge here."""
    response.headers["Access-Control-Allow-Origin"] = "https://blop77.github.io"
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}


@app.post("/api/turn")
async def turn(
    request: Request,
    track: str = Form(...),
    history: str = Form("[]"),
    text: str | None = Form(None),
    audio: UploadFile | None = File(None),
):
    _owner(request)
    _limit(request, "starter", 20)
    tracks = load_tracks()
    if track not in tracks:
        raise HTTPException(404, f"unknown track {track!r}")
    cfg = tracks[track]

    language_code = None
    if audio is not None:
        try:
            stt = await speech.transcribe(await audio.read(), audio.filename or "audio.webm", audio.content_type or "audio/webm")
        except RuntimeError as e:
            raise HTTPException(400, str(e))
        text, language_code = stt["transcript"], stt["language_code"]
    if not text or not text.strip():
        raise HTTPException(400, "didn't catch that - try again")

    result = await brain.respond(cfg, json.loads(history), text, language_code)
    tts_lang = language_code if language_code in brain.LANGUAGE_NAMES else cfg.get("default_language", "en-IN")

    # Speech is fetched separately from /api/tts so the text shows up without waiting on audio.
    return {
        "transcript": text,
        "language_code": language_code,
        "reply": result["reply"],
        "fields": result["fields"],
        "done": result["done"],
        "tts_language": tts_lang,
    }


# --- Khata Dost ----------------------------------------------------------------------------

_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def _owner(request: Request) -> None:
    """The ledger, customers' phone numbers and the paid speech/AI calls are the shop owner's.
    With OWNER_KEY set, they need the key (?key=… or an X-Owner-Key header); without it the app stays open,
    so `docker compose up` works with no setup. Customers' own pages (/api/khata/c/{token}) never need it."""
    need = os.getenv("OWNER_KEY")
    if not need:
        return
    got = request.headers.get("x-owner-key") or request.query_params.get("key") or ""
    if not hmac.compare_digest(got.encode(), need.encode()):
        raise HTTPException(401, "owner key needed - open the shop's own link")


def _visitor_ip(request: Request) -> str:
    host = request.client.host if request.client else "?"
    # Trust Cloudflare's visitor header only when the request really came through the local tunnel.
    if host in ("127.0.0.1", "::1"):
        return request.headers.get("cf-connecting-ip", host)
    # Behind a hosting proxy (Render) every request arrives from a private address. The proxy appends the real
    # visitor as the LAST X-Forwarded-For entry; earlier entries are whatever the visitor sent, so ignore them.
    try:
        private = ipaddress.ip_address(host).is_private
    except ValueError:
        private = False
    xff = request.headers.get("x-forwarded-for")
    if private and xff:
        return xff.split(",")[-1].strip() or host
    return host


def _limit(request: Request, bucket: str, per_minute: int) -> None:
    """Small in-memory rate limit, per visitor, so a public demo link can't run up the speech and AI bills."""
    ip = _visitor_ip(request)
    q, now = _hits[(ip, bucket)], time.monotonic()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= per_minute:
        raise HTTPException(429, "थोड़ा रुकिए - too many requests, try again in a minute")
    q.append(now)


@app.post("/api/stt")
async def stt_only(request: Request, audio: UploadFile = File(...), ui_lang: str | None = Form(None)):
    """Speech to text only, for the "Khata" wake word in browsers without their own speech recognition.
    The page sends short clips it heard and checks the words itself; nothing is saved here."""
    _owner(request)
    _limit(request, "stt", 20)
    data = await audio.read()
    if len(data) < 1500:
        return {"transcript": "", "language_code": None}
    if len(data) > 400_000:  # a wake phrase is a few seconds; refuse long recordings
        raise HTTPException(413, "clip too long")
    try:
        hint = "kn-IN" if ui_lang == "kn-IN" else "unknown"
        return await speech.transcribe(data, audio.filename or "audio.webm", audio.content_type or "audio/webm", hint)
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        print(f"stt-only failed: {type(e).__name__}: {e}", flush=True)
        return {"transcript": "", "language_code": None, "stt_error": True}


@app.post("/api/khata/turn")
async def khata_turn(
    request: Request,
    session: str = Form(...),
    text: str | None = Form(None),
    audio: UploadFile | None = File(None),
    ui_lang: str | None = Form(None),
    quick: str | None = Form(None),
):
    """One spoken (or typed) turn of the ledger conversation. ui_lang (hi-IN / en-IN) is the screen language,
    used as the starting reply language until the owner's own speech says otherwise."""
    _owner(request)
    _limit(request, "turn", 30)
    khata.lock_language(session, ui_lang)
    if quick is not None:
        khata.set_quick(session, quick != "0")
    if text and len(text) > 500:
        raise HTTPException(413, "too long - say one entry at a time")
    language_code, t0 = None, time.perf_counter()
    if audio is not None:
        data = await audio.read()
        if len(data) < 1500:  # a tap with no speech
            return {**khata.session_reply(session, "not_heard"), "transcript": ""}
        try:
            # The ಕನ್ನಡ screen tells speech-to-text to expect Kannada: auto-detect often misses it, especially
            # from someone who doesn't speak it natively. Hindi/English screens keep auto-detect for mixed speech.
            hint = "kn-IN" if ui_lang == "kn-IN" else "unknown"
            stt = await speech.transcribe(data, audio.filename or "audio.webm", audio.content_type or "audio/webm", hint)
        except RuntimeError as e:
            raise HTTPException(400, str(e))
        except Exception as e:
            # Never answer 5xx here: Cloudflare replaces those with an HTML page the app can't read.
            # Tell the owner to say it again (in their language) and keep the real reason in the log.
            print(f"speech-to-text failed: {type(e).__name__}: {e}", flush=True)
            return {**khata.session_reply(session, "not_heard"), "transcript": "", "stt_error": True}
        text, language_code = stt["transcript"], stt["language_code"]
    stt_ms = int((time.perf_counter() - t0) * 1000)
    result = await khata.handle(session, text or "", language_code)
    return {**result, "transcript": text or "", "language_code": language_code,
            "timing_ms": {"speech_to_text": stt_ms if audio else 0, "total": int((time.perf_counter() - t0) * 1000)}}


@app.get("/api/khata/ledger")
def khata_ledger(request: Request):
    _owner(request)
    customers = ledger.customers_with_balance()
    return {
        "shop": khata.SHOP,
        "customers": customers,
        "total_due": sum(c["balance"] for c in customers if c["balance"] > 0),
        "recent": ledger.recent_entries(15),
        "today": ledger.totals("today"),  # for the day's summary card: udhaar and jama given today, with counts
        "reminders": khata.reminders(),
        "reminder_window_open": khata.reminder_window_open(),
    }


@app.get("/api/khata/customer/{customer_id}/share")
def khata_customer_share(request: Request, customer_id: int):
    """The shop side: the customer's private page link, for the QR code at the counter."""
    _owner(request)
    _limit(request, "share", 60)
    token = ledger.share_token(customer_id)
    if not token:
        raise HTTPException(404, "no such customer")
    return {"token": token, "path": f"/c.html?t={token}"}


@app.get("/api/khata/customer/{customer_id}/qr.png")
def khata_customer_qr(request: Request, customer_id: int):
    import io
    import segno
    _owner(request)
    _limit(request, "share", 60)
    token = ledger.share_token(customer_id)
    if not token:
        raise HTTPException(404, "no such customer")
    # Behind Render/Cloudflare the public scheme and host arrive as forwarded headers.
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    buf = io.BytesIO()
    segno.make(f"{proto}://{host}/c.html?t={token}", error="m").save(
        buf, kind="png", scale=6, border=2, dark="#0a0d18", light="#ffffff")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/api/khata/c/{token}")
def khata_customer_page(request: Request, token: str):
    """The customer side: read-only balance for whoever holds the private link."""
    _limit(request, "customer_page", 60)
    view = ledger.customer_view(token)
    if not view:
        raise HTTPException(404, "link not valid")
    return {**view, "shop": khata.SHOP}


@app.get("/api/khata/customer/{customer_id}")
def khata_customer(request: Request, customer_id: int):
    _owner(request)
    c = ledger.customer_detail(customer_id)
    if not c:
        raise HTTPException(404, "no such customer")
    return c


@app.post("/api/khata/customer/{customer_id}")
def khata_update_customer(request: Request, customer_id: int, phone: str | None = Form(None), language: str | None = Form(None),
                          consent: bool | None = Form(None)):
    """Owner adds a phone number, the customer's language, or records the customer's yes/no to reminders."""
    _owner(request)
    _limit(request, "customer", 30)
    fields = {k: v for k, v in {"phone": phone, "language": language, "reminder_consent": consent}.items() if v is not None}
    c = ledger.update_customer(customer_id, **fields)
    if not c:
        raise HTTPException(404, "no such customer")
    return c


@app.post("/api/khata/reset-demo")
def khata_reset_demo(request: Request, pin: str | None = Form(None)):
    """Reloads the demo khata. On a public link, set RESET_PIN so visitors can't wipe it."""
    _limit(request, "reset", 5)
    need = os.getenv("RESET_PIN")
    if need and pin != need:
        raise HTTPException(403, "PIN required")
    ledger.reset_demo()
    khata.SESSIONS.clear()
    return {"ok": True}


@app.get("/api/tts")
async def tts(request: Request, text: str, lang: str = "en-IN"):
    if not speech.speech_enabled():
        raise HTTPException(503, "SARVAM_API_KEY not set")
    _owner(request)
    _limit(request, "tts", 40)
    if len(text) > 400:  # ledger replies and reminders are short; don't let a public link synthesize essays
        raise HTTPException(413, "text too long")
    return StreamingResponse(speech.stream_speech(text, lang), media_type="audio/mpeg")


# The home page is "Say Khata", the same front end as the live Vercel link, so `docker compose up` shows what the
# video shows. The earlier Khata Dost screen stays at /classic; customer pages (/c.html) and /starter.html are unchanged.
@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/say/" if SAY_DIR.is_dir() else "/classic")


@app.get("/classic", include_in_schema=False)
def classic():
    return FileResponse(WEB_DIR / "index.html")


if SAY_DIR.is_dir():
    app.mount("/say", StaticFiles(directory=SAY_DIR, html=True), name="say")
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
