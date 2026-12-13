// Builds docs/Khata_Dost_pitch.pptx for the 13 Dec finale.
// Structured around the jury's four equal criteria: problem and market, competitive edge and adoption,
// technical depth, risks. Run from the repo root:  node docs/make_pptx.js   (needs `npm i pptxgenjs`)
const path = require("path");
const pptxgen = require("pptxgenjs");

const LINKS = {
  github: "github.com/Blop77/khata-dost-voice",
  live: "khata-dost-voice.vercel.app",
  video: "youtu.be/ZpQHA0AzN1M",
};
const IMG = path.join(__dirname, "img", "say-khata.jpg");
const OUT = path.join(__dirname, "Khata_Dost_pitch.pptx");

const K = {
  bg: "0B0B0C", card: "18181B", line: "2A2A2E", text: "F4F1EA", muted: "A09A90",
  red: "F0645A", green: "4CC38A", gold: "F2C14E",
};
const HEAD = "Arial", BODY = "Arial";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Khata Dost: a voice ledger for kirana udhaar";
pres.author = "Khata Dost";

let n = 0;
function base(section) {
  const s = pres.addSlide();
  s.background = { color: K.bg };
  n += 1;
  if (n > 1 && section) {
    s.addText(`Khata Dost  ·  ${section}`, { x: 0.5, y: 5.22, w: 6, h: 0.25, fontFace: BODY, fontSize: 9, color: K.muted, margin: 0, isTextBox: true });
    s.addText(String(n), { x: 8.9, y: 5.22, w: 0.6, h: 0.25, fontFace: BODY, fontSize: 9, color: K.muted, align: "right", margin: 0, isTextBox: true });
  }
  return s;
}
function head(s, kicker, title, kColor = K.gold) {
  s.addText(kicker.toUpperCase(), { x: 0.5, y: 0.35, w: 9, h: 0.28, fontFace: BODY, fontSize: 10.5, bold: true, color: kColor, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { x: 0.5, y: 0.62, w: 9, h: 0.75, fontFace: HEAD, fontSize: 24, bold: true, color: K.text, margin: 0, valign: "top", isTextBox: true });
}
function card(s, x, y, w, h, title, body, opts = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: K.card }, line: { color: K.line, width: 0.75 }, rectRadius: 0.08 });
  const runs = [];
  if (title) runs.push({ text: title, options: { bold: true, color: opts.tColor || K.text, fontSize: opts.tSize || 13, breakLine: true } });
  if (body) {
    const items = Array.isArray(body) ? body : [body];
    items.forEach((t, i) => runs.push({ text: t, options: { color: opts.bColor || K.muted, fontSize: opts.bSize || 11, bullet: Array.isArray(body) ? { indent: 12 } : false, paraSpaceBefore: i === 0 && title ? 4 : 2, breakLine: i < items.length - 1 } }));
  }
  s.addText(runs, { x: x + 0.15, y: y + 0.1, w: w - 0.3, h: h - 0.2, fontFace: BODY, valign: "top", margin: 0, isTextBox: true });
}
function stat(s, x, y, w, big, label, color) {
  s.addText(big, { x, y, w, h: 0.62, fontFace: HEAD, fontSize: 32, bold: true, color, margin: 0, isTextBox: true });
  s.addText(label, { x, y: y + 0.64, w, h: 0.62, fontFace: BODY, fontSize: 11, color: K.muted, margin: 0, valign: "top", isTextBox: true });
}
function table(s, rows, colW, y, opts = {}) {
  const fs = opts.fontSize || 10.5;
  const data = rows.map((r, i) => r.map((c, j) => ({
    text: c,
    options: {
      bold: i === 0 || (opts.boldFirstCol && j === 0), fontSize: i === 0 ? fs - 0.5 : fs, fontFace: BODY,
      color: i === 0 ? K.gold : (opts.hiRow === i ? K.text : (j === 0 ? K.text : K.muted)),
      fill: { color: opts.hiRow === i ? "22221F" : (i === 0 ? K.bg : K.card) },
      valign: "middle", margin: [4, 6, 4, 6],
    },
  })));
  s.addTable(data, { x: opts.x || 0.5, y, w: opts.w || 9, colW, border: { type: "solid", pt: 0.75, color: K.line } });
}

