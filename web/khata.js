// Khata Dost front end: one tap to speak, read-back, then "haan" (heard automatically in hands-free mode).
const $ = (id) => document.getElementById(id);
// The shop owner's key, when this server asks for one (OWNER_KEY): opened once as ?key=…, then remembered on
// this phone and taken out of the address bar so it isn't shared by accident. Customer pages never need it.
const OWNER_KEY = (() => {
  const q = new URLSearchParams(location.search);
  let k = q.get("key");
  try { if (k) localStorage.setItem("khata-key", k); else k = localStorage.getItem("khata-key"); } catch (e) { /* private mode */ }
  if (q.has("key")) { q.delete("key"); window.history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash); }
  return k || "";
})();
const K = (u) => (OWNER_KEY ? u + (u.includes("?") ? "&" : "?") + "key=" + encodeURIComponent(OWNER_KEY) : u);
const SESSION = (crypto.randomUUID && crypto.randomUUID()) || String(Date.now() + Math.random());
const BCP = { "hi-IN": "hi-IN", "mr-IN": "mr-IN", "en-IN": "en-IN", "kn-IN": "kn-IN" };
let config = { speech: false, llm: null };
const UI_CODE = { hi: "hi-IN", en: "en-IN", kn: "kn-IN" };  // screen language -> reply/speech language
let state = { lang: UI_CODE[window.I18N && window.I18N.lang] || "hi-IN", awaiting: null, busy: false };
let rec = null; // active recording
const I = window.I18N || { lang: "hi", t: (k) => k, set() {}, apply() {} };
const t = (k, v) => I.t(k, v);
let SESSION_ID = SESSION;
const Motion = window.Motion || { on: false, intro() {}, say: (el, t) => (el.textContent = t), draft: (c, a, v) => (a.textContent = v ? "₹" + v : "₹ ?"),
  saved: (c, s, done) => done && done(), number: (el, v, p = "") => (el.textContent = p + "₹" + Number(v).toLocaleString("en-IN")), list() {}, pop() {} };
let listsShown = false;
const AVATAR = ["#7c3aed", "#4f46e5", "#0891b2", "#0d9488", "#9333ea", "#2563eb", "#c026d3", "#0e7490"];
const avatarColor = (name) => AVATAR[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % AVATAR.length];
function setLevel(v) { $("micWrap").style.setProperty("--level", Math.max(0, Math.min(1, v)).toFixed(3)); }

// ---------- small helpers ----------
const rupees = (n) => "₹" + Number(n).toLocaleString("en-IN");
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const fmtDate = (iso) => iso ? new Date(iso + "T00:00:00").toLocaleDateString(t("locale"), { weekday: "short", day: "numeric", month: "short" }) : "";
const waLink = (phone, text) => `https://wa.me/${phone || ""}?text=${encodeURIComponent(text)}`;
function setStatus(t) { $("status").textContent = t || ""; }

// ---------- speaking ----------
function browserSpeak(text, lang, onend) {
  if (!("speechSynthesis" in window)) return onend && onend();
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = BCP[lang] || "hi-IN";
  u.rate = 1.0;
  u.onend = () => onend && onend();
  u.onerror = () => onend && onend();
  speechSynthesis.speak(u);
}

let player = null;
function speak(text, lang, onend) {
  if (player) { player.pause(); player = null; }
  if (!config.speech) return browserSpeak(text, lang, onend);
  // Sarvam streams MP3; playback starts as soon as the first bytes arrive.
  player = new Audio(K(`/api/tts?${new URLSearchParams({ text, lang })}`));
  player.onended = () => onend && onend();
  player.onerror = () => browserSpeak(text, lang, onend);
  player.play().catch(() => browserSpeak(text, lang, onend));
}

