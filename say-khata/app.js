// Khata Dost, "Say Khata": a black stage with one glowing mark. Say "Khata" (or tap the mark) and speak the entry.
// The page is static; it talks to the Khata Dost API (CORS is open). Every amount, name and total comes from the API.
const $ = (id) => document.getElementById(id);
const PICK = ["pehla", "dusra", "teesra"];  // the server picks an offered customer by position
const qs = new URLSearchParams(location.search);
// On Vercel (static) the page calls the hosted API; served by the Khata Dost server itself (docker compose), it
// calls the same server. ?api=… overrides both.
const HOSTED_API = "https://khata-dost.onrender.com";
const API = (qs.get("api") || (/\.vercel\.app$/.test(location.hostname) || location.protocol === "file:" ? HOSTED_API : location.origin)).replace(/\/$/, "");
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
const newId = () => (crypto.randomUUID && crypto.randomUUID()) || String(Date.now() + Math.random());
let SESSION_ID = newId();
const UI_CODE = { hi: "hi-IN", en: "en-IN", kn: "kn-IN" };
const I = window.I18N;
let config = { speech: false, llm: null };
let state = { lang: UI_CODE[I.lang] || "hi-IN", awaiting: null, busy: false };
let rec = null;            // the active recording
let speakingNow = false;
let AC = null;             // one AudioContext, made on the first tap (browsers need a gesture)
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const desktop = () => matchMedia("(min-width: 1024px)").matches;

// ---------- words this page adds to the shared strings ----------
const X = {
  hi: { headline: "बोलो।\nखाता लिखो।", sayKhata: "बोलिए \"खाता\"", tapTri: "त्रिकोण दबाइए, फिर माइक की अनुमति दें 🎤", speaking: "बोल रहा हूँ…", savedS: "लिख दिया ✓",
        undoneS: "हटा दिया", arm: "\"खाता\" सुनना शुरू करें", hint: "कहीं भी दबाएँ, खाता देखें ↑", secToday: "आज", udhaarW: "उधार", jamaW: "जमा",
        net: "जमा − उधार", secSaved: "लिखी एंट्री", secDue: "आज की याद", secCustomers: "ग्राहक", secHow: "कैसे समझा", secType: "लिखकर भेजें",
        secSettings: "सेटिंग", wakeLabel: "\"खाता\" बोलते ही सुनना शुरू", chimeLabel: "सेव होने पर हल्की घंटी",
        privacy: "\"खाता\" सिर्फ़ तब सुनता है जब ये पेज खुला हो। आपके \"हाँ\" के बिना कुछ सेव नहीं होता।", entriesN: "{n} एंट्री", noneYet: "आज अभी कुछ नहीं लिखा।",
        heardNothing: "कुछ नहीं सुना। फिर से बोलें।",
        needKey: "ये दुकान का खाता है। दुकान वाले का अपना लिंक खोलिए।", noMicType: "माइक नहीं मिला। नीचे लिखकर भेजिए।" },
  en: { headline: "Bolo.\nKhata likho.", sayKhata: "Say \"Khata\" to start", tapTri: "Tap the triangle, then allow microphone access 🎤", speaking: "Speaking…", savedS: "Saved ✓",
        undoneS: "Removed", arm: "Start listening for \"Khata\"", hint: "Tap anywhere to see your khata ↑", secToday: "Today", udhaarW: "Credit", jamaW: "Paid",
        net: "Net", secSaved: "Saved", secDue: "Due today", secCustomers: "Customers", secHow: "How it decided", secType: "Type",
        secSettings: "Settings", wakeLabel: "Start listening when I say \"Khata\"", chimeLabel: "Soft chime when saved",
        privacy: "Listens for \"Khata\" only while this page is open. Nothing is saved until you say yes.", entriesN: "{n} entries", noneYet: "Nothing written today yet.",
        heardNothing: "Didn't hear anything. Please speak again.",
        needKey: "This khata belongs to a shop. Open the shop owner's own link.", noMicType: "No mic here. Type the entry below." },
  kn: { headline: "ಹೇಳಿ.\nಖಾತೆ ಬರೆಯಿರಿ.", sayKhata: "\"ಖಾತೆ\" ಅನ್ನಿ", tapTri: "ತ್ರಿಕೋನ ಒತ್ತಿ, ನಂತರ ಮೈಕ್ ಅನುಮತಿ ಕೊಡಿ 🎤", speaking: "ಹೇಳುತ್ತಿದ್ದೇನೆ…", savedS: "ಬರೆದೆ ✓",
        undoneS: "ತೆಗೆದೆ", arm: "\"ಖಾತೆ\" ಕೇಳಲು ಶುರು ಮಾಡಿ", hint: "ಎಲ್ಲಾದರೂ ಒತ್ತಿ, ಖಾತೆ ನೋಡಿ ↑", secToday: "ಇಂದು", udhaarW: "ಸಾಲ", jamaW: "ಜಮಾ",
        net: "ಜಮಾ − ಸಾಲ", secSaved: "ಬರೆದ ಎಂಟ್ರಿ", secDue: "ಇವತ್ತಿನ ನೆನಪು", secCustomers: "ಗ್ರಾಹಕರು", secHow: "ಹೇಗೆ ಅರ್ಥವಾಯಿತು", secType: "ಬರೆದು ಕಳಿಸಿ",
        secSettings: "ಸೆಟ್ಟಿಂಗ್", wakeLabel: "\"ಖಾತೆ\" ಅಂದ ತಕ್ಷಣ ಕೇಳಲು ಶುರು", chimeLabel: "ಸೇವ್ ಆದಾಗ ಸಣ್ಣ ಘಂಟೆ",
        privacy: "ಈ ಪುಟ ತೆರೆದಿರುವಾಗ ಮಾತ್ರ \"ಖಾತೆ\" ಕೇಳುತ್ತದೆ. ನಿಮ್ಮ \"ಹೌದು\" ಇಲ್ಲದೆ ಏನೂ ಸೇವ್ ಆಗುವುದಿಲ್ಲ.", entriesN: "{n} ಎಂಟ್ರಿ", noneYet: "ಇಂದು ಇನ್ನೂ ಏನೂ ಬರೆದಿಲ್ಲ.",
        heardNothing: "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.",
        needKey: "ಇದು ಅಂಗಡಿಯ ಖಾತೆ. ಅಂಗಡಿಯವರ ಸ್ವಂತ ಲಿಂಕ್ ತೆರೆಯಿರಿ.", noMicType: "ಮೈಕ್ ಸಿಗಲಿಲ್ಲ. ಕೆಳಗೆ ಬರೆದು ಕಳಿಸಿ." },
};
const t = (k, v) => {
  let s = (X[I.lang] && X[I.lang][k]) ?? I.t(k);
  if (v && typeof s === "string") for (const [a, b] of Object.entries(v)) s = s.replaceAll(`{${a}}`, b);
  return s;
};
function applyText() {
  I.apply();
  for (const e of document.querySelectorAll("[data-x]")) e.textContent = t(e.dataset.x);
  for (const e of document.querySelectorAll("[data-x-aria]")) e.setAttribute("aria-label", t(e.dataset.xAria));
  $("headline").textContent = t("headline");
  $("hint").textContent = desktop() ? "" : t("hint");
  $("arm").textContent = t("arm");
  $("text").placeholder = t("typePh");
  $("yesBtn").textContent = t("yes");
  $("noBtn").textContent = t("no");
  $("receiptPlay").textContent = t("play");
  const ex = $("examples");
  ex.innerHTML = "";
  for (const c of t("chips")) { const b = el("button", "", c); b.type = "button"; b.onclick = () => sendText(c); ex.append(b); }
  for (const b of document.querySelectorAll(".langs button")) b.setAttribute("aria-pressed", String(b.dataset.lang === I.lang));
}