// 1 · Title
{
  const s = base("");
  s.addImage({ path: IMG, x: 4.6, y: 0.55, w: 5.0, h: 3.125, rounding: false });
  s.addShape(pres.shapes.RECTANGLE, { x: 4.6, y: 0.55, w: 5.0, h: 3.125, fill: { type: "none" }, line: { color: K.line, width: 1 } });
  s.addText("INDIA RUNS ON VOICE  ·  SMALL BUSINESS", { x: 0.5, y: 0.6, w: 4, h: 0.3, fontFace: BODY, fontSize: 10, bold: true, color: K.gold, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText("Khata Dost", { x: 0.5, y: 1.0, w: 4, h: 0.8, fontFace: HEAD, fontSize: 40, bold: true, color: K.text, margin: 0, isTextBox: true });
  s.addText("बोलो, खाता लिखो।", { x: 0.5, y: 1.8, w: 4, h: 0.5, fontFace: BODY, fontSize: 20, color: K.text, margin: 0, isTextBox: true });
  s.addText("A voice ledger for kirana udhaar. The owner says the entry while serving; it reads it back and saves only on a spoken “haan”.",
    { x: 0.5, y: 2.45, w: 3.8, h: 1.1, fontFace: BODY, fontSize: 13, color: K.muted, margin: 0, valign: "top", isTextBox: true });
  s.addText([
    { text: "Live  ", options: { color: K.muted } }, { text: LINKS.live, options: { color: K.text, hyperlink: { url: "https://" + LINKS.live }, breakLine: true } },
    { text: "Code  ", options: { color: K.muted } }, { text: LINKS.github, options: { color: K.text, hyperlink: { url: "https://" + LINKS.github }, breakLine: true } },
    { text: "Video  ", options: { color: K.muted } }, { text: LINKS.video, options: { color: K.text, hyperlink: { url: "https://" + LINKS.video } } },
  ], { x: 0.5, y: 3.95, w: 9, h: 0.85, fontFace: BODY, fontSize: 12, margin: 0, valign: "top", paraSpaceAfter: 3, isTextBox: true });
  s.addText("Built solo, dictated with Wispr Flow", { x: 4.6, y: 3.75, w: 5, h: 0.3, fontFace: BODY, fontSize: 10, color: K.muted, align: "right", margin: 0, isTextBox: true });
  s.addNotes("Open with the counter scene: the owner is weighing atta, the customer says 'likh lena', the owner has no free hand. Then go straight to the live demo.");
}

// 2 · Problem
{
  const s = base("Problem and market opportunity");
  head(s, "25% · Problem", "Udhaar keeps customers, and quietly loses money");
  card(s, 0.5, 1.5, 4.35, 3.45, "Who: the kirana owner at the counter", [
    "Age 25 to 60, speaks Hindi, Hinglish or a regional language; talks faster than they type.",
    "Writes credit in a paper bahi or keeps it in memory, many times a day.",
    "The entry happens while both hands are busy and a customer is waiting, so in the evening rush it gets skipped or written wrong.",
    "Month end: disputed amounts and small dues that are never collected.",
    "UPI records money that is paid. Udhaar is money that isn't, so no payment app sees it.",
  ], { bSize: 11.5 });
  stat(s, 5.15, 1.55, 2.1, "1 in 3", "kirana customers regularly buy on store credit (Flourish, 2022)", K.red);
  stat(s, 7.4, 1.55, 2.1, "84%", "of shopkeepers face bad debts (regional study, ~400 shops)", K.red);
  stat(s, 5.15, 3.0, 2.1, "1.4 Cr", "kirana stores in India (Ministry of Commerce, Jun 2026)", K.gold);
  stat(s, 7.4, 3.0, 2.1, "$658B", "grocery market; kiranas hold ~91% (Redseer 2026)", K.gold);
  s.addText("No credible national figure exists for udhaar losses; the pilot will measure it.", { x: 5.15, y: 4.55, w: 4.35, h: 0.4, fontFace: BODY, fontSize: 10, italic: true, color: K.muted, margin: 0, isTextBox: true });
  s.addNotes("Specific user, specific moment. Frequency: many credit entries per day per shop. Cost: skipped entries and disputed balances.");
}

// 3 · Solution: the spoken loop
{
  const s = base("Problem and market opportunity");
  head(s, "The solution", "The whole entry is spoken, in about 3 seconds");
  const steps = [
    ["1 · Owner says", "“रमेश को ढाई सौ का उधार, आटा 5 किलो, सोमवार तक”", K.text],
    ["2 · App reads back", "“Ramesh, उधार 250 रुपये, आटा 5 किलो, सोमवार तक। लिख दूँ?”", K.gold],
    ["3 · Owner says “हाँ”", "Mic re-opens by itself, so no second tap. Only a fresh yes saves.", K.green],
    ["4 · Saved + receipt", "“Ramesh का कुल बाकी 750.” Receipt in the customer’s language, sent in one tap.", K.red],
  ];
  steps.forEach(([t, b, c], i) => {
    const x = 0.5 + i * 2.3;
    card(s, x, 1.55, 2.1, 1.9, t, b, { tColor: c, bSize: 11.5 });
    if (i < 3) s.addText("→", { x: x + 2.08, y: 2.25, w: 0.24, h: 0.4, fontFace: BODY, fontSize: 16, color: K.muted, align: "center", margin: 0, isTextBox: true });
  });
  table(s, [
    ["Also by voice", "What happens"],
    ["“Sunita ne 300 jama kiya … nahi, 400”", "Only the amount changes, then it reads back again"],
    ["“किस किस का पैसा बाकी है?”", "Speaks the top five who owe most and the total"],
    ["“Aaj kisko yaad dilana hai?”", "Who is due today, each with a polite message in their language"],
  ], [3.6, 5.4], 3.62, { fontSize: 10.5 });
}

// 4 · Competitive edge
{
  const s = base("Competitive edge and adoption");
  head(s, "25% · Competitive edge", "Others make you type or read a screen. We don’t");
  table(s, [
    ["Today", "How an entry is made", "What is missing at the counter"],
    ["Paper bahi / memory", "Hand-written later", "Skipped in the rush, disputed at month end"],
    ["Khatabook, OkCredit", "Typed in an app (voice only as reminder calls)", "Needs a free hand, screens and reading"],
    ["Vyapar", "Billing and inventory software", "Built for invoices, not a 3-second udhaar"],
    ["VoiceKhata (100k+ installs)", "Voice to a GST bill, checked on screen", "No spoken read-back or spoken yes"],
    ["Khata Dost", "Spoken entry, spoken read-back, spoken yes", "Eyes-free and hands-free; receipt in customer’s language"],
  ], [2.4, 3.2, 3.4], 1.45, { fontSize: 10.5, boldFirstCol: true, hiRow: 5 });
  card(s, 0.5, 3.95, 4.4, 1.05, "Why owners switch", "It is faster than paper, because they already say the amount out loud. No reading, no typing, no English.", { bSize: 11 });
  card(s, 5.1, 3.95, 4.4, 1.05, "Why voice, here", "Both hands are on the goods and the customer is waiting. Voice is the only free channel at that moment.", { bSize: 11 });
}

// 5 · Hard to copy + adoption
{
  const s = base("Competitive edge and adoption");
  head(s, "25% · Adoption potential", "Hard to copy: trust, distribution and the customer side");
  card(s, 0.5, 1.5, 2.9, 2.0, "Trust", "Read-back, spoken yes, two readers cross-check amounts, big amounts digit by digit. A wrong rupee loses the owner; this is the moat.", { bSize: 11 });
  card(s, 3.55, 1.5, 2.9, 2.0, "Distribution", "FMCG distributor salesmen already visit every kirana weekly; kirana associations and UPI QR installers as second channels.", { bSize: 11 });
  card(s, 6.6, 1.5, 2.9, 2.0, "Data loop", "Every customer gets a receipt in their language. Customers see the shop’s name on it, which pulls the next shop in.", { bSize: 11 });
  table(s, [
    ["Realistic adoption (estimate)", "Shops", "Basis"],
    ["Pilot, weeks 1 to 10", "50", "One neighbourhood; I sit at the counter"],
    ["Year 1", "~2,000", "2 distributors × ~1,000 shops each, 1 in 2 activates"],
    ["Year 3", "~1 lakh", "0.7% of 1.4 Cr kiranas; Hindi belt and Maharashtra towns first"],
  ], [3.0, 1.2, 4.8], 3.68, { fontSize: 10.5 });
}

// 6 · Technical depth
{
  const s = base("Technical depth and relevance");
  head(s, "25% · Technical depth", "Not a chatbot: a ledger engine on top of speech APIs");
  const flow = [["Mic", K.muted], ["Sarvam STT\nor browser", K.muted], ["Rule parser\n+ AI reader", K.gold], ["Cross-check\n+ draft", K.gold], ["SQLite\nledger", K.green], ["Templates\n→ TTS", K.muted]];
  flow.forEach(([t, c], i) => {
    const x = 0.5 + i * 1.53;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.5, w: 1.3, h: 0.75, fill: { color: K.card }, line: { color: c, width: 1 }, rectRadius: 0.08 });
    s.addText(t, { x, y: 1.5, w: 1.3, h: 0.75, fontFace: BODY, fontSize: 10.5, bold: true, color: K.text, align: "center", valign: "middle", margin: 0, isTextBox: true });
    if (i < flow.length - 1) s.addText("→", { x: x + 1.28, y: 1.67, w: 0.27, h: 0.4, fontFace: BODY, fontSize: 14, color: K.muted, align: "center", margin: 0, isTextBox: true });
  });
  card(s, 0.5, 2.5, 5.4, 2.5, "What we built ourselves", [
    "Rule parser for Indian number words: ढाई सौ = 250, dedh hazaar, saadhe teen sau, Marathi अडीचशे.",
    "Conversation engine: draft, follow-up questions, corrections, undo that asks first.",
    "Name matching across scripts (रमेश = Ramesh = Rmesh); asks “which Ramesh?”.",
    "The AI never speaks a number: amounts come from the database through templates.",
    "Consent log, 8 am to 7 pm rule, customer pages, owner key, rate limits.",
  ], { bSize: 10.5 });
  stat(s, 6.15, 2.5, 1.6, "~2.6 s", "speech end to spoken reply", K.gold);
  stat(s, 7.9, 2.5, 1.6, "219", "automated tests, CI on every push", K.green);
  stat(s, 6.15, 3.75, 1.6, "5", "languages: Hindi, Hinglish, Marathi, Kannada, English", K.gold);
  stat(s, 7.9, 3.75, 1.6, "0 keys", "needed: docker compose up runs the core loop", K.green);
}

