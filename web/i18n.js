// Interface language for Khata Dost: Hindi (default), English or Kannada. The conversation itself still answers in
// whatever language the owner speaks; this only changes the screen text and the default reply language.
(function () {
  const S = {
    hi: {
      title: "खाता दोस्त", sub: "Khata Dost", totalDue: "कुल बाकी", greeting: "नमस्ते! बोलिए, किस ग्राहक का हिसाब लिखना है?",
      tagSpeak: "01 / बोलिए · Speak", yes: "✓ हाँ, लिखो", no: "✗ नहीं", stamp: "लिख दिया ✓", mic: "बोलिए", micAria: "बोलने के लिए दबाएँ",
      handsfree: "हाथ खाली नहीं? \"हाँ\" अपने-आप सुनूँगा", typePh: "या लिखें: Ramesh ko 250 udhaar", send: "भेजें", tryLabel: "बोलकर देखिए:",
      receiptTag: "ग्राहक की रसीद · Customer receipt", play: "▶ सुनें", waSend: "WhatsApp पर भेजें", waNoNum: "WhatsApp पर भेजें (नंबर नहीं है)",
      receiptNote: "ग्राहक को उसकी भाषा में रसीद, ताकि बाद में झगड़ा न हो।",
      tagDue: "02 / आज की याद · Due today", tagCust: "03 / खाता · Customers", close: "बंद करें", phone: "फ़ोन", lang: "भाषा",
      consent: "ग्राहक ने WhatsApp याद दिलाने के लिए \"हाँ\" कहा", save: "सेव करें", tagTrust: "04 / भरोसा · Why you can trust it",
      trust1: "बिना आपके \"हाँ\" के कुछ भी सेव नहीं होता।", trust2: "बोली गई रकम डेटाबेस से आती है, AI से नहीं।",
      trust3: "AI key हो तो नियम + AI दोनों रकम मिलाते हैं; अलग हों तो पूछता है।", trust4: "याद सिर्फ़ उन्हें, जिन्होंने हाँ कहा; सुबह 8 से शाम 7 बजे तक।",
      reset: "डेमो फिर से शुरू करें (reset demo data)",
      chips: ["रमेश को ढाई सौ का उधार, आटा 5 किलो, सोमवार तक", "Sunita ne 400 jama kiya", "किस किस का पैसा बाकी है?",
              "Mohan ko 2 packet chicks, 40 rupaye udhaar", "पिछली entry हटाओ", "aaj kisko yaad dilana hai", "इस महीने कितना जमा हुआ?"],
      noMic: "माइक नहीं मिला। नीचे लिखकर भेजें।", heardNothingAuto: "कुछ नहीं सुना। ✓ / ✗ दबाएँ या फिर से बोलें।",
      noSR: "इस ब्राउज़र में आवाज़ पहचान नहीं है। नीचे लिखकर भेजें।", heardNothing: "कुछ नहीं सुना। फिर से बोलें।", srError: "आवाज़ पहचान: ",
      sayYes: "\"हाँ\" बोलिए…", listening: "सुन रहा हूँ…", sayYesNo: "हाँ / नहीं बोलिए", speakNow: "बोलिए, रुकते ही भेज दूँगा",
      thinking: "समझ रहा हूँ…", checkedBoth: "AI + नियम दोनों ने जाँचा", checkedRules: "नियमों से समझा (AI key नहीं)",
      youSaid: "आपने कहा", udhaar: "उधार", jama: "जमा", due: "तारीख़", newCustomer: "🆕 नया ग्राहक", fixed: "🔁 सुधारा",
      windowOpen: "भेजने का समय: अभी ठीक है", windowClosed: "भेजने का समय: सुबह 8 – शाम 7", clear: "✓ साफ़",
      noneDue: "आज किसी की तारीख़ नहीं है।", voice: "▶ आवाज़", waShort: "WhatsApp भेजें", noPhone: "फ़ोन नंबर नहीं",
      noConsent: "ग्राहक की हाँ नहीं", sendHours: "सुबह 8 – शाम 7 भेजें", voiceNote: "⬇ वॉइस नोट", owes: "बाकी", advance: "आगाऊ",
      offline: "सर्वर से कनेक्शन नहीं हुआ। इंटरनेट देखें या पेज फिर से खोलें।", settled: "हिसाब साफ़ ✓", saidYesAt: "हाँ कहा", heardAs: "सुना था", resetFailed: "Reset नहीं हुआ",
      modeSpeechOn: "आवाज़: Sarvam (हिन्दी, ಕನ್ನಡ, मराठी, Hinglish…)", modeSpeechOff: "ब्राउज़र की आवाज़ पहचान",
      modeAiOn: "समझ: AI ({p}) + नियम", modeAiOff: "सिर्फ़ नियम (Hindi/Hinglish/Kannada/Marathi/English)", keyNotSet: "key not set",
      howTitle: "कैसे समझा · How it decided", howHeard: "सुना", howRules: "नियमों ने पढ़ा", howAi: "AI ने पढ़ा", howResult: "नतीजा",
      howAgree: "✅ दोनों एक मत, आपके \"हाँ\" का इंतज़ार", howDiffer: "⚠️ अलग राय ({f}), इसलिए आपसे पूछा", howAiOff: "AI बंद (key नहीं), सिर्फ़ नियम",
      qrTitle: "ग्राहक का अपना हिसाब", qrHint: "काउंटर पर ये QR दिखाएँ। ग्राहक स्कैन करके अपना बाकी और हर एंट्री देख सकता है।", qrOpen: "पेज खोलें ↗",
      warnDuplicate: "⚠️ अभी-अभी लिखी एंट्री जैसी", warnUnusual: "⚠️ आम से बहुत बड़ी रकम", howChecks: "जाँच",
      howChecksOk: "✅ दोहराई नहीं · रकम आम सीमा में",
      quickLabel: "⚡ एक बार में सेव (ग़लत हो तो \"ग़लत\" बोलें)", howQuick: "⚡ एक बार में सेव: दोनों एक मत, जाना-पहचाना ग्राहक, आम रकम",
      howRulesOnly: "सिर्फ़ नियमों से", howNothing: "कुछ समझ नहीं आया", howTime: "समय", fAmount: "रकम", fType: "उधार/जमा", fName: "नाम",
      nudges: ["हैलो? आप हैं? {what} लिख दूँ, या छोड़ दूँ?", "चाय पीने गए क्या? {what} आपका इंतज़ार कर रहा है।",
               "मैं यहीं हूँ, खाता खुला है। \"हाँ\" बोलें तो लिख दूँ, \"नहीं\" बोलें तो भूल जाऊँ।", "ग्राहक तो चला गया होगा… {what} लिख दूँ?"],
      nudgeWhat: "{name} का {amount}", nudgeGeneric: "हैलो? मैं अभी भी आपके जवाब का इंतज़ार कर रहा हूँ।",
      nudgeLast: "ठीक है, ये एंट्री अभी बिना लिखे रखी है। फ़ुर्सत हो तो \"हाँ\" बोल दीजिए।",
      locale: "hi-IN", speechLang: "hi-IN",
    },
    en: {
      title: "Khata Dost", sub: "खाता दोस्त", totalDue: "Total due", greeting: "Namaste! Whose account shall I write?",
      tagSpeak: "01 / Speak", yes: "✓ Yes, save", no: "✗ No", stamp: "Saved ✓", mic: "Speak", micAria: "Tap to speak",
      handsfree: "Hands busy? I'll listen for \"yes\" on my own", typePh: "Or type: Ramesh, 250 rupees credit", send: "Send", tryLabel: "Try saying:",
      receiptTag: "Customer receipt", play: "▶ Play", waSend: "Send on WhatsApp", waNoNum: "Send on WhatsApp (no number)",
      receiptNote: "A receipt in the customer's own language, so there is no argument later.",
      tagDue: "02 / Due today", tagCust: "03 / Customers", close: "Close", phone: "Phone", lang: "Language",
      consent: "Customer said yes to WhatsApp reminders", save: "Save", tagTrust: "04 / Why you can trust it",
      trust1: "Nothing is saved without your \"yes\".", trust2: "Amounts you hear come from the ledger, never from the AI.",
      trust3: "With an AI key, rules and AI both check the amount; if they disagree, it asks.", trust4: "Reminders only to customers who agreed, 8 am to 7 pm.",
      reset: "Reset demo data",
      chips: ["Ramesh, 250 rupees credit, atta 5 kilo, pay by Monday", "Sunita paid 400", "Who owes me money?",
              "Mohan, 2 packet chicks, 40 rupees credit", "Delete the last entry", "Who should I remind today?", "How much did I receive this month?"],
      noMic: "No microphone found. Type below instead.", heardNothingAuto: "Didn't hear anything. Tap ✓ / ✗ or speak again.",
      noSR: "This browser has no speech recognition. Type below instead.", heardNothing: "Didn't hear anything. Please speak again.", srError: "Speech recognition: ",
      sayYes: "Say \"yes\"…", listening: "Listening…", sayYesNo: "Say yes / no", speakNow: "Speak; I'll send when you stop",
      thinking: "Thinking…", checkedBoth: "Checked by AI + rules", checkedRules: "Understood by rules (no AI key)",
      youSaid: "You said", udhaar: "Credit", jama: "Paid", due: "Due", newCustomer: "🆕 New customer", fixed: "🔁 Corrected",
      windowOpen: "Sending hours: open now", windowClosed: "Sending hours: 8 am – 7 pm", clear: "✓ Clear",
      noneDue: "Nobody is due today.", voice: "▶ Voice", waShort: "Send WhatsApp", noPhone: "No phone number",
      noConsent: "No customer consent", sendHours: "Send 8 am – 7 pm", voiceNote: "⬇ Voice note", owes: "Owes", advance: "Advance",
      offline: "Can't reach the server. Check the connection or reopen the page.", settled: "All settled ✓", saidYesAt: "Said yes", heardAs: "Heard", resetFailed: "Reset failed",
      modeSpeechOn: "Voice: Sarvam (Hindi, ಕನ್ನಡ, Marathi, English…)", modeSpeechOff: "browser speech recognition",
      modeAiOn: "Understanding: AI ({p}) + rules", modeAiOff: "rules only (Hindi/Hinglish/Kannada/Marathi/English)", keyNotSet: "key not set",
      howTitle: "How it decided", howHeard: "Heard", howRules: "Rules read", howAi: "AI read", howResult: "Result",
      howAgree: "✅ Both agree; waiting for your \"yes\"", howDiffer: "⚠️ They differ on {f}, so it asked you", howAiOff: "AI off (no key), rules only",
      qrTitle: "Customer's own page", qrHint: "Show this QR at the counter. The customer scans it to see their balance and every entry.", qrOpen: "Open page ↗",
      warnDuplicate: "⚠️ Same as an entry just saved", warnUnusual: "⚠️ Much bigger than usual", howChecks: "Checks",
      howChecksOk: "✅ Not a repeat · amount in the usual range",
      quickLabel: "⚡ Quick save (say \"wrong\" to undo)", howQuick: "⚡ Saved in one go: both agree, known customer, usual amount",
      howRulesOnly: "Rules only", howNothing: "Nothing understood", howTime: "Time", fAmount: "amount", fType: "credit/paid", fName: "name",
      nudges: ["Hello? Still there? Shall I save {what}, or forget it?", "Gone for a chai break? {what} is waiting for you.",
               "I'm still here with the khata open. Say \"yes\" to save it, \"no\" to drop it.", "The customer has probably left… shall I save {what}?"],
      nudgeWhat: "{name}'s {amount}", nudgeGeneric: "Hello? I'm still waiting for your answer.",
      nudgeLast: "Okay, I've kept this entry unsaved. Say \"yes\" whenever you're free.",
      locale: "en-IN", speechLang: "en-IN",
    },
    kn: {
      title: "ಖಾತಾ ದೋಸ್ತ್", sub: "Khata Dost", totalDue: "ಒಟ್ಟು ಬಾಕಿ", greeting: "ನಮಸ್ಕಾರ! ಯಾವ ಗ್ರಾಹಕರ ಲೆಕ್ಕ ಬರೆಯಲಿ?",
      tagSpeak: "01 / ಮಾತಾಡಿ · Speak", yes: "✓ ಹೌದು, ಬರೆ", no: "✗ ಇಲ್ಲ", stamp: "ಬರೆದೆ ✓", mic: "ಮಾತಾಡಿ", micAria: "ಮಾತಾಡಲು ಒತ್ತಿ",
      handsfree: "ಕೈ ಖಾಲಿ ಇಲ್ಲವೇ? \"ಹೌದು\" ತಾನಾಗಿ ಕೇಳುತ್ತೇನೆ", typePh: "ಅಥವಾ ಬರೆಯಿರಿ: Rameshge 250 saala", send: "ಕಳಿಸಿ", tryLabel: "ಹೀಗೆ ಹೇಳಿ ನೋಡಿ:",
      receiptTag: "ಗ್ರಾಹಕರ ರಸೀದಿ · Customer receipt", play: "▶ ಕೇಳಿ", waSend: "WhatsApp ನಲ್ಲಿ ಕಳಿಸಿ", waNoNum: "WhatsApp ನಲ್ಲಿ ಕಳಿಸಿ (ನಂಬರ್ ಇಲ್ಲ)",
      receiptNote: "ಗ್ರಾಹಕರ ಭಾಷೆಯಲ್ಲೇ ರಸೀದಿ, ಆಮೇಲೆ ಜಗಳ ಆಗಬಾರದು ಅಂತ.",
      tagDue: "02 / ಇವತ್ತಿನ ನೆನಪು · Due today", tagCust: "03 / ಖಾತೆ · Customers", close: "ಮುಚ್ಚಿ", phone: "ಫೋನ್", lang: "ಭಾಷೆ",
      consent: "WhatsApp ನೆನಪಿಗೆ ಗ್ರಾಹಕರು \"ಹೌದು\" ಅಂದಿದ್ದಾರೆ", save: "ಸೇವ್ ಮಾಡಿ", tagTrust: "04 / ನಂಬಿಕೆ · Why you can trust it",
      trust1: "ನಿಮ್ಮ \"ಹೌದು\" ಇಲ್ಲದೆ ಏನೂ ಸೇವ್ ಆಗುವುದಿಲ್ಲ.", trust2: "ಹೇಳುವ ಮೊತ್ತ ಲೆಡ್ಜರ್‌ನಿಂದ ಬರುತ್ತದೆ, AI ಯಿಂದ ಅಲ್ಲ.",
      trust3: "AI key ಇದ್ದರೆ ನಿಯಮ + AI ಎರಡೂ ಮೊತ್ತ ಹೋಲಿಸುತ್ತವೆ; ಬೇರೆ ಆದರೆ ಕೇಳುತ್ತದೆ.", trust4: "ಒಪ್ಪಿದವರಿಗೆ ಮಾತ್ರ ನೆನಪು; ಬೆಳಿಗ್ಗೆ 8 ರಿಂದ ಸಂಜೆ 7.",
      reset: "ಡೆಮೋ ಮತ್ತೆ ಶುರು ಮಾಡಿ (reset demo data)",
      chips: ["ರಮೇಶ್‌ಗೆ ಇನ್ನೂರ ಐವತ್ತು ರೂಪಾಯಿ ಸಾಲ", "ಸುನೀತಾ ಮುನ್ನೂರು ಕಟ್ಟಿದರು", "ಯಾರ್ಯಾರು ಬಾಕಿ ಇದ್ದಾರೆ?",
              "ಮೋಹನ್‌ಗೆ ನೂರು ರೂಪಾಯಿ ಉದ್ರಿ", "ಹಿಂದಿನ ಎಂಟ್ರಿ ತೆಗೆ", "ಇವತ್ತು ಯಾರಿಗೆ ನೆನಪಿಸಬೇಕು?", "ಈ ತಿಂಗಳು ಎಷ್ಟು ಜಮಾ ಆಯಿತು?"],
      noMic: "ಮೈಕ್ ಸಿಗಲಿಲ್ಲ. ಕೆಳಗೆ ಬರೆದು ಕಳಿಸಿ.", heardNothingAuto: "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ✓ / ✗ ಒತ್ತಿ ಅಥವಾ ಮತ್ತೆ ಹೇಳಿ.",
      noSR: "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ ಇಲ್ಲ. ಕೆಳಗೆ ಬರೆದು ಕಳಿಸಿ.", heardNothing: "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.", srError: "ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ: ",
      sayYes: "\"ಹೌದು\" ಹೇಳಿ…", listening: "ಕೇಳುತ್ತಿದ್ದೇನೆ…", sayYesNo: "ಹೌದು / ಇಲ್ಲ ಹೇಳಿ", speakNow: "ಮಾತಾಡಿ, ನಿಲ್ಲಿಸಿದ ತಕ್ಷಣ ಕಳಿಸುತ್ತೇನೆ",
      thinking: "ಅರ್ಥ ಮಾಡಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ…", checkedBoth: "AI + ನಿಯಮ ಎರಡೂ ಪರಿಶೀಲಿಸಿವೆ", checkedRules: "ನಿಯಮಗಳಿಂದ ಅರ್ಥವಾಯಿತು (AI key ಇಲ್ಲ)",
      youSaid: "ನೀವು ಹೇಳಿದ್ದು", udhaar: "ಸಾಲ", jama: "ಜಮಾ", due: "ತಾರೀಖು", newCustomer: "🆕 ಹೊಸ ಗ್ರಾಹಕರು", fixed: "🔁 ಸರಿಪಡಿಸಿದೆ",
      windowOpen: "ಕಳಿಸುವ ಸಮಯ: ಈಗ ಸರಿ", windowClosed: "ಕಳಿಸುವ ಸಮಯ: ಬೆಳಿಗ್ಗೆ 8 – ಸಂಜೆ 7", clear: "✓ ಚುಕ್ತಾ",
      noneDue: "ಇವತ್ತು ಯಾರದ್ದೂ ತಾರೀಖು ಇಲ್ಲ.", voice: "▶ ಧ್ವನಿ", waShort: "WhatsApp ಕಳಿಸಿ", noPhone: "ಫೋನ್ ನಂಬರ್ ಇಲ್ಲ",
      noConsent: "ಗ್ರಾಹಕರ ಒಪ್ಪಿಗೆ ಇಲ್ಲ", sendHours: "ಬೆಳಿಗ್ಗೆ 8 – ಸಂಜೆ 7 ಕಳಿಸಿ", voiceNote: "⬇ ವಾಯ್ಸ್ ನೋಟ್", owes: "ಬಾಕಿ", advance: "ಮುಂಗಡ",
      offline: "ಸರ್ವರ್ ಸಿಗಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ನೋಡಿ ಅಥವಾ ಪೇಜ್ ಮತ್ತೆ ತೆರೆಯಿರಿ.", settled: "ಲೆಕ್ಕ ಚುಕ್ತಾ ✓", saidYesAt: "ಹೌದು ಅಂದದ್ದು", heardAs: "ಕೇಳಿದ್ದು", resetFailed: "Reset ಆಗಲಿಲ್ಲ",
      modeSpeechOn: "ಧ್ವನಿ: Sarvam (ಕನ್ನಡ, हिन्दी, English…)", modeSpeechOff: "ಬ್ರೌಸರ್ ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ",
      modeAiOn: "ಅರ್ಥ: AI ({p}) + ನಿಯಮ", modeAiOff: "ನಿಯಮ ಮಾತ್ರ (Kannada/Hindi/Hinglish/Marathi/English)", keyNotSet: "key not set",
      howTitle: "ಹೇಗೆ ಅರ್ಥ ಮಾಡಿಕೊಂಡಿತು · How it decided", howHeard: "ಕೇಳಿದ್ದು", howRules: "ನಿಯಮಗಳು ಓದಿದ್ದು", howAi: "AI ಓದಿದ್ದು", howResult: "ಫಲಿತಾಂಶ",
      howAgree: "✅ ಎರಡೂ ಒಪ್ಪಿವೆ; ನಿಮ್ಮ \"ಹೌದು\" ಗೆ ಕಾಯುತ್ತಿದೆ", howDiffer: "⚠️ {f} ಬೇರೆ ಬೇರೆ, ಹಾಗಾಗಿ ನಿಮ್ಮನ್ನು ಕೇಳಿತು", howAiOff: "AI ಆಫ್ (key ಇಲ್ಲ), ನಿಯಮ ಮಾತ್ರ",
      qrTitle: "ಗ್ರಾಹಕರ ಸ್ವಂತ ಪುಟ", qrHint: "ಕೌಂಟರ್‌ನಲ್ಲಿ ಈ QR ತೋರಿಸಿ. ಗ್ರಾಹಕರು ಸ್ಕ್ಯಾನ್ ಮಾಡಿ ತಮ್ಮ ಬಾಕಿ ಮತ್ತು ಎಲ್ಲಾ ಎಂಟ್ರಿ ನೋಡಬಹುದು.", qrOpen: "ಪುಟ ತೆರೆಯಿರಿ ↗",
      warnDuplicate: "⚠️ ಈಗಷ್ಟೇ ಬರೆದ ಎಂಟ್ರಿಯಂತೆಯೇ", warnUnusual: "⚠️ ಸಾಮಾನ್ಯಕ್ಕಿಂತ ತುಂಬಾ ದೊಡ್ಡ ಮೊತ್ತ", howChecks: "ಪರಿಶೀಲನೆ",
      howChecksOk: "✅ ಪುನರಾವರ್ತನೆ ಅಲ್ಲ · ಮೊತ್ತ ಸಾಮಾನ್ಯ ಮಿತಿಯಲ್ಲಿ",
      quickLabel: "⚡ ಒಂದೇ ಸಲ ಸೇವ್ (ತಪ್ಪಾದರೆ \"ತಪ್ಪು\" ಅನ್ನಿ)", howQuick: "⚡ ಒಂದೇ ಸಲ ಸೇವ್: ಎರಡೂ ಒಪ್ಪಿವೆ, ಗೊತ್ತಿರುವ ಗ್ರಾಹಕರು, ಸಾಮಾನ್ಯ ಮೊತ್ತ",
      howRulesOnly: "ನಿಯಮ ಮಾತ್ರ", howNothing: "ಏನೂ ಅರ್ಥವಾಗಲಿಲ್ಲ", howTime: "ಸಮಯ", fAmount: "ಮೊತ್ತ", fType: "ಸಾಲ/ಜಮಾ", fName: "ಹೆಸರು",
      nudges: ["ಹಲೋ, ಇದ್ದೀರಾ? {what} ಬರೆಯಲಾ, ಬಿಡಲಾ?", "ಟೀ ಕುಡಿಯಲು ಹೋದ್ರಾ? {what} ನಿಮಗಾಗಿ ಕಾಯ್ತಾ ಇದೆ.",
               "ನಾನು ಇಲ್ಲೇ ಇದ್ದೀನಿ, ಖಾತೆ ತೆರೆದಿದೆ. \"ಹೌದು\" ಅಂದ್ರೆ ಬರೆಯುತ್ತೇನೆ, \"ಇಲ್ಲ\" ಅಂದ್ರೆ ಬಿಡ್ತೀನಿ.", "ಗ್ರಾಹಕರು ಹೋಗಿರಬಹುದು… {what} ಬರೆಯಲಾ?"],
      nudgeWhat: "{name} ಅವರ {amount}", nudgeGeneric: "ಹಲೋ? ನಾನು ಇನ್ನೂ ನಿಮ್ಮ ಉತ್ತರಕ್ಕೆ ಕಾಯ್ತಿದ್ದೀನಿ.",
      nudgeLast: "ಸರಿ, ಈ ಎಂಟ್ರಿಯನ್ನು ಬರೆಯದೆ ಇಟ್ಟಿದ್ದೇನೆ. ಬಿಡುವಾದಾಗ \"ಹೌದು\" ಅನ್ನಿ.",
      locale: "kn-IN", speechLang: "kn-IN",
    },
  };

  let lang = "hi";
  const LANGS = ["hi", "en", "kn"];
  try { const saved = localStorage.getItem("khata-ui"); lang = LANGS.includes(saved) ? saved : "hi"; } catch (e) { /* private mode: default Hindi */ }

  const I18N = {
    get lang() { return lang; },
    t(key, vars) {
      let s = (S[lang] && S[lang][key]) ?? S.hi[key] ?? key;
      if (vars && typeof s === "string") for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
      return s;
    },
    set(next) {
      lang = LANGS.includes(next) ? next : "hi";
      try { localStorage.setItem("khata-ui", lang); } catch (e) { /* ignore */ }
      I18N.apply();
    },
    // Fill every element marked data-i18n / data-i18n-ph / data-i18n-aria.
    apply() {
      document.documentElement.lang = lang;
      for (const e of document.querySelectorAll("[data-i18n]")) e.textContent = I18N.t(e.dataset.i18n);
      for (const e of document.querySelectorAll("[data-i18n-ph]")) e.placeholder = I18N.t(e.dataset.i18nPh);
      for (const e of document.querySelectorAll("[data-i18n-aria]")) e.setAttribute("aria-label", I18N.t(e.dataset.i18nAria));
      const chips = I18N.t("chips");
      document.querySelectorAll(".chip").forEach((c, i) => { if (chips[i]) c.textContent = chips[i]; });
      for (const b of document.querySelectorAll(".lang-switch button")) b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
    },
  };
  window.I18N = I18N;
})();
