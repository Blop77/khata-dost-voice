# Emergent: restyle "Bolo Khata 1" into the Bahi look

Paste everything below the line into the existing **Bolo-Khata-1** project chat in Emergent.
It changes only the look. Every feature, the API calls and the 5 fixes already made stay as they are.
A working reference of this exact look is `web/bahi.html` + `web/bahi.css` in this repo.

---

Restyle this app completely. Change ONLY the visual design and layout. Do not change any behaviour, any API call,
the voice loop, the nudges, quick save, the "galat" undo, the language switch, the customer sheet, the QR, or the 5 fixes
you already made (panel wording after galat/nahi, no saved stamp on undo, stamp not overlapping the header,
no Hindi on the EN screen, solid customer sheet, mic hint shown once). Keep calling only https://khata-dost.onrender.com.
Do not add a backend, database or AI of your own. Do not reset or change the demo data.

The current dark glassy theme looks like every other AI app. Replace it with a warm, light, hand-made look called **"Bahi"**,
after the red cloth ledger (bahi-khata) used in Indian shops. Think modern bento web app crossed with a shop's paper ledger:
cream paper, thick ink-black outlines with a hard offset shadow, one marigold accent, big bold type. No dark mode, no glassmorphism,
no purple or cyan gradients, no glow.

## Colours (use exactly these)
- Page background "paper": #F6ECD9. Card background: #FFFAF0. Muted panel: #EFE2C8.
- Ink (text, all borders, shadows): #17130E. Secondary text: #6D6252.
- Marigold accent (mic button, total-due ticket, active toggles): #FFB627, light marigold #FFD27A.
- Kumkum red for udhaar (owed) amounts and the logo: #C81E1E on #FFE3DF. Leaf green for jama (paid) and the Yes button: #0F7A55 on #D9F2E6.
- Warnings (duplicate / unusual amount): #9A5B00 on #FFF1CC.
- Red and green are ONLY for money. Never use them as decoration.

## Shape and depth
- Every card, button, input and chip has a 2px solid #17130E border.
- Depth comes only from a hard offset shadow: `4px 4px 0 #17130E` on cards, `2px 2px 0 #17130E` on buttons. No blur shadows anywhere.
- Pressing a button moves it 2px right and down and removes its shadow (a physical "press").
- Corner radius: cards 22px, buttons and inputs 14px, chips and pills fully round.

## Type
- Display (headings, amounts, the bot's sentence, button labels): "Baloo 2" weights 700–800. For the Kannada screen use "Baloo Tamma 2".
- Body: "Mukta" 400–600.
- Small labels, section tags and the status ticker: "JetBrains Mono" 11–12px, uppercase for Latin text only (Devanagari stays normal case, no letter-spacing).
- The bot's sentence is large: 27px desktop, 23px phone. Amounts on the entry slip are 54px desktop, 46px phone.

## Layout
Phone first (390px wide), then desktop (1180px max width, centred).

1. **Top bar** (sticky, paper background, 2px ink bottom border): a square red logo tile tilted −6° with a marigold "₹", the app name
   and shop name ("Sharma Store"), and on the right a pill-shaped language switch (हिन्दी / ಕನ್ನಡ / EN) where the active option is an ink-filled pill.
2. **Ticker strip** under it: a thin black bar with marigold monospace text showing the voice/AI mode line. Scrolls sideways if long.
3. **Hero row**: a huge headline in the screen language with a marigold pill containing a mic icon in the middle of the sentence
   (Hindi "बोलो, [mic pill] खाता लिखो.", English "Speak. [mic pill] It's written.", Kannada "ಹೇಳಿ, [mic pill] ಲೆಕ್ಕ ಬರೆಯಿರಿ.").
   Next to it, the **Total due** shown as a marigold ticket stub with half-circle notches cut into both sides and a very large ₹ figure.
4. **Talk card** styled as a ledger page: faint blue ruled lines every 32px and a red double margin line down the left edge.
   Inside: a small outlined tag "01 / बोलिए · Speak", the bot's sentence, a "you said" line on a muted pill, and the
   "How it decided" panel as a dashed-outline audit table (label column in mono caps, values in body font, green for OK, amber for warnings).
5. **Entry slip** (the draft): a white receipt card with a row of punched holes along its top edge, customer name + an outlined
   badge (udhaar red / jama green), the big amount, itemised lines in monospace with dotted separators, and two big buttons:
   "✓ हाँ, लिखो" filled leaf green, "✗ नहीं" cream. The saved stamp is a green double-bordered rubber stamp, rotated −12°,
   sitting top-right of the slip below the badge (never over the header), and only on a real save, never on undo.
6. **Mic**: a big round marigold button with a 3px ink border and hard shadow, mic icon and label inside. While recording it turns
   kumkum red and two ink rings swell with the voice level. While thinking, its shadow swings left-right.
   On phones the mic lives in a **fixed bottom dock** (paper background, ink top border) with the status text in a pill to its left,
   so it is always under the thumb. Add bottom padding to the page so nothing hides behind the dock.
7. **Toggles** (hands-free, quick save) as chunky pill switches: ink outline, ink knob, marigold when on.
8. **Typed input** with an ink "भेजें" button, then the example chips as pastel stickers (cream-yellow, mint, sky, pink, lilac),
   each slightly tilted ±1.5°, straightening on hover.
9. **Right column on desktop / below on phone**, as bento cards:
   - "Due today" card on a light marigold tint (#FFF4DC), each reminder with outlined pill buttons; WhatsApp buttons mint with green text.
   - "Customers" card: initials in small rounded squares tilted ±4°, filled with flat pastel colours and ink text, name in Baloo,
     balance in red (owes) or green (clear).
   - "Why you can trust it" card inverted: ink background, cream text, marigold tick squares.
10. **Customer sheet**: a solid cream bottom sheet on phones (rounded top, grip bar, max 86% height, scrolls inside, dims the page behind it),
    a centred modal on desktop. Order: name, big balance, the QR on a marigold panel, then phone / language / consent form, then entries.
    Hide the mic dock while the sheet is open. Close on "बंद करें" or Escape.

Desktop grid: hero row full width; below it two columns, the talk card (about 57%, sticky) and the bento stack (about 43%).

## Motion (subtle, purposeful)
- Page load: header, hero, talk card and side cards rise in with a short stagger.
- The bot's sentence appears word by word. Amounts count up. The total ticks to its new value with a small scale bump.
- Saved: the rubber stamp slams in (scale 2.2 → 1), the slip shakes slightly, then folds away.
- Honour prefers-reduced-motion.

## Optional 3D touch
If you keep Three.js, do NOT use the glowing particle orb. Instead, in the hero area only, float 3–5 small ₹ coins rendered with
toon (cel) shading in marigold with thick black outlines, so they match the flat ink style. They should drift gently and must not
cover any text or button. If it hurts phone performance, drop it.

## Check before you finish
- At 390px wide: nothing overflows sideways, the dock never covers the Yes/No buttons, the sheet is fully opaque.
- On the EN screen there is no Hindi in any label, badge or the hero line (customer reminder messages stay in the customer's language).
- Type "Ramesh ko 250 udhaar" with quick save off: the slip shows ₹250 udhaar and the read-back ends "लिख दूँ?". Press ✗ नहीं.
  Nothing is saved and the total stays the same.