// 7 · Why voice suits the user
{
  const s = base("Technical depth and relevance");
  head(s, "Fits the user", "Works the way owners already talk, Hinglish included");
  table(s, [
    ["Owner says", "Khata Dost answers"],
    ["सुनीता को ढाई सौ का उधार", "लिख दिया: Sunita, उधार 250 रुपये। ग़लत हो तो “ग़लत” बोलिए।"],
    ["Ramesh ko 50 ka udhaar", "कौन से? Ramesh, Ramesh doodhwala  (two customers, one name)"],
    ["Mohan ko 2 packet chicks, 40 rupaye udhaar", "Saves Mohan as a new customer, with “chicks → chips”"],
    ["गणेशला अडीचशे उधार", "लिहिले: Ganesh, उधार 250 रुपये.  (Marathi)"],
    ["ಗಣೇಶ್‌ಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", "ಬರೆದೆ: Ganesh, ಸಾಲ 250 ರೂಪಾಯಿ.  (Kannada)"],
    ["Vijay ko 7200 ka udhaar", "Vijay (नया ग्राहक), 7200 रुपये, यानी 7 2 0 0। लिख दूँ?"],
  ], [4.2, 4.8], 1.45, { fontSize: 12.5 });
  s.addText("Wake word “Khata”, then hands-free: after every question the mic opens again for 3 to 5 seconds.",
    { x: 0.5, y: 4.6, w: 9, h: 0.4, fontFace: BODY, fontSize: 12, color: K.text, margin: 0, isTextBox: true });
}