// ---------- listening ----------
// Records until the owner stops talking (1.2 s of silence after speech), or 15 s, or a second tap.
async function startRecording({ auto = false } = {}) {
  if (state.busy || rec) return;
  if (!config.speech) return startBrowserRecognition({ auto });
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) {
    setStatus(t("noMic") + " (" + e.message + ")");
    return;
  }
  const mr = new MediaRecorder(stream);
  const chunks = [];
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 1024;
  ctx.createMediaStreamSource(stream).connect(analyser);
  const buf = new Float32Array(analyser.fftSize);
  let heardSpeech = false, quietSince = performance.now(), started = performance.now(), noise = 0.01;
  rec = { mr, stream, ctx, cancelled: false };

  const tick = () => {
    if (!rec || rec.mr !== mr) return;
    analyser.getFloatTimeDomainData(buf);
    let sum = 0; for (const v of buf) sum += v * v;
    const rms = Math.sqrt(sum / buf.length);
    const now = performance.now();
    if (now - started < 400) noise = Math.max(noise, rms); // learn the shop's background level
    const loud = rms > Math.max(0.02, noise * 2.2);
    setLevel((rms - noise) / Math.max(0.08, noise * 6)); // the rings swell with the owner's voice
    if (loud) { heardSpeech = true; quietSince = now; }
    const quiet = now - quietSince;
    // After a question the mic stays open at least 3 s and waits up to 5 s for the answer to start.
    if ((heardSpeech && quiet > (auto ? 1500 : 1200) && (!auto || now - started > 3000)) || now - started > 15000) return stopRecording();
    if (auto && !heardSpeech && now - started > 5000) { rec.cancelled = true; return stopRecording(); }
    requestAnimationFrame(tick);
  };
  mr.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  mr.onstop = () => {
    const cancelled = rec && rec.cancelled;
    stream.getTracks().forEach((t) => t.stop());
    ctx.close();
    rec = null;
    micIdle();
    if (cancelled) { setStatus(auto ? t("heardNothingAuto") : ""); return; }
    const type = mr.mimeType || "audio/webm";
    const form = new FormData();
    form.append("audio", new Blob(chunks, { type }), type.includes("ogg") ? "speech.ogg" : type.includes("mp4") ? "speech.mp4" : "speech.webm");
    sendTurn(form);
  };
  mr.start(250);
  micRecording(auto);
  requestAnimationFrame(tick);
}

function stopRecording() {
  if (rec && rec.mr && rec.mr.state === "recording") rec.mr.stop();
  if (rec && rec.sr) rec.sr.stop();
}

// No Sarvam key: Chrome's built-in recognition keeps the app voice-first.
function startBrowserRecognition({ auto }) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { setStatus(t("noSR")); return; }
  const sr = new SR();
  sr.lang = BCP[state.lang] || t("speechLang");
  sr.interimResults = false;
  sr.maxAlternatives = 1;
  let got = false;
  rec = { sr };
  sr.onresult = (e) => {
    got = true;
    const form = new FormData();
    form.append("text", e.results[0][0].transcript);
    sendTurn(form);
  };
  sr.onerror = (e) => setStatus(e.error === "no-speech" ? t("heardNothing") : t("srError") + e.error);
  sr.onend = () => { rec = null; micIdle(); if (!got && !auto) setStatus(t("heardNothing")); };
  sr.start();
  micRecording(auto);
}

function micRecording(auto) {
  $("micWrap").classList.add("rec");
  $("micWrap").classList.remove("idle-hint");
  if (!config.speech) setLevel(0.45); // browser recognition gives no levels; show a steady ring
  $("mic").classList.add("rec");
  $("micLabel").textContent = auto ? t("sayYes") : t("listening");
  setStatus(auto ? t("sayYesNo") : t("speakNow"));
}
function micIdle() {
  $("micWrap").classList.remove("rec");
  setLevel(0);
  $("mic").classList.remove("rec");
  $("micLabel").textContent = t("mic");
}