// ---------- helpers ----------
const rupees = (n) => "₹" + Number(n).toLocaleString("en-IN");
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const fmtDate = (iso) => iso ? new Date(iso + "T00:00:00").toLocaleDateString(t("locale"), { weekday: "short", day: "numeric", month: "short" }) : "";
const waLink = (phone, text) => `https://wa.me/${phone || ""}?text=${encodeURIComponent(text)}`;
const ttsUrl = (text, lang) => K(`${API}/api/tts?${new URLSearchParams({ text, lang })}`);
const body = document.body;
let baseStatus = "";
function setStatus(s) { $("status").textContent = s || ""; }
function idleStatus() {
  const s = wakeOn() ? t("sayKhata") : wake.lastError || t("tapTri");
  setStatus(s);
}
function getAC() {
  if (!AC) { try { AC = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { AC = null; } }
  if (AC && AC.state === "suspended") AC.resume().catch(() => {});
  return AC;
}

// ---------- the glow ----------
const BARS = 32;
for (let i = 0; i < BARS; i++) $("bars").append(el("i"));
const barEls = [...$("bars").children];
let lvl = 0, lastRipple = 0;
function setLevel(v) {
  v = Math.max(0, Math.min(1, v));
  lvl = v > lvl ? lvl + (v - lvl) * 0.6 : lvl + (v - lvl) * 0.15;   // fast attack, slow release
  document.documentElement.style.setProperty("--lvl", lvl.toFixed(3));
  const now = performance.now();
  if (!reduced && lvl > 0.5 && now - lastRipple > 280) { lastRipple = now; ripple(); }
}
function setBars(vals) { barEls.forEach((b, i) => { b.style.transform = `scaleY(${Math.max(0.06, Math.min(1, vals[i] || 0)).toFixed(3)})`; }); }
function quietBars() { setBars([]); setLevel(0); document.documentElement.style.setProperty("--lvl", "0"); lvl = 0; }
// 32 bars from the voice band of an analyser (bins ~ 90 Hz to ~4 kHz)
function bandsFrom(analyser, buf) {
  analyser.getByteFrequencyData(buf);
  const n = buf.length, out = [];
  const lo = 2, hi = Math.min(n - 1, Math.floor(n * 0.36));
  let sum = 0;
  for (let i = 0; i < BARS; i++) {
    const a = Math.floor(lo * Math.pow(hi / lo, i / BARS)), b = Math.max(a + 1, Math.floor(lo * Math.pow(hi / lo, (i + 1) / BARS)));
    let m = 0; for (let j = a; j < b; j++) m = Math.max(m, buf[j]);
    const v = Math.pow(m / 255, 1.6);
    out.push(v); sum += v;
  }
  // mirror so the bars rise from the centre outwards
  const mirrored = [];
  for (let i = 0; i < BARS; i++) mirrored.push(out[Math.min(BARS - 1, Math.floor(Math.abs(i - BARS / 2 + 0.5) * 2))]);
  return { bars: mirrored, level: Math.min(1, (sum / BARS) * 2.4) };
}
function ripple() {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 120 110");
  s.innerHTML = '<polygon points="60,14 106,94 14,94" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>';
  $("ripples").append(s);
  setTimeout(() => s.remove(), 1150);
}
function pulse(color) {
  if (reduced) return;
  const p = el("div", "pulse");
  p.style.setProperty("--c", color);
  $("markWrap").append(p);
  setTimeout(() => p.remove(), 1050);
}
function setMode(m) {   // idle | listening | thinking | speaking
  for (const c of ["idle", "listening", "thinking", "speaking"]) body.classList.toggle(c, c === m);
  if (m === "idle" || m === "thinking") quietBars();
}
function bloom() {
  body.classList.add("bloom");
  setTimeout(() => body.classList.remove("bloom"), 320);
  tone([1600], 0.04, 0.05);
}

// ---------- small sounds (Web Audio, no files) ----------
function tone(freqs, dur, vol) {
  const ac = getAC(); if (!ac || ac.state !== "running") return;
  freqs.forEach((f, i) => {
    const o = ac.createOscillator(), g = ac.createGain(), t0 = ac.currentTime + i * dur * 0.9;
    o.type = "sine"; o.frequency.value = f;
    g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(vol, t0 + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g).connect(ac.destination); o.start(t0); o.stop(t0 + dur + 0.02);
  });
}
const chime = () => { if ($("chime").checked) tone([880, 1318.5], 0.22, 0.08); };

// ---------- speaking ----------
let player = null, speakRaf = 0;
function animateSpeaking(analyser) {
  const buf = analyser ? new Uint8Array(analyser.frequencyBinCount) : null;
  let tt = 0;
  const loop = () => {
    if (!speakingNow) { quietBars(); return; }
    if (analyser) { const r = bandsFrom(analyser, buf); setBars(r.bars); setLevel(r.level * 0.8); }
    else {   // browser voice gives no audio data: a soft made-up motion
      tt += 0.12;
      setBars(barEls.map((_, i) => 0.15 + 0.35 * Math.abs(Math.sin(tt + i * 0.5) * Math.sin(tt * 0.7 + i))));
      setLevel(0.3 + 0.15 * Math.sin(tt));
    }
    speakRaf = requestAnimationFrame(loop);
  };
  cancelAnimationFrame(speakRaf);
  speakRaf = requestAnimationFrame(loop);
}
function speakStart(analyser) { speakingNow = true; disarmWake(); setMode("speaking"); setStatus(t("speaking")); animateSpeaking(analyser); }
function speakEnd(onend) { speakingNow = false; cancelAnimationFrame(speakRaf); quietBars(); onend && onend(); settle(); }
function browserSpeak(text, lang, onend) {
  if (!("speechSynthesis" in window)) return speakEnd(onend);
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang || "hi-IN";
  u.onend = () => speakEnd(onend);
  u.onerror = () => speakEnd(onend);
  speakStart(null);
  speechSynthesis.speak(u);
}
function speak(text, lang, onend) {
  if (player) { player.onended = player.onerror = null; player.pause(); player = null; }
  if (!config.speech) return browserSpeak(text, lang, onend);
  const a = new Audio();
  a.crossOrigin = "anonymous";            // lets the glow read the reply's sound (the API sends CORS headers)
  a.src = ttsUrl(text, lang);
  player = a;
  let analyser = null;
  const ac = getAC();
  if (ac && ac.state === "running") {
    try {
      const src = ac.createMediaElementSource(a);
      analyser = ac.createAnalyser(); analyser.fftSize = 256; analyser.smoothingTimeConstant = 0.6;
      src.connect(analyser); analyser.connect(ac.destination);
    } catch (e) { analyser = null; }
  }
  let failed = false;
  const fail = () => { if (failed) return; failed = true; speakingNow = false; browserSpeak(text, lang, onend); };
  a.onended = () => speakEnd(onend);
  a.onerror = fail;
  speakStart(analyser);
  a.play().catch(fail);
}

// ---------- listening (one turn) ----------
const AUTO_WAIT = 5000;    // after any question the mic waits up to 5 s for an answer to start
const AUTO_MIN = 3000;     // and never closes sooner than 3 s
const AUTO_PAUSE = 1500;   // ms of quiet that ends an answer once they've started
// What to show while the mic waits: "say yes / no" only for yes/no questions, else "listening".
const yesNoQ = () => ["confirm", "confirm_new_customer", "undo_confirm"].includes(state.awaiting);
const autoLabel = () => t(yesNoQ() ? "sayYesNo" : "listening");
async function startRecording({ auto = false } = {}) {
  if (state.busy || rec) return;
  disarmWake();
  if (!config.speech) return startBrowserRecognition({ auto });
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) { wake.allowed = false; offerTyping(); return; }
  const mr = new MediaRecorder(stream);
  const chunks = [];
  const ac = getAC() || new (window.AudioContext || window.webkitAudioContext)();
  const src = ac.createMediaStreamSource(stream);
  const analyser = ac.createAnalyser();
  analyser.fftSize = 1024; analyser.smoothingTimeConstant = 0.5;
  src.connect(analyser);
  const tbuf = new Float32Array(analyser.fftSize), fbuf = new Uint8Array(analyser.frequencyBinCount);
  let heardSpeech = false, quietSince = performance.now(), started = performance.now(), noise = 0.01;
  let shownLeft = 0;
  rec = { mr, stream, cancelled: false };

  const tick = () => {
    if (!rec || rec.mr !== mr) return;
    analyser.getFloatTimeDomainData(tbuf);
    let sum = 0; for (const v of tbuf) sum += v * v;
    const rms = Math.sqrt(sum / tbuf.length);
    const now = performance.now();
    if (now - started < 400) noise = Math.max(noise, rms);        // learn the shop's background level
    const loud = rms > Math.max(0.02, noise * 2.2);
    setLevel((rms - noise) / Math.max(0.08, noise * 6));
    setBars(bandsFrom(analyser, fbuf).bars);
    if (loud) { heardSpeech = true; quietSince = now; }
    // After a question ("किसके लिए?", "लिख दूँ?"), give them time: wait up to AUTO_WAIT for an answer, and allow a longer
    // pause mid-answer ("नहीं… तीन सौ था") before sending.
    const pause = auto ? AUTO_PAUSE : 1200;
    const minOk = !auto || now - started > AUTO_MIN;
    if ((heardSpeech && now - quietSince > pause && minOk) || now - started > 15000) return stopRecording();
    if (auto && !heardSpeech) {
      const left = Math.ceil((AUTO_WAIT - (now - started)) / 1000);
      if (left <= 0) { rec.cancelled = true; return stopRecording(); }
      if (left !== shownLeft) { shownLeft = left; setStatus(`${autoLabel()} · ${left}`); }
    } else if (auto && shownLeft) { shownLeft = 0; setStatus(t("listening")); }
    requestAnimationFrame(tick);
  };
  mr.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  mr.onstop = () => {
    const cancelled = rec && rec.cancelled;
    stream.getTracks().forEach((x) => x.stop());
    try { src.disconnect(); } catch (e) { /* ignore */ }
    if (ac !== AC) ac.close();
    rec = null;
    quietBars();
    if (cancelled) { setMode("idle"); setStatus(auto ? t(yesNoQ() ? "heardNothingAuto" : "heardNothing") : ""); settle(); return; }
    const type = mr.mimeType || "audio/webm";
    const form = new FormData();
    form.append("audio", new Blob(chunks, { type }), type.includes("ogg") ? "speech.ogg" : type.includes("mp4") ? "speech.mp4" : "speech.webm");
    sendTurn(form);
  };
  mr.start(250);
  setMode("listening");
  setStatus(auto ? autoLabel() : t("listening"));
  requestAnimationFrame(tick);
}
function stopRecording() {
  if (rec && rec.mr && rec.mr.state === "recording") rec.mr.stop();
  if (rec && rec.sr) rec.sr.stop();
}
// No Sarvam key on the server: Chrome's own recognition keeps it voice-first.
function startBrowserRecognition({ auto }) {
  if (!SR) { offerTyping(); return; }
  const sr = new SR();
  sr.lang = UI_CODE[I.lang] || "hi-IN";
  sr.interimResults = false;
  let got = false;
  const started = performance.now();
  rec = { sr };
  sr.onresult = (e) => { got = true; const f = new FormData(); f.append("text", e.results[0][0].transcript); sendTurn(f); };
  sr.onend = () => {
    // Chrome stops at the first silence; after a question keep listening until AUTO_WAIT runs out.
    if (!got && auto && rec && rec.sr === sr && performance.now() - started < AUTO_WAIT) { try { sr.start(); return; } catch (e) { /* fall through */ } }
    rec = null;
    if (!got) { setMode("idle"); setStatus(t(auto && yesNoQ() ? "heardNothingAuto" : "heardNothing")); settle(); }
  };
  sr.start();
  setMode("listening");
  setLevel(0.45);
  setStatus(auto ? autoLabel() : t("listening"));
}