// 8 · Risks with fallbacks
{
  const s = base("Risks and challenges");
  head(s, "25% · Risks", "What could kill it, and the fallback for each", K.red);
  table(s, [
    ["Risk", "Fallback (built today unless marked)"],
    ["Mishearing in a noisy shop: a wrong amount sends owners back to paper", "Read-back + spoken yes; rules and AI cross-check amounts and ask if they differ; digit-by-digit for big amounts; undo"],
    ["API cost: ~₹0.41 per entry (~₹400 per shop a month); TTS is ~74% of it", "Phone’s own voice cuts it to ~₹0.05; browser speech recognition with no key"],
    ["A service stops: gpt-4.1-mini retires 14 Jan 2027; Sarvam outage", "Rule parser runs with no AI at all; model is one config line (Claude wired in); open models (AI4Bharat) planned"],
    ["Consent and privacy: DPDP duties from ~May 2027; owner is responsible for customer data", "Consent with timestamp, opt-out in every message, stores no audio, owner key locks the ledger"],
    ["WhatsApp bans debt collection; templates can’t carry audio", "Messages are an account statement from the shop, 8 am to 7 pm only; voice note only after the customer taps"],
    ["Adoption: paper is free and familiar", "One button, faster than paper on day one; distributor onboarding (planned)"],
  ], [3.9, 5.1], 1.42, { fontSize: 10, boldFirstCol: true });
}