// ---------- nudges when nobody answers ----------
// The app asked something ("save it?") and heard nothing: a friendly nudge after 15 s, one last line after 30 s more.
// It never saves on its own; silence is not a yes. Any tap, typing or speech cancels it.
const NUDGE_FIRST_MS = 15000, NUDGE_LAST_MS = 30000;
let nudgeTimer = null, lastReply = null;
function clearNudge() { clearTimeout(nudgeTimer); nudgeTimer = null; }
function scheduleNudge(data) {
  clearNudge();
  if (!data || !data.awaiting) return;
  const waitingFor = data.awaiting;
  let step = 0;
  const fire = () => {
    if (state.awaiting !== waitingFor) return;                    // already answered
    if (state.busy || rec) { nudgeTimer = setTimeout(fire, 5000); return; } // mid-sentence: try again shortly
    const d = lastReply && lastReply.draft;
    const what = d && d.name && d.amount ? t("nudgeWhat", { name: d.name, amount: rupees(d.amount) }) : "";
    let text;
    if (step === 0) {
      const lines = t("nudges");
      text = what ? lines[Math.floor(Math.random() * lines.length)].replaceAll("{what}", what) : t("nudgeGeneric");
    } else text = t("nudgeLast");
    Motion.say($("botSays"), text);
    speak(text, state.lang, () => {
      if (step === 1 && $("handsfree").checked) startRecording({ auto: true });  // listen once more for "haan"
    });
    step += 1;
    if (step < 2) nudgeTimer = setTimeout(fire, NUDGE_LAST_MS);
  };
  nudgeTimer = setTimeout(fire, NUDGE_FIRST_MS);
}

// ---------- talking to the server ----------
async function sendTurn(form) {
  if (state.busy) return;
  clearNudge();
  state.busy = true;
  $("mic").classList.add("busy");
  setStatus(t("thinking"));
  form.append("session", SESSION_ID);
  form.append("ui_lang", UI_CODE[I.lang] || "hi-IN");
  form.append("quick", $("quick").checked ? "1" : "0");
  try {
    const res = await fetch(K("/api/khata/turn"), { method: "POST", body: form });
    let data;
    try { data = await res.json(); } catch (_) { throw new Error(t("offline") + " (" + res.status + ")"); } // e.g. a proxy's HTML error page
    if (!res.ok) throw new Error(data.detail || res.statusText);
    render(data);
    lastReply = data;
    const secs = data.timing_ms ? ` · ${(data.timing_ms.total / 1000).toFixed(1)}s` : "";
    setStatus((data.source === "ai+rules" ? t("checkedBoth") : t("checkedRules")) + secs);
    speak(data.reply, data.lang, () => {
      scheduleNudge(data);
      // Hands-free: after a read-back, listen for "haan" without another tap.
      if ($("handsfree").checked && data.awaiting) {  // every question opens the mic for the answer
        startRecording({ auto: true });
      }
    });
    if (data.saved || data.undone) refreshLedger(data.saved && data.saved.customer && data.saved.customer.id);
  } catch (e) {
    // A dropped connection (server stopped, tunnel restarted) shows as a TypeError from fetch.
    setStatus(e instanceof TypeError ? t("offline") : e.message);
  } finally {
    state.busy = false;
    $("mic").classList.remove("busy");
  }
}

function sendText(text) {
  const form = new FormData();
  form.append("text", text);
  sendTurn(form);
}

// ---------- rendering ----------
// "How it decided": what the rule reader and the AI each understood, and how the app combined them.
function readingText(r) {
  if (!r) return "";
  const parts = [r.intent];
  if (r.customer_name) parts.push(r.customer_name);
  if (r.entry_type) parts.push(r.entry_type === "jama" ? t("jama") : t("udhaar"));
  if (r.amount_rupees) parts.push(rupees(r.amount_rupees));
  return parts.join(" · ");
}
function renderHow(d) {
  const box = $("how"), tr = d.trace;
  if (!tr) { box.hidden = true; return; }
  const dl = $("howBody");
  dl.innerHTML = "";
  const row = (k, v, cls) => { dl.append(el("dt", "", k)); dl.append(el("dd", cls || "", v)); };
  if (d.transcript || d.heard) row(t("howHeard"), `"${d.transcript || d.heard}"`);
  row(t("howRules"), readingText(tr.rules) || t("howNothing"));
  row(t("howAi"), tr.ai ? readingText(tr.ai) : t("howAiOff"), tr.ai ? "" : "faint");
  const names = { amount: t("fAmount"), type: t("fType"), name: t("fName") };
  let result;
  if (d.quick) result = t("howQuick");
  else if (tr.differ && tr.differ.length) result = t("howDiffer", { f: tr.differ.map((f) => names[f] || f).join(", ") });
  else if (tr.ai && d.awaiting === "confirm") result = t("howAgree");
  else if (!tr.ai) result = t("howRulesOnly");
  else result = "✅ " + readingText(tr.used);
  row(t("howResult"), result, tr.differ && tr.differ.length ? "warn" : "ok");
  if (d.awaiting === "confirm" || d.quick) {
    const w = d.warnings || [];
    row(t("howChecks"), w.length ? w.map((k) => (k === "duplicate" ? t("warnDuplicate") : t("warnUnusual"))).join(" · ") : t("howChecksOk"),
        w.length ? "warn" : "ok");
  }
  for (const f of tr.item_fixes || []) row("🔁", f);
  if (d.timing_ms) row(t("howTime"), `${(d.timing_ms.total / 1000).toFixed(1)} s` +
                       (d.timing_ms.speech_to_text ? ` (${t("howHeard").toLowerCase()} ${(d.timing_ms.speech_to_text / 1000).toFixed(1)} s)` : ""));
  box.hidden = false;
}

