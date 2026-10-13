# Where the best system misses

Test questions whose gold page is not in the top 5 for the system used in the app (hybrid for English, NLLB hybrid for Hindi and Telugu).

## en: 4 of 50

- `a14` Which type of brake fluid does the car use? — gold p[31], got p[352, 353, 344], gold rank 7
- `a16` Which gear oil is used in the manual transmission? — gold p[31], got p[259, 338, 256], gold rank >10
- `a43` How often should the brake fluid be replaced? — gold p[334], got p[352, 353, 344], gold rank 6
- `a58` In which gear position can I start an AMT car? — gold p[112, 252], got p[259, 260, 261], gold rank 10

## hi: 8 of 50

- `a02` पंप का नोज़ल अपने आप बंद होने के बाद क्या मुझे और पेट्रोल भरते रहना चाहिए? (NLLB: "After the nozzle of the pump is automatically closed, should I continue to fill up?") — gold p[5], got p[163, 31, 164], gold rank 9
- `a14` इस कार में कौन सा ब्रेक फ्लूइड इस्तेमाल होता है? (NLLB: "What brake fluid is used in this car?") — gold p[31], got p[352, 344, 353], gold rank 7
- `a16` मैनुअल ट्रांसमिशन में कौन सा गियर ऑयल डाला जाता है? (NLLB: "What gear oil is added to the manual transmission?") — gold p[31], got p[259, 260, 267], gold rank 10
- `a43` ब्रेक फ्लूइड कितने समय बाद बदलना चाहिए? (NLLB: "After how long should the break fluid be changed?") — gold p[334], got p[9, 352, 353], gold rank 10
- `a50` टायर की ग्रिप (ट्रेड) कितनी गहराई रह जाने पर टायर बदल देना चाहिए? (NLLB: "How deep should the tire grip be changed?") — gold p[371], got p[316, 284, 368], gold rank >10
- `a52` पानी भरी सड़क पर कितने गहरे पानी में गाड़ी चला सकते हैं? (NLLB: "How deep can you drive on a waterlogged road?") — gold p[283], got p[282, 36, 377], gold rank >10
- `a58` AMT कार को किस गियर पोज़िशन में स्टार्ट कर सकते हैं? (NLLB: "In which gear position can the AMT start the car?") — gold p[112, 252], got p[259, 260, 261], gold rank 9
- `a61` क्या एक्सीडेंट के बाद सीट बेल्ट प्रीटेंशनर बदलने पड़ते हैं? (NLLB: "Do seat belts have to be changed after an accident?") — gold p[56], got p[59, 46, 40], gold rank >10

## te: 10 of 50

- `a02` పంప్ నాజిల్ ఆటోమేటిక్‌గా ఆగిపోయిన తర్వాత కూడా పెట్రోల్ నింపుతూ ఉండాలా? (NLLB: "Should petrol continue to fill even after the pump nozzle is turned off automatically?") — gold p[5], got p[218, 169, 164], gold rank 6
- `a11` ఎత్తైన ప్రాంతాలకు వెళ్ళేటప్పుడు టైర్ ప్రెషర్ ఎంత పెంచాలి? (NLLB: "How much should tire pressure be increased when moving to higher altitudes?") — gold p[30], got p[367, 309, 311], gold rank 7
- `a14` ఈ కారులో ఏ రకమైన బ్రేక్ ఫ్లూయిడ్ వాడతారు? (NLLB: "What type of brake fluid is used in this car?") — gold p[31], got p[352, 344, 353], gold rank 7
- `a16` మాన్యువల్ ట్రాన్స్‌మిషన్‌లో ఏ గేర్ ఆయిల్ వాడతారు? (NLLB: "Which gear oil is used in the Manual Transmission Mission?") — gold p[31], got p[259, 338, 260], gold rank >10
- `a28` జంప్ స్టార్ట్ చేసేటప్పుడు సహాయం చేసే కారు ఇంజిన్‌ను ఎంత RPMలో నడపాలి? (NLLB: "How many RPMs should the car engine be running to help in jumping start?") — gold p[304], got p[253, 251, 255], gold rank >10
- `a29` డ్రైవ్ చేస్తుండగా ఇంజిన్ ఓవర్‌హీట్ అయితే ఏం చేయాలి? (NLLB: "What to do if the engine is overheated while driving?") — gold p[305], got p[106, 114, 264], gold rank >10
- `a43` బ్రేక్ ఫ్లూయిడ్‌ను ఎంత కాలానికి ఒకసారి మార్చాలి? (NLLB: "How long does it take to change the brake fluid once?") — gold p[334], got p[332, 353, 352], gold rank 8
- `a50` టైర్ ట్రెడ్ ఎంత లోతు మిగిలినప్పుడు టైర్ మార్చాలి? (NLLB: "How deep should the tire trade be when the tire remains?") — gold p[371], got p[284, 372, 375], gold rank 9
- `a58` AMT కారును ఏ గేర్ పొజిషన్‌లో స్టార్ట్ చేయవచ్చు? (NLLB: "In which gear position can an AMT car be started?") — gold p[112, 252], got p[259, 260, 263], gold rank >10
- `a70` పార్కింగ్ సెన్సర్ హెచ్చరిక శబ్దం వాల్యూమ్ ఎలా మార్చాలి? (NLLB: "How to change the volume of parking sensor alarm noise?") — gold p[296], got p[271, 118, 221], gold rank 6