// 9 · What we don't know yet + launch
{
  const s = base("Risks and challenges");
  head(s, "Honest gaps", "What we don’t know yet, and how the launch answers it");
  card(s, 0.5, 1.5, 4.3, 3.5, "We don’t know yet", [
    "How much udhaar a shop carries and loses: no national data exists.",
    "Accuracy in a loud shop with real owners: tested so far at a simulated counter, with 219 automated tests, a 42-command stress test of hard inputs and a 90-question spoken check.",
    "Whether owners will pay, and how much.",
    "How Meta treats “account statement” templates from a kirana.",
  ], { bSize: 11, tColor: K.red });
  table(s, [
    ["When", "What", "How we’ll know"],
    ["Weeks 1–2", "10 shops, one market lane", "Owners finish entries unaided"],
    ["Weeks 3–10", "50-shop pilot", "70% still using in week 8; 95% saved right; median entry < 6 s"],
    ["Then", "Distributors onboard shops", "Overdue udhaar down 25% vs paper baseline"],
  ], [1.05, 1.75, 1.7], 1.5, { fontSize: 10, x: 5.0, w: 4.5 });
  s.addText("Model: the ledger is free; reminders and staff accounts are a small monthly fee once recovered money is larger than the fee.",
    { x: 5.0, y: 4.25, w: 4.5, h: 0.75, fontFace: BODY, fontSize: 10.5, color: K.muted, margin: 0, valign: "top", isTextBox: true });
}

// 10 · What's new for the finale
{
  const s = base("Finale additions");
  head(s, "New for the finale", "Faster at the counter, and still never silently wrong");
  card(s, 0.5, 1.5, 4.4, 3.45, "Faster", [
    "Small amounts save in one sentence; big or unusual ones still ask “लिख दूँ?”.",
    "Say “galat” or “wrong” to undo the last entry.",
    "Wake word “Khata” heard in any Indian script (खाता, ਖਾਤਾ, খাতা, ಖಾತೆ…).",
    "“Sabko reminder bhejo” + “haan” opens WhatsApp notes for due customers.",
  ], { bSize: 11.5, tColor: K.green });
  card(s, 5.1, 1.5, 4.4, 3.45, "Never silently wrong", [
    "Two customers, one name: it asks “which Ramesh?” before writing.",
    "Several entries in one breath: each is read back and needs its own yes.",
    "Items with their own prices: the total is added up by code, not guessed.",
    "“Who has paid me?” lists who paid and whose khata is cleared.",
  ], { bSize: 11.5, tColor: K.gold });
}

// 11 · Close
{
  const s = base("");
  s.addText("बोलो, खाता लिखो।", { x: 0.5, y: 1.3, w: 9, h: 0.9, fontFace: BODY, fontSize: 40, bold: true, color: K.text, align: "center", margin: 0, isTextBox: true });
  s.addText("The only khata where nothing has to be read or typed.", { x: 0.5, y: 2.25, w: 9, h: 0.5, fontFace: BODY, fontSize: 16, color: K.muted, align: "center", margin: 0, isTextBox: true });
  s.addText([
    { text: "Try it  ", options: { color: K.muted } }, { text: LINKS.live, options: { color: K.gold, hyperlink: { url: "https://" + LINKS.live } } },
    { text: "     Code  ", options: { color: K.muted } }, { text: LINKS.github, options: { color: K.gold, hyperlink: { url: "https://" + LINKS.github } } },
  ], { x: 0.5, y: 3.3, w: 9, h: 0.4, fontFace: BODY, fontSize: 13, align: "center", margin: 0, isTextBox: true });
  s.addText("Khata Dost · India Runs on Voice · Scaler × Wispr Flow", { x: 0.5, y: 4.7, w: 9, h: 0.3, fontFace: BODY, fontSize: 10, color: K.muted, align: "center", margin: 0, isTextBox: true });
}

pres.writeFile({ fileName: OUT }).then(() => console.log("wrote " + OUT));