// ---------- reminder notes by voice ----------
// After the owner's spoken yes, open WhatsApp with each note typed in; the owner taps send there (WhatsApp never
// lets a page send by itself). The first opens at once; if the browser blocks it, or for the rest, a button does.
function sendQueue(list) {
  const q = list.slice();
  const bar = $("sendBar") || (() => { const b = el("div", "sendbar"); b.id = "sendBar"; document.body.append(b); return b; })();
  const next = () => {
    const r = q.shift();
    if (!r) { bar.remove(); return; }
    const w = window.open(waLink(r.phone, r.text), "_blank"); if (w) w.opener = null;
    show();
  };
  const show = () => {
    bar.innerHTML = "";
    if (!q.length) { setTimeout(() => bar.remove(), 4000); return; }
    const b = el("button", "", `WhatsApp → ${q[0].name} (${q.length})`);
    b.onclick = next;
    const x = el("button", "ghost", "✕"); x.onclick = () => bar.remove();
    bar.append(b, x);
  };
  const w = window.open(waLink(q[0].phone, q[0].text), "_blank");
  if (w) { w.opener = null; q.shift(); }   // blocked (no tap behind a voice yes): the button opens it instead
  show();
}

// ---------- wake word: "Khata" ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
// Two ways to hear "Khata": the browser's own recognition ("sr", Chrome), or, where that's missing or can't reach
// its service, our own: a voice detector on the mic sends each short phrase to the server's speech-to-text ("mic").
const wake = { sr: null, mic: null, mode: SR ? "sr" : "mic", allowed: false, hit: false, timer: 0, startedAt: 0, delay: 300,
               stopping: false, lastError: "" };