function render(d) {
  state.lang = d.lang || state.lang;
  state.awaiting = d.awaiting;
  Motion.say($("botSays"), d.reply);
  $("heard").textContent = d.transcript ? `${t("youSaid")}: "${d.transcript}"` : "";
  renderHow(d);

  const draft = d.draft;
  const card = $("draft");
  if (d.saved && !card.hidden) {
    // Stamp the card that was just confirmed, then fold it away.
    Motion.saved(card, $("stamp"), () => { card.hidden = true; $("draftAmount").dataset.v = 0; });
  } else if (draft && draft.name) {
    const isNew = card.hidden || $("draftName").textContent !== draft.name;
    card.hidden = false;
    card.className = "draft " + (draft.type || "");
    $("draftName").textContent = draft.name;
    $("draftType").textContent = draft.type === "jama" ? t("jama") : draft.type === "udhaar" ? t("udhaar") : "?";
    $("draftType").className = "badge " + (draft.type || "");
    if (isNew) $("draftAmount").dataset.v = 0;
    Motion.draft(card, $("draftAmount"), draft.amount, isNew);
    // A list said in one breath: one line per item with its price; the big amount above is their total.
    const lines = draft.lines || [];
    const ul = $("draftLines");
    ul.innerHTML = "";
    for (const l of lines) {
      const li = el("li");
      li.append(el("span", "", l.item.charAt(0).toUpperCase() + l.item.slice(1) + (l.qty ? ` · ${l.qty}` : "")), el("span", "price", rupees(l.price)));
      ul.append(li);
    }
    ul.hidden = !lines.length;
    $("draftMeta").textContent = [!lines.length && draft.items, draft.due_date && t("due") + ": " + fmtDate(draft.due_date)].filter(Boolean).join(" · ");
    const checks = $("draftChecks");
    checks.innerHTML = "";
    if (draft.new_customer || (!draft.customer_id && d.awaiting === "confirm_new_customer")) checks.append(el("span", "", t("newCustomer")));
    for (const f of d.item_fixes || []) checks.append(el("span", "", `${t("fixed")}: ${f}`));
    for (const w of d.warnings || []) checks.append(el("span", "warn", w === "duplicate" ? t("warnDuplicate") : t("warnUnusual")));
    $("yesBtn").hidden = !["confirm", "confirm_new_customer"].includes(d.awaiting);
  } else {
    card.hidden = true;
    $("draftAmount").dataset.v = 0;
  }

  const box = $("optionsBox");
  box.innerHTML = "";
  box.hidden = !(d.options && d.options.length && d.awaiting === "which_customer");
  (d.options || []).forEach((o, i) => {
    const b = el("button", "", o.label || o.name);  // same-name customers are told apart by what they owe
    b.onclick = () => sendText(["pehla", "dusra", "teesra"][i] || o.name);
    box.append(b);
  });

  if (d.saved) {
    $("receipt").hidden = false;
    $("receiptText").textContent = d.saved.receipt;
    $("receiptPlay").onclick = () => speak(d.saved.receipt, d.saved.customer.language || "hi-IN");
    const c = d.saved.customer;
    $("receiptWa").href = waLink(c.phone, d.saved.receipt);
    $("receiptWa").textContent = c.phone ? t("waSend") : t("waNoNum");
    Motion.pop($("receipt"));
  }
  if (d.view === "customer" && d.customer) showDetail(d.customer.id);
  if (d.view === "reminders" || d.view === "dues") refreshLedger();
}

async function refreshLedger(flashId) {
  const data = await (await fetch(K("/api/khata/ledger"))).json();
  $("shop").textContent = data.shop;
  Motion.number($("totalDue"), data.total_due);
  $("windowNote").textContent = data.reminder_window_open ? t("windowOpen") : t("windowClosed");

  const ul = $("customers");
  ul.innerHTML = "";
  for (const c of data.customers) {
    const li = el("li", "click");
    if (c.id === flashId) li.classList.add("flash");
    const row = el("div", "cust");
    const left = el("div", "who");
    const av = el("span", "avatar", [...c.name][0].toUpperCase());
    av.style.background = avatarColor(c.name);
    const txt = el("div");
    txt.append(el("strong", "", c.name));
    if (c.due_date && c.balance > 0) txt.append(el("div", "muted small", t("due") + ": " + fmtDate(c.due_date)));
    left.append(av, txt);
    const amt = el("span", "amt " + (c.balance > 0 ? "owe" : "clear"), c.balance > 0 ? rupees(c.balance) : c.balance < 0 ? "+" + rupees(-c.balance) : t("clear"));
    row.append(left, amt);
    li.append(row);
    li.onclick = () => showDetail(c.id);
    ul.append(li);
  }

  const rl = $("reminders");
  rl.innerHTML = "";
  if (!data.reminders.length) rl.append(el("li", "muted", t("noneDue")));
  for (const r of data.reminders) {
    const li = el("li");
    const row = el("div", "cust");
    row.append(el("strong", "", r.name), el("span", "amt owe", rupees(r.balance)));
    li.append(row, el("p", "msg", r.text));
    const actions = el("div", "row");
    const play = el("button", "act", t("voice"));
    play.onclick = () => speak(r.text, r.language);
    actions.append(play);
    if (r.consent && r.phone && data.reminder_window_open) {
      const a = el("a", "wa", t("waShort"));
      a.href = waLink(r.phone, r.text);
      a.target = "_blank"; a.rel = "noopener";
      actions.append(a);
    } else {
      actions.append(el("span", "muted small", !r.phone ? t("noPhone") : !r.consent ? t("noConsent") : t("sendHours")));
    }
    if (config.speech) {
      const dl = el("a", "act", t("voiceNote"));
      dl.href = K(`/api/tts?${new URLSearchParams({ text: r.text, lang: r.language })}`);
      dl.download = `yaad-${r.name}.mp3`;
      actions.append(dl);
    }
    li.append(actions);
    rl.append(li);
  }
  if (!listsShown) { listsShown = true; Motion.list([...ul.children, ...rl.children]); }
}