const wakeOn = () => !!(wake.sr || wake.mic);
const canWake = () => !!SR || !!config.speech;
// Speech recognisers spell "khata" many ways; accept the common ones in any script.
const WAKE_WORDS = new Set(["खाता", "खाते", "खता", "खाटा", "काता", "कथा", "खत्ता", "खट्टा", "खटा", "कटा", "काटा", "खात", "काते", "कादा", "खाथा",
  "ಖಾತೆ", "ಖಾತಾ", "ಖಾತ", "ಕಾತೆ", "ಖಾತೇ", "cutter", "kata", "kaata", "khatta", "katha", "khata", "khaata"]);
const WAKE_LATIN = /^k+h?a+t+h?a+[ah]?$/;            // khata, khaata, katha, khatha, kaataa…
const LIKHO = new Set(["likho", "likh", "likhna", "लिखो", "लिख", "लिखना", "ಬರೆ", "ಬರೆಯಿರಿ", "ಬರಿ"]);
// Speech-to-text may write "khata" in any Indian script (ਖਾਤਾ, খাতা, ખાતા, ಖಾತೆ, காதா…). These scripts share one
// Unicode layout, so shift each letter into Devanagari (ਖਾਤਾ → खाता) and check that.
const INDIC_BLOCKS = [0x0980, 0x0A00, 0x0A80, 0x0B00, 0x0B80, 0x0C00, 0x0C80, 0x0D00];   // Bengali … Malayalam
function toDevanagari(w) {
  let out = "";
  for (const ch of w) {
    const c = ch.codePointAt(0), base = INDIC_BLOCKS.find((b) => c >= b && c < b + 0x80);
    if (base === undefined) { out += ch; continue; }
    const off = c - base;
    if (off === 0x71 || off === 0x70) continue;   // Gurmukhi addak / tippi
    out += String.fromCodePoint(0x0900 + off);
  }
  return out;
}
const URDU_WAKE = new Set(["کھاتا", "کھاتہ", "کھاتے", "کھتا", "خاتا", "کاتا"]);
const isWake = (w) => WAKE_WORDS.has(w) || WAKE_LATIN.test(w) || URDU_WAKE.has(w) || WAKE_WORDS.has(toDevanagari(w));
// The wake word as the first or second word ("khata …", "ok khata likho, …").
function matchWake(text) {
  const words = text.toLowerCase().replace(/[.,!?।॥"'’“”:;\-]/g, " ").trim().split(/\s+/).filter(Boolean);
  const at = words.slice(0, 2).findIndex(isWake);
  if (at < 0) return null;
  let n = at + 1;
  if (words[n] && (LIKHO.has(words[n]) || LIKHO.has(toDevanagari(words[n])))) n += 1;
  return { rest: words.slice(n).join(" ") };
}
function matchResult(r) {             // check every alternative the recogniser offers
  for (let k = 0; k < r.length; k++) { const m = matchWake(r[k].transcript); if (m) return m; }
  return null;
}
// While listening for "Khata", show faintly what the browser hears, so it's clear it is working.
let heardTimer = 0;
function showWakeHeard(text) {
  if (rec || state.busy || speakingNow) return;
  $("heard").textContent = "👂 " + text;
  $("talk").classList.remove("faded");
  clearTimeout(heardTimer);
  heardTimer = setTimeout(() => { if ($("heard").textContent.startsWith("👂")) $("heard").textContent = ""; }, 2500);
}
const WAKE_ERR = {
  hi: { "not-allowed": "माइक की इजाज़त नहीं मिली। ब्राउज़र में माइक allow करें।", "service-not-allowed": "इस ब्राउज़र में आवाज़ पहचान बंद है। Chrome खोलें या त्रिकोण दबाएँ।",
        network: "आवाज़ पहचान सर्वर नहीं मिला। Chrome खोलें या त्रिकोण दबाएँ।", "audio-capture": "माइक नहीं मिला।" },
  en: { "not-allowed": "Microphone blocked. Allow the mic for this site.", "service-not-allowed": "Speech recognition is off in this browser. Use Chrome, or tap the triangle.",
        network: "Can't reach the browser's speech service. Use Chrome, or tap the triangle.", "audio-capture": "No microphone found." },
  kn: { "not-allowed": "ಮೈಕ್ ಅನುಮತಿ ಸಿಗಲಿಲ್ಲ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮೈಕ್ allow ಮಾಡಿ.", "service-not-allowed": "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ ಇಲ್ಲ. Chrome ತೆರೆಯಿರಿ ಅಥವಾ ತ್ರಿಕೋನ ಒತ್ತಿ.",
        network: "ಧ್ವನಿ ಗುರುತಿಸುವ ಸರ್ವರ್ ಸಿಗಲಿಲ್ಲ. Chrome ತೆರೆಯಿರಿ ಅಥವಾ ತ್ರಿಕೋನ ಒತ್ತಿ.", "audio-capture": "ಮೈಕ್ ಸಿಗಲಿಲ್ಲ." },
};
function armWake() {
  if (!$("wake").checked || !wake.allowed || document.hidden || rec || state.busy || speakingNow || wakeOn()) return;
  if (wake.mode === "mic") return armMicWake();
  if (!SR) return;
  const sr = new SR();
  sr.continuous = true;
  sr.interimResults = true;
  sr.maxAlternatives = 3;
  sr.lang = UI_CODE[I.lang] || "hi-IN";
  wake.stopping = false;
  wake.hit = false;
  sr.onresult = (e) => {
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i], m = matchResult(r);
      if (!wake.hit) showWakeHeard(r[0].transcript);
      if (!m) continue;
      if (!wake.hit) {          // heard it: light up now, decide when the phrase ends
        wake.hit = true;
        bloom();
        clearTimeout(wake.timer);
        wake.timer = setTimeout(() => fireWake(""), 1800);
      }
      if (r.isFinal) { fireWake(m.rest); return; }
    }
  };
  sr.onerror = (e) => {
    const msg = (WAKE_ERR[I.lang] || WAKE_ERR.en)[e.error];
    if (msg) { wake.lastError = msg; setStatus(msg); }
    // No speech service in this browser: switch to our own listener (server speech-to-text).
    if (["service-not-allowed", "network", "language-not-supported"].includes(e.error) && config.speech) {
      wake.mode = "mic"; wake.lastError = ""; setStatus(""); return;
    }
    // A blocked or missing mic: stop retrying; the triangle still works.
    if (["not-allowed", "service-not-allowed", "network", "audio-capture"].includes(e.error)) { wake.allowed = false; showArm(e.error === "not-allowed"); }
  };
  sr.onend = () => {
    if (wake.sr !== sr) return;
    wake.sr = null;
    body.classList.remove("armed");
    if (wake.stopping || !wake.allowed) return;
    if (wake.mode === "mic") { setTimeout(armWake, 200); return; }
    // The browser ends recognition now and then: start again, backing off if it keeps ending at once.
    const lasted = performance.now() - wake.startedAt;
    wake.delay = lasted < 1500 ? Math.min(wake.delay * 2, 10000) : 300;
    setTimeout(armWake, wake.delay);
    if (!rec && !state.busy && !speakingNow) idleStatus();
  };
  try { sr.start(); } catch (e) { setStatus(String(e.message || e)); return; }
  wake.lastError = "";
  wake.sr = sr;
  wake.startedAt = performance.now();
  body.classList.add("armed");
  if (!rec && !state.busy && !speakingNow) idleStatus();
}
function disarmWake() {
  clearTimeout(wake.timer);
  stopMicWake();
  if (!wake.sr) return;
  const sr = wake.sr;
  wake.stopping = true;
  wake.sr = null;
  try { sr.abort(); } catch (e) { /* ignore */ }
  body.classList.remove("armed");
}
// ---- our own wake listener: voice detector + server speech-to-text ----
const MIC_FRAME = 2048;
async function armMicWake() {
  if (!config.speech || wake.micPending) return;
  const ac = getAC();
  if (!ac) return;
  let stream;
  wake.micPending = true;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
  catch (e) { wake.allowed = false; wake.lastError = (WAKE_ERR[I.lang] || WAKE_ERR.en)["not-allowed"]; setStatus(wake.lastError); showArm(true); return; }
  finally { wake.micPending = false; }
  // Something else started while we waited for the mic: give it back.
  if (wake.mic || rec || state.busy || speakingNow || !wake.allowed || !$("wake").checked) { stream.getTracks().forEach((x) => x.stop()); return; }
  const src = ac.createMediaStreamSource(stream);
  const proc = ac.createScriptProcessor(MIC_FRAME, 1, 1);
  const mute = ac.createGain(); mute.gain.value = 0;     // the processor must reach the output to run; keep it silent
  src.connect(proc); proc.connect(mute); mute.connect(ac.destination);
  const rate = ac.sampleRate, frameMs = (MIC_FRAME / rate) * 1000;
  const m = { stream, src, proc, mute, pre: [], clip: null, quiet: 0, loudMs: 0, noise: 0.008, started: performance.now(), inflight: false };
  wake.mic = m;
  proc.onaudioprocess = (ev) => {
    if (wake.mic !== m) return;
    const x = ev.inputBuffer.getChannelData(0);
    let sum = 0; for (let i = 0; i < x.length; i++) sum += x[i] * x[i];
    const rms = Math.sqrt(sum / x.length);
    const frame = new Float32Array(x);
    const loud = rms > Math.max(0.012, m.noise * 3);
    if (!m.clip) {
      if (!loud) m.noise = m.noise * 0.95 + rms * 0.05;           // learn the shop's background level
      m.pre.push(frame); if (m.pre.length > 6) m.pre.shift();     // ~250 ms kept from before the voice starts
      if (loud && performance.now() - m.started > 500) { m.clip = [...m.pre]; m.pre = []; m.quiet = 0; m.loudMs = 0; }
      return;
    }
    m.clip.push(frame);
    if (loud) { m.quiet = 0; m.loudMs += frameMs; } else m.quiet += frameMs;
    const lenMs = m.clip.length * frameMs;
    if (m.quiet > 650 || lenMs > 6000) {                          // the phrase ended (or ran long)
      const clip = m.clip; m.clip = null;
      if (m.loudMs >= 200 && !m.inflight) checkClip(m, clip, rate);
    }
  };
  wake.lastError = "";
  body.classList.add("armed");
  if (!rec && !state.busy && !speakingNow) idleStatus();
}
function stopMicWake() {
  const m = wake.mic;
  if (!m) return;
  wake.mic = null;
  try { m.proc.onaudioprocess = null; m.src.disconnect(); m.proc.disconnect(); m.mute.disconnect(); } catch (e) { /* ignore */ }
  m.stream.getTracks().forEach((x) => x.stop());
  body.classList.remove("armed");
}
// 16 kHz mono WAV from the captured frames.
function toWav(frames, rate) {
  const n = frames.reduce((a, f) => a + f.length, 0), ratio = rate / 16000, out = Math.floor(n / ratio);
  const buf = new ArrayBuffer(44 + out * 2), v = new DataView(buf);
  const w = (o, str) => { for (let i = 0; i < str.length; i++) v.setUint8(o + i, str.charCodeAt(i)); };
  w(0, "RIFF"); v.setUint32(4, 36 + out * 2, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
  v.setUint16(22, 1, true); v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  w(36, "data"); v.setUint32(40, out * 2, true);
  const all = new Float32Array(n); let o = 0; for (const f of frames) { all.set(f, o); o += f.length; }
  for (let i = 0; i < out; i++) {
    const a = Math.floor(i * ratio), b = Math.min(n, Math.floor((i + 1) * ratio));
    let s = 0; for (let j = a; j < b; j++) s += all[j]; s /= Math.max(1, b - a);
    v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}
async function checkClip(m, frames, rate) {
  m.inflight = true;
  try {
    const f = new FormData();
    f.append("audio", toWav(frames, rate), "wake.wav");
    f.append("ui_lang", UI_CODE[I.lang] || "hi-IN");
    const res = await fetch(K(`${API}/api/stt`), { method: "POST", body: f });
    if (!res.ok) return;
    const { transcript } = await res.json();
    if (!transcript || wake.mic !== m) return;
    showWakeHeard(transcript);
    const hit = matchWake(transcript);
    if (hit) { wake.hit = true; bloom(); fireWake(hit.rest); }
  } catch (e) { /* offline: keep listening */ } finally { m.inflight = false; }
}

function fireWake(rest) {
  if (!wake.hit) return;
  wake.hit = false;
  clearTimeout(wake.timer);
  disarmWake();
  clearNudge();
  closeSheets();
  // "Khata, Ramesh ko 200 udhaar" in one breath: send what followed the wake word.
  if (rest.split(/\s+/).filter(Boolean).length >= 2) sendText(rest);
  else setTimeout(() => startRecording(), 250);
}
function showArm(show) { $("arm").hidden = !show; }
// Whenever nothing is happening, go back to listening for "Khata".
function settle() {
  setTimeout(() => {
    if (rec || state.busy || speakingNow) return;
    setMode("idle");
    armWake();
    idleStatus();
  }, 350);
}
document.addEventListener("visibilitychange", () => { if (document.hidden) disarmWake(); else settle(); });

// ---------- nudges when nobody answers (never saves on silence) ----------
let nudgeTimer = null, lastReply = null;
function clearNudge() { clearTimeout(nudgeTimer); nudgeTimer = null; }
function scheduleNudge(data) {
  clearNudge();
  if (!data || !data.awaiting) return;
  const waitingFor = data.awaiting;
  let step = 0;
  const fire = () => {
    if (state.awaiting !== waitingFor) return;
    if (state.busy || rec || speakingNow) { nudgeTimer = setTimeout(fire, 5000); return; }
    const d = lastReply && lastReply.draft;
    const what = d && d.name && d.amount ? t("nudgeWhat", { name: d.name, amount: rupees(d.amount) }) : "";
    let text;
    if (step === 0) { const lines = t("nudges"); text = what ? lines[Math.floor(Math.random() * lines.length)].replaceAll("{what}", what) : t("nudgeGeneric"); }
    else text = t("nudgeLast");
    showReply(text, "");
    speak(text, state.lang, () => { if (step === 1 && $("handsfree").checked) startRecording({ auto: true }); });
    step += 1;
    if (step < 2) nudgeTimer = setTimeout(fire, 30000);
  };
  nudgeTimer = setTimeout(fire, 15000);
}

// ---------- talking to the server ----------
async function sendTurn(form) {
  if (state.busy) return;
  clearNudge();
  disarmWake();
  state.busy = true;
  body.classList.remove("err");
  setMode("thinking");
  setStatus(t("thinking"));
  form.append("session", SESSION_ID);
  form.append("ui_lang", UI_CODE[I.lang] || "hi-IN");
  form.append("quick", $("quick").checked ? "1" : "0");
  let data = null;
  try {
    const res = await fetch(K(`${API}/api/khata/turn`), { method: "POST", body: form });
    try { data = await res.json(); } catch (_) { throw new Error(t("offline")); }
    if (!res.ok) throw new Error(data.detail || res.statusText);
  } catch (e) {
    state.busy = false;
    body.classList.add("err");
    setMode("idle");
    showReply(e instanceof TypeError ? t("offline") : e.message, "");
    setStatus("");
    settle();
    return;
  }
  state.busy = false;
  lastReply = data;
  render(data);
  if (data.saved) chime();
  speak(data.reply, data.lang, () => {
    if (data.saved) setStatus(t("savedS"));
    scheduleNudge(data);
    // Every question ("किसके लिए?", "कितने का?", "लिख दूँ?") opens the mic for the answer.
    if ($("handsfree").checked && data.awaiting) {
      setTimeout(() => startRecording({ auto: true }), 150);
    }
  });
  if (data.saved || data.undone) refreshLedger(data.saved && data.saved.customer && data.saved.customer.id);
}
function sendText(text) { const f = new FormData(); f.append("text", text); sendTurn(f); }

// ---------- rendering a reply ----------
let fadeTimer = 0;
function showReply(reply, heard) {
  $("reply").textContent = reply || "";
  $("heard").textContent = heard ? `${t("youSaid")}: "${heard}"` : "";
  $("talk").classList.remove("faded");
  clearTimeout(fadeTimer);
}
function scheduleFade() {
  clearTimeout(fadeTimer);
  fadeTimer = setTimeout(() => { if (!state.awaiting && !speakingNow && !rec && !state.busy) $("talk").classList.add("faded"); }, 8000);
}
const INTENT = {
  hi: { entry: "एंट्री", cancel: "रद्द", undo: "हटाओ", confirm: "पक्का", unclear: "समझ नहीं आया", query: "सवाल" },
  en: { entry: "Entry", cancel: "Cancel", undo: "Undo", confirm: "Confirm", unclear: "Not clear", query: "Question" },
  kn: { entry: "ಎಂಟ್ರಿ", cancel: "ರದ್ದು", undo: "ಹಿಂದಕ್ಕೆ", confirm: "ಖಚಿತ", unclear: "ಅರ್ಥವಾಗಲಿಲ್ಲ", query: "ಪ್ರಶ್ನೆ" },
};
function readingText(r) {
  if (!r) return "";
  const parts = [(INTENT[I.lang] || {})[r.intent] || r.intent];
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
  row(t("howAi"), tr.ai ? readingText(tr.ai) : config.llm ? "—" : t("howAiOff"), tr.ai ? "" : "faint");
  if (d.awaiting === "confirm" || d.quick || d.saved) {
    const names = { amount: t("fAmount"), type: t("fType"), name: t("fName") };
    let result;
    if (d.quick) result = t("howQuick");
    else if (tr.differ && tr.differ.length) result = t("howDiffer", { f: tr.differ.map((f) => names[f] || f).join(", ") });
    else if (d.saved) result = "✅ " + t("savedS");
    else result = tr.ai ? t("howAgree") : t("howRulesOnly");
    row(t("howResult"), result, tr.differ && tr.differ.length ? "warn" : "ok");
    const w = d.warnings || [];
    if (!d.saved || d.quick) row(t("howChecks"), w.length ? w.map((k) => (k === "duplicate" ? t("warnDuplicate") : t("warnUnusual"))).join(" · ") : t("howChecksOk"), w.length ? "warn" : "ok");
  }
  for (const f of tr.item_fixes || []) row("🔁", f);
  if (d.timing_ms) row(t("howTime"), `${(d.timing_ms.total / 1000).toFixed(1)} s`);
  box.hidden = false;
}
function setTint(type) {
  body.classList.toggle("k-udhaar", type === "udhaar"); body.classList.toggle("k-jama", type === "jama");
}
function hideDraft(now) {
  const card = $("draft");
  setTint(null);
  if (card.hidden) return;
  if (now) { card.hidden = true; body.classList.remove("drafting"); return; }
  card.classList.add("leaving");
  setTimeout(() => { card.hidden = true; card.classList.remove("leaving"); body.classList.remove("drafting"); }, 420);
}
function render(d) {
  state.lang = d.lang || state.lang;
  state.awaiting = d.awaiting;
  showReply(d.reply, d.transcript);
  renderHow(d);
  const draft = d.draft, card = $("draft");
  if (d.saved) {
    pulse("var(--green)");
    setStatus(t("savedS"));
    if (!card.hidden) {   // stamp the slip that was just confirmed, then let it go
      const s = el("div", "stampd", t("savedS"));
      card.append(s);
      $("yesBtn").parentElement.hidden = true;
      setTimeout(() => { s.remove(); hideDraft(); $("yesBtn").parentElement.hidden = false; }, 1600);
    }
    setTint(null);
  } else if (d.undone) {
    pulse("#8f8f8f");
    hideDraft();
  } else if (draft && draft.name) {
    card.hidden = false;
    card.classList.remove("leaving");
    body.classList.add("drafting");
    $("dName").textContent = draft.name;
    $("dKind").textContent = draft.type === "jama" ? t("jama") : draft.type === "udhaar" ? t("udhaar") : "?";
    $("dKind").className = "kind mono " + (draft.type || "");
    $("dAmount").textContent = draft.amount ? rupees(draft.amount) : "₹ ?";
    setTint(draft.type);
    const ul = $("dLines");
    ul.innerHTML = "";
    for (const l of draft.lines || []) {
      const li = el("li");
      li.append(el("span", "", l.item.charAt(0).toUpperCase() + l.item.slice(1) + (l.qty ? ` · ${l.qty}` : "")), el("span", "", rupees(l.price)));
      ul.append(li);
    }
    ul.hidden = !(draft.lines || []).length;
    $("dMeta").textContent = [!(draft.lines || []).length && draft.items, draft.due_date && t("due") + ": " + fmtDate(draft.due_date)].filter(Boolean).join(" · ");
    const checks = $("dChecks");
    checks.innerHTML = "";
    if (draft.new_customer || (!draft.customer_id && d.awaiting === "confirm_new_customer")) checks.append(el("span", "", t("newCustomer")));
    for (const f of d.item_fixes || []) checks.append(el("span", "", `${t("fixed")}: ${f}`));
    for (const w of d.warnings || []) checks.append(el("span", "warn", w === "duplicate" ? t("warnDuplicate") : t("warnUnusual")));
    $("yesBtn").hidden = !["confirm", "confirm_new_customer"].includes(d.awaiting);
  } else {
    hideDraft();
  }
  const box = $("options");
  box.innerHTML = "";
  box.hidden = !(d.options && d.options.length && d.awaiting === "which_customer");
  // Two customers can share a full name: show what each owes, and answer by position ("pehla"), never by the name.
  (d.options || []).forEach((o, i) => { const b = el("button", "", o.label || o.name); b.onclick = () => sendText(PICK[i] || o.name); box.append(b); });
  if (d.saved) {
    $("receipt").hidden = false;
    $("receiptText").textContent = d.saved.receipt;
    $("receiptPlay").onclick = () => speak(d.saved.receipt, d.saved.customer.language || "hi-IN");
    const c = d.saved.customer;
    $("receiptWa").href = waLink(c.phone, d.saved.receipt);
    $("receiptWa").textContent = c.phone ? t("waSend") : t("waNoNum");
  }
  if (d.view === "customer" && d.customer) showPerson(d.customer.id);
  if (d.view === "reminders" || d.view === "dues") { refreshLedger(); openPanel(); }
  if (d.send && d.send.length) sendQueue(d.send);
  if (!d.awaiting) scheduleFade();
}

// ---------- the khata panel ----------
async function refreshLedger(flashId) {
  let data;
  try { data = await (await fetch(K(`${API}/api/khata/ledger`))).json(); } catch (e) { setStatus(t("offline")); return; }
  $("totalDue").textContent = rupees(data.total_due);
  $("windowNote").textContent = data.reminder_window_open ? t("windowOpen") : t("windowClosed");
  // today
  let today = data.today;
  if (!today) {
    const day = new Date().toDateString();
    today = { udhaar: 0, udhaar_count: 0, jama: 0, jama_count: 0 };
    for (const e of data.recent || []) if (new Date(e.created_at).toDateString() === day) { today[e.type] += e.amount; today[e.type + "_count"] += 1; }
  }
  $("tU").textContent = rupees(today.udhaar); $("tUc").textContent = t("entriesN", { n: today.udhaar_count });
  $("tJ").textContent = rupees(today.jama); $("tJc").textContent = t("entriesN", { n: today.jama_count });
  const net = today.jama - today.udhaar;
  $("tN").textContent = (net < 0 ? "−" : "") + rupees(Math.abs(net));
  $("tN").className = net < 0 ? "owe" : net > 0 ? "paid" : "";
  const tot = today.udhaar + today.jama || 1;
  $("barU").style.width = (100 * today.udhaar / tot) + "%";
  $("barJ").style.width = (100 * today.jama / tot) + "%";
  // saved entries, newest first
  const rl = $("recent");
  rl.innerHTML = "";
  if (!(data.recent || []).length) rl.append(el("li", "grey small", t("noneYet")));
  for (const e of data.recent || []) {
    const li = el("li", "click");
    if (e.customer_id === flashId) li.classList.add("flash");
    const when = new Date(e.created_at);
    const whenText = when.toDateString() === new Date().toDateString()
      ? when.toLocaleTimeString(t("locale"), { hour: "numeric", minute: "2-digit" }) : when.toLocaleDateString(t("locale"), { day: "numeric", month: "short" });
    const main = el("div", "main");
    main.append(el("strong", "", e.name), el("span", "", [e.type === "jama" ? t("jama") : t("udhaar"), e.items, whenText].filter(Boolean).join(" · ")));
    li.append(el("span", "ico " + e.type, e.type === "jama" ? "↓" : "↑"), main,
              el("span", "amt " + (e.type === "jama" ? "paid" : "owe"), (e.type === "jama" ? "−" : "+") + rupees(e.amount)));
    li.onclick = () => showPerson(e.customer_id);
    rl.append(li);
  }
  // due today
  const rm = $("reminders");
  rm.innerHTML = "";
  if (!data.reminders.length) rm.append(el("li", "grey small", t("noneDue")));
  for (const r of data.reminders) {
    const li = el("li", "rem");
    const top = el("div", "row");
    top.style.justifyContent = "space-between";
    top.append(el("strong", "", r.name), el("span", "amt owe", rupees(r.balance)));
    const actions = el("div", "row");
    const play = el("button", "ghost", t("voice"));
    play.onclick = () => speak(r.text, r.language);
    actions.append(play);
    if (r.consent && r.phone && data.reminder_window_open) {
      const a = el("a", "ghost", t("waShort")); a.href = waLink(r.phone, r.text); a.target = "_blank"; a.rel = "noopener"; actions.append(a);
    } else actions.append(el("span", "grey small", !r.phone ? t("noPhone") : !r.consent ? t("noConsent") : t("sendHours")));
    li.append(top, el("p", "msg", r.text), actions);
    rm.append(li);
  }
  // customers
  const cl = $("customers");
  cl.innerHTML = "";
  for (const c of data.customers) {
    const li = el("li", "click");
    if (c.id === flashId) li.classList.add("flash");
    const main = el("div", "main");
    main.append(el("strong", "", c.name), el("span", "", c.due_date && c.balance > 0 ? t("due") + ": " + fmtDate(c.due_date) : ""));
    li.append(el("span", "ico person", [...c.name][0].toUpperCase()), main,
              el("span", "amt " + (c.balance > 0 ? "owe" : "paid"), c.balance > 0 ? rupees(c.balance) : c.balance < 0 ? "+" + rupees(-c.balance) : t("clear")));
    li.onclick = () => showPerson(c.id);
    cl.append(li);
  }
}

async function showPerson(id) {
  let c;
  try { c = await (await fetch(K(`${API}/api/khata/customer/${id}`))).json(); } catch (e) { return; }
  const box = $("person");
  box.dataset.id = id;
  $("pName").textContent = c.name;
  $("pBal").textContent = c.balance > 0 ? `${t("owes")} ${rupees(c.balance)}` : c.balance < 0 ? `${t("advance")} ${rupees(-c.balance)}` : t("settled");
  $("pBal").className = "pBal " + (c.balance > 0 ? "owe" : "paid");
  $("pPhone").value = c.phone ? c.phone.replace(/^91/, "") : "";
  $("pLang").value = c.language || "hi-IN";
  $("pConsent").checked = !!c.reminder_consent;
  $("pConsentAt").textContent = c.consent_at ? `${t("saidYesAt")}: ${new Date(c.consent_at).toLocaleString(t("locale"))}` : "";
  $("pQr").src = K(`${API}/api/khata/customer/${id}/qr.png?t=${Date.now()}`);
  fetch(K(`${API}/api/khata/customer/${id}/share`)).then((r) => r.json()).then((s) => { $("pQrLink").href = API + s.path; }).catch(() => {});
  const ul = $("pEntries");
  ul.innerHTML = "";
  for (const e of c.entries) {
    const li = el("li");
    const main = el("div", "main");
    main.append(el("strong", "", e.type === "jama" ? t("jama") : t("udhaar")),
                el("span", "", [new Date(e.created_at).toLocaleDateString(t("locale")), e.items, e.heard && e.heard !== "(demo data)" ? `"${e.heard}"` : ""].filter(Boolean).join(" · ")));
    li.append(el("span", "ico " + e.type, e.type === "jama" ? "↓" : "↑"), main,
              el("span", "amt " + (e.type === "jama" ? "paid" : "owe"), (e.type === "jama" ? "−" : "+") + rupees(e.amount)));
    ul.append(li);
  }
  box.classList.add("open");
  box.setAttribute("aria-hidden", "false");
  $("backdrop").hidden = false;
}
function closePerson() { $("person").classList.remove("open"); $("person").setAttribute("aria-hidden", "true"); if (!$("sheet").classList.contains("open") || desktop()) $("backdrop").hidden = true; }
function openPanel() {
  $("sheet").classList.add("open");
  $("sheet").setAttribute("aria-hidden", "false");
  if (!desktop()) { $("backdrop").hidden = false; body.classList.add("panel"); }
}
// No mic (blocked, missing, or no speech service): never a dead end. Open the khata at the typing box.
function offerTyping() {
  setMode("idle");
  setStatus(t("noMicType"));
  openPanel();
  setTimeout(() => { $("typed").scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" }); $("text").focus({ preventScroll: true }); }, 350);
}
function closePanel() {
  if (desktop()) return;
  $("sheet").classList.remove("open");
  $("sheet").setAttribute("aria-hidden", "true");
  $("backdrop").hidden = true;
  body.classList.remove("panel");
}
function closeSheets() { closePerson(); closePanel(); }

// any tap on empty space opens the khata
document.addEventListener("click", (e) => {
  getAC();
  if (e.target.closest("button, a, input, select, label, form, .draft, .sheet, .top, .backdrop, .options")) return;
  if (!$("sheet").classList.contains("open")) openPanel();
});
$("hint").style.pointerEvents = "none";
$("backdrop").onclick = () => { if ($("person").classList.contains("open")) closePerson(); else closePanel(); };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { if ($("person").classList.contains("open")) closePerson(); else closePanel(); } });
// drag a sheet down by its handle to close it
for (const sheet of [$("sheet"), $("person")]) {
  const h = sheet.querySelector(".handle");
  let y0 = null;
  h.addEventListener("pointerdown", (e) => { y0 = e.clientY; h.setPointerCapture(e.pointerId); sheet.style.transition = "none"; });
  h.addEventListener("pointermove", (e) => { if (y0 != null) sheet.style.transform = `translateY(${Math.max(0, e.clientY - y0)}px)`; });
  h.addEventListener("pointerup", (e) => {
    const dy = e.clientY - y0; y0 = null; sheet.style.transition = ""; sheet.style.transform = "";
    if (dy > 80) sheet === $("person") ? closePerson() : closePanel();
  });
}
// swipe up on the stage opens it
let touchY = null;
$("stage").addEventListener("touchstart", (e) => { touchY = e.touches[0].clientY; }, { passive: true });
$("stage").addEventListener("touchend", (e) => { if (touchY != null && touchY - e.changedTouches[0].clientY > 60) openPanel(); touchY = null; }, { passive: true });

// ---------- wiring ----------
const remember = (id, key, def) => {
  try { $(id).checked = (localStorage.getItem(key) ?? def) !== "0"; } catch (e) { $(id).checked = def !== "0"; }
  $(id).addEventListener("change", () => { try { localStorage.setItem(key, $(id).checked ? "1" : "0"); } catch (e) { /* ignore */ } });
};
remember("quick", "khata-quick-v3", "1");   // on: small amounts save at once, big ones wait for a yes
remember("handsfree", "khata-handsfree", "1");
remember("chime", "khata-chime", "1");
remember("wake", "khata-wake", "1");
$("wake").addEventListener("change", () => {
  if ($("wake").checked) { wake.allowed = true; armWake(); } else disarmWake();
  idleStatus();
});
$("mark").onclick = (e) => {
  e.stopPropagation();
  getAC();
  clearNudge();
  wake.allowed = canWake();
  showArm(false);
  closeSheets();
  rec ? stopRecording() : startRecording();
};
$("arm").onclick = () => {
  getAC();
  wake.allowed = true;
  showArm(false);
  try { localStorage.setItem("khata-armed", "1"); } catch (e) { /* ignore */ }
  armWake();
};
$("yesBtn").onclick = () => sendText("haan");
$("noBtn").onclick = () => sendText("nahi");
$("text").addEventListener("input", clearNudge);
$("typed").onsubmit = (e) => { e.preventDefault(); const v = $("text").value.trim(); if (v) { $("text").value = ""; sendText(v); } };
$("pClose").onclick = closePerson;
$("pForm").onsubmit = async (e) => {
  e.preventDefault();
  const id = $("person").dataset.id;
  const f = new FormData();
  f.append("phone", $("pPhone").value.trim());
  f.append("language", $("pLang").value);
  f.append("consent", $("pConsent").checked ? "true" : "false");
  await fetch(K(`${API}/api/khata/customer/${id}`), { method: "POST", body: f });
  await showPerson(id);
  refreshLedger();
};
$("resetDemo").onclick = async () => {
  const f = new FormData();
  f.append("pin", prompt("Reset PIN") || "");
  const res = await fetch(K(`${API}/api/khata/reset-demo`), { method: "POST", body: f });
  if (res.ok) location.reload(); else setStatus(t("resetFailed") + " (" + res.status + ")");
};
for (const b of document.querySelectorAll(".langs button")) b.onclick = () => {
  if (b.dataset.lang === I.lang) return;
  I.set(b.dataset.lang);
  SESSION_ID = newId();
  state.lang = UI_CODE[I.lang];
  state.awaiting = null;
  hideDraft(true);
  showReply("", "");
  applyText();
  renderModes();
  refreshLedger();
  disarmWake();
  settle();
  if ($("person").classList.contains("open")) showPerson($("person").dataset.id);
};
function renderModes() {
  $("modes").textContent = [config.speech ? t("modeSpeechOn") : t("modeSpeechOff"), config.llm ? t("modeAiOn", { p: config.llm }) : t("modeAiOff")].join(" · ");
}

(async function init() {
  applyText();
  setMode("idle");
  if (desktop()) openPanel();
  try { config = await (await fetch(`${API}/api/config`)).json(); } catch (e) { setStatus(t("offline")); body.classList.add("err"); }
  if (config.locked && !OWNER_KEY) { setStatus(t("needKey")); body.classList.add("err"); return; }
  if (!canWake()) { $("wakeRow").hidden = true; }
  renderModes();
  refreshLedger();
  idleStatus();
  if (canWake() && $("wake").checked) {
    // Mic already allowed and armed before: listen straight away. Otherwise one tap starts it (browsers need it).
    let granted = false;
    try { granted = (await navigator.permissions.query({ name: "microphone" })).state === "granted"; } catch (e) { /* Safari */ }
    let armedBefore = false;
    try { armedBefore = localStorage.getItem("khata-armed") === "1"; } catch (e) { /* ignore */ }
    if (granted && armedBefore) { wake.allowed = true; armWake(); }
    if (!wakeOn()) showArm(true);
  }
})();