async function showDetail(id) {
  const c = await (await fetch(K(`/api/khata/customer/${id}`))).json();
  const box = $("detail");
  box.hidden = false;
  box.dataset.id = id;
  $("detailName").textContent = c.name;
  $("detailBalance").textContent = c.balance > 0 ? `${t("owes")} ${rupees(c.balance)}` : c.balance < 0 ? `${t("advance")} ${rupees(-c.balance)}` : t("settled");
  $("detailPhone").value = c.phone ? c.phone.replace(/^91/, "") : "";
  $("detailLang").value = c.language || "hi-IN";
  $("detailConsent").checked = !!c.reminder_consent;
  $("detailConsentAt").textContent = c.consent_at ? `${t("saidYesAt")}: ${new Date(c.consent_at).toLocaleString(t("locale"))}` : "";
  // The customer's own read-only page, as a QR code for the counter.
  $("detailQr").src = K(`/api/khata/customer/${id}/qr.png?t=${Date.now()}`);
  fetch(K(`/api/khata/customer/${id}/share`)).then((r) => r.json()).then((s) => { $("detailQrLink").href = s.path; }).catch(() => {});
  const ul = $("detailEntries");
  ul.innerHTML = "";
  for (const e of c.entries) {
    const li = el("li");
    const row = el("div", "cust");
    row.append(el("span", "", `${e.type === "jama" ? t("jama") : t("udhaar")} · ${new Date(e.created_at).toLocaleDateString(t("locale"))}${e.items ? " · " + e.items : ""}`),
               el("span", "amt " + (e.type === "jama" ? "clear" : "owe"), (e.type === "jama" ? "−" : "+") + rupees(e.amount)));
    li.append(row);
    if (e.heard && e.heard !== "(demo data)") li.append(el("div", "muted small", `${t("heardAs")}: "${e.heard}"`));
    ul.append(li);
  }
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ---------- wiring ----------
// Quick save is remembered per browser (on unless the owner turned it off).
try { $("quick").checked = localStorage.getItem("khata-quick-v2") === "1"; } catch (e) { /* private mode: keep the default */ }
$("quick").onchange = () => { try { localStorage.setItem("khata-quick-v2", $("quick").checked ? "1" : "0"); } catch (e) { /* ignore */ } };
$("mic").onclick = () => { clearNudge(); rec ? stopRecording() : startRecording(); };
$("text").addEventListener("input", clearNudge);
$("yesBtn").onclick = () => sendText("haan");
$("noBtn").onclick = () => sendText("nahi");
$("typed").onsubmit = (e) => {
  e.preventDefault();
  const t = $("text").value.trim();
  if (t) { $("text").value = ""; sendText(t); }
};
for (const chip of document.querySelectorAll(".chip")) chip.onclick = () => sendText(chip.textContent);
$("detailClose").onclick = () => { $("detail").hidden = true; };
$("detailForm").onsubmit = async (e) => {
  e.preventDefault();
  const id = $("detail").dataset.id;
  const form = new FormData();
  form.append("phone", $("detailPhone").value.trim());
  form.append("language", $("detailLang").value);
  form.append("consent", $("detailConsent").checked ? "true" : "false");
  await fetch(K(`/api/khata/customer/${id}`), { method: "POST", body: form });
  await showDetail(id);
  refreshLedger();
};
$("resetDemo").onclick = async () => {
  let res = await fetch(K("/api/khata/reset-demo"), { method: "POST" });
  if (res.status === 403) { // public link: the owner sets RESET_PIN
    const form = new FormData();
    form.append("pin", prompt("Reset PIN") || "");
    res = await fetch(K("/api/khata/reset-demo"), { method: "POST", body: form });
  }
  if (res.ok) location.reload(); else setStatus(t("resetFailed") + " (" + res.status + ")");
};

function renderModes() {
  const m = $("modes");
  m.innerHTML = "";
  const part = (on, onText, offLabel, offText) => {
    if (on) return document.createTextNode(onText);
    const s = el("span");
    s.append(el("span", "warn", offLabel + " " + t("keyNotSet")), document.createTextNode(" → " + offText));
    return s;
  };
  m.append(part(config.speech, t("modeSpeechOn"), "Sarvam", t("modeSpeechOff")), document.createTextNode(" · "),
           part(config.llm, t("modeAiOn", { p: config.llm }), "AI", t("modeAiOff")));
}

// Switching language starts a fresh conversation in that language and re-labels the whole screen.
function switchLang(next) {
  if (next === I.lang) return;
  I.set(next);
  SESSION_ID = (crypto.randomUUID && crypto.randomUUID()) || String(Date.now() + Math.random());
  state.lang = UI_CODE[next] || "hi-IN";
  $("draft").hidden = true;
  $("optionsBox").hidden = true;
  $("heard").textContent = "";
  Motion.say($("botSays"), t("greeting"));
  micIdle();
  setStatus("");
  renderModes();
  refreshLedger();
  if ($("detail").dataset.id && !$("detail").hidden) showDetail($("detail").dataset.id);
}

(async function init() {
  config = await (await fetch("/api/config")).json();
  if (config.locked && !OWNER_KEY) { setStatus("This khata belongs to a shop. Open the shop owner's own link (with ?key=…)."); return; }
  const notes = [];
  renderModes();
  I.apply();
  for (const b of document.querySelectorAll(".lang-switch button")) b.onclick = () => switchLang(b.dataset.lang);
  Motion.intro();
  refreshLedger();
})();
