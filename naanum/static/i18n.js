// Every text on the pages, written in three languages. The Tamil and Hindi still need a native speaker's check.
// screens/ holds automatic translations of the listener's and live pages into eight more. Anything missing there,
// such as everything about safety, consent and legal help, stays in English rather than risk a wrong translation.

import { hasVoice, nameOf } from './languages.js';

export const WRITTEN = ['ta-IN', 'hi-IN', 'en-IN'];
export const AUTOMATIC = ['bn-IN', 'gu-IN', 'kn-IN', 'ml-IN', 'mr-IN', 'od-IN', 'pa-IN', 'te-IN'];

export const STRINGS = {
  help: {
    'ta-IN': 'உதவி',
    'hi-IN': 'मदद',
    'en-IN': 'Get help',
  },
  language_label: {
    'ta-IN': 'மொழி',
    'hi-IN': 'भाषा',
    'en-IN': 'Language',
  },
  screen_automatic: {
    'ta-IN': 'இந்தப் பக்கம் தானா மொழிபெயர்க்கப்பட்டது.',
    'hi-IN': 'इस पेज का अनुवाद अपने आप हुआ है।',
    'en-IN': 'The words on this page were translated automatically.',
  },
  screen_english: {
    'ta-IN': 'நீங்க {language} பேசலாம், படிக்கலாம். இப்போதைக்கு பட்டன்கள் இங்கிலீஷ்ல இருக்கு.',
    'hi-IN': 'आप {language} में बोल और पढ़ सकते हैं। बटन अभी अंग्रेज़ी में हैं।',
    'en-IN': 'You can speak and read {language} here. The buttons are in English for now.',
  },
  to_start: {
    'ta-IN': 'நானும், முதல் பக்கம்',
    'hi-IN': 'நானும், पहला पेज',
    'en-IN': 'நானும், first screen',
  },
  ask: {
    'ta-IN': 'மனசு விட்டு பேசுங்க. இதே வழியில வந்த ஒருத்தர் இருக்காங்க',
    'hi-IN': 'खुलकर बोलिए। इस राह से कोई पहले गुज़रा है',
    'en-IN': 'Say it out loud. Someone has been there too',
  },
  hold_to_speak: {
    'ta-IN': 'அழுத்திப் பிடிச்சு பேசுங்க',
    'hi-IN': 'दबाकर बोलिए',
    'en-IN': 'Hold to speak',
  },
  mic_hint: {
    'ta-IN': 'இல்லன்னா ஒரு தடவை தட்டி தொடங்குங்க, மறுபடி தட்டி நிறுத்துங்க',
    'hi-IN': 'या एक बार छूकर शुरू करें, दोबारा छूकर रोकें',
    'en-IN': 'Or tap once to start and again to stop',
  },
  starting: {
    'ta-IN': 'ஒரு நிமிஷம்',
    'hi-IN': 'रुकिए',
    'en-IN': 'One moment',
  },
  speak_now: {
    'ta-IN': 'பேசுங்க',
    'hi-IN': 'बोलिए',
    'en-IN': 'Speak now',
  },
  seconds_left: {
    'ta-IN': '{count} நொடி இருக்கு',
    'hi-IN': '{count} सेकंड बाकी',
    'en-IN': '{count} seconds left',
  },
  let_go: {
    'ta-IN': 'பேசி முடிச்சதும் விரல எடுங்க',
    'hi-IN': 'बोल लें तो उँगली हटा लें',
    'en-IN': 'Let go when you’re done',
  },
  tap_to_stop: {
    'ta-IN': 'பேசி முடிச்சதும் தட்டுங்க',
    'hi-IN': 'बोल लें तो छू दें',
    'en-IN': 'Tap when you’re done',
  },
  type_instead: {
    'ta-IN': 'டைப் பண்றேன்',
    'hi-IN': 'लिखकर बताएँ',
    'en-IN': 'Type instead',
  },
  speak_instead: {
    'ta-IN': 'பேசுறேன்',
    'hi-IN': 'बोलकर बताएँ',
    'en-IN': 'Speak instead',
  },
  continue: {
    'ta-IN': 'தொடரலாம்',
    'hi-IN': 'आगे बढ़ें',
    'en-IN': 'Continue',
  },
  exam: {
    'ta-IN': 'எக்ஸாம மறுபடி எழுதி ஜெயிக்கணும்',
    'hi-IN': 'परीक्षा में फिर से कोशिश करनी है',
    'en-IN': 'I want to try my exam again',
  },
  job: {
    'ta-IN': 'அடுத்த வேலைய தேடுறேன்',
    'hi-IN': 'अगली नौकरी की तलाश है',
    'en-IN': 'I’m looking for my next job',
  },
  money: {
    'ta-IN': 'மறுபடி பணம் சேர்க்கணும்',
    'hi-IN': 'फिर से बचत शुरू करनी है',
    'en-IN': 'I want to start saving again',
  },
  confidence: {
    'ta-IN': 'எனக்கு தன்னம்பிக்கை வேணும்',
    'hi-IN': 'आत्मविश्वास बढ़ाना है',
    'en-IN': 'I want to feel more confident',
  },
  motivation: {
    'ta-IN': 'எனக்கு கொஞ்சம் ஊக்கம் வேணும்',
    'hi-IN': 'थोड़ी प्रेरणा चाहिए',
    'en-IN': 'I need some motivation',
  },
  legal: {
    'ta-IN': 'ஒரு சட்டக் கேள்வி இருக்கு',
    'hi-IN': 'एक क़ानूनी सवाल है',
    'en-IN': 'I have a legal question',
  },
  abroad: {
    'ta-IN': 'வெளிநாட்டுக்கு புதுசா வந்திருக்கேன்',
    'hi-IN': 'विदेश में नई शुरुआत है',
    'en-IN': 'I’ve just moved abroad',
  },
  voices_title: {
    'ta-IN': 'இன்னிக்கு எத பத்தி பேசலாம்?',
    'hi-IN': 'आज किस बारे में बात करें?',
    'en-IN': 'What would you like to talk about?',
  },
  legal_help: {
    'ta-IN': 'இலவச சட்ட உதவிக்கு 15100',
    'hi-IN': 'मुफ़्त क़ानूनी मदद के लिए 15100',
    'en-IN': 'Call 15100 for free legal aid',
  },
  legal_note: {
    'ta-IN': 'இது சட்ட ஆலோசனை இல்ல. 15100 இந்தியாவோட தேசிய சட்ட சேவைகள் ஆணையத்தோட எண்.',
    'hi-IN': 'यह क़ानूनी सलाह नहीं है। 15100 भारत के राष्ट्रीय विधिक सेवा प्राधिकरण का नंबर है।',
    'en-IN': 'This is not legal advice. 15100 is the number of India’s National Legal Services Authority.',
  },
  abroad_note: {
    'ta-IN': 'அரசு உதவி வேணும்னா, பக்கத்துல இருக்குற இந்திய தூதரகத்த கேளுங்க.',
    'hi-IN': 'सरकारी मदद चाहिए, तो सबसे पास के भारतीय दूतावास से पूछिए।',
    'en-IN': 'For official help, ask the nearest Indian embassy or consulate.',
  },
  bridge_title: {
    'ta-IN': 'ரெண்டு மொழி, ஒரே பேச்சு',
    'hi-IN': 'दो भाषाएँ, एक बातचीत',
    'en-IN': 'Two languages, one conversation',
  },
  bridge_lead: {
    'ta-IN': 'ஒருத்தர் தமிழ்ல சொல்றாங்க. இன்னொருத்தர் ஹிந்தியில பதில் சொல்றாங்க. ரெண்டு பேருக்கும் புரியுது.',
    'hi-IN': 'एक इंसान तमिल में बताता है। दूसरा हिंदी में जवाब देता है। दोनों समझ जाते हैं।',
    'en-IN': 'One person shares in Tamil. Another responds in Hindi. Both understand.',
  },
  bridge_example: {
    'ta-IN': 'உதாரணம்',
    'hi-IN': 'उदाहरण',
    'en-IN': 'An example',
  },
  bridge_from: {
    'ta-IN': 'தமிழ், மதுரைல இருந்து',
    'hi-IN': 'तमिल, मदुरै से',
    'en-IN': 'Tamil, from Madurai',
  },
  bridge_to: {
    'ta-IN': 'ஹிந்தி, ஜெய்ப்பூர்ல இருந்து',
    'hi-IN': 'हिंदी, जयपुर से',
    'en-IN': 'Hindi, from Jaipur',
  },
  bridge_ask: {
    'ta-IN': 'இன்னைக்கு என் முதல் ஓப்பன் மைக். மொத்த கூட்டமும் கூட சேந்து பாடுச்சு!',
    'hi-IN': 'आज मेरा पहला ओपन माइक था। सब लोग मेरे साथ गाने लगे!',
    'en-IN': 'My first open mic was today. The whole crowd sang along!',
  },
  bridge_reply: {
    'ta-IN': 'எனக்கும் போன மாசம் தான்! இப்போ நிறுத்தாதீங்க. அடுத்த பாட்டு எப்போ?',
    'hi-IN': 'मेरा भी पिछले महीने था! अब रुकिएगा मत। अगला गाना कब?',
    'en-IN': 'Mine was last month too! Don’t stop now. When’s the next song?',
  },
  bridge_sarvam: {
    'ta-IN': 'Sarvam AI மொழிபெயர்க்குது',
    'hi-IN': 'Sarvam AI अनुवाद करता है',
    'en-IN': 'Sarvam AI translates',
  },
  play_again: {
    'ta-IN': 'மறுபடி பார்க்கலாம்',
    'hi-IN': 'फिर से देखें',
    'en-IN': 'Play again',
  },
  you_said: {
    'ta-IN': 'நீங்க சொன்னது',
    'hi-IN': 'आपने कहा',
    'en-IN': 'You said',
  },
  yes_thats_it: {
    'ta-IN': 'ஆமா, இதுதான்',
    'hi-IN': 'हाँ, यही',
    'en-IN': 'Yes, that’s it',
  },
  say_again: {
    'ta-IN': 'மறுபடி சொல்றேன்',
    'hi-IN': 'फिर से बोलें',
    'en-IN': 'Say it again',
  },
  letter_link: {
    'ta-IN': 'ஒரு லெட்டர் வந்திருக்கு, புரியல',
    'hi-IN': 'एक चिट्ठी आई है, समझ नहीं आ रही',
    'en-IN': 'I got a letter I don’t understand',
  },
  letter_title: {
    'ta-IN': 'அந்த லெட்டர காட்டுங்க',
    'hi-IN': 'वह चिट्ठी दिखाइए',
    'en-IN': 'Show us the letter',
  },
  letter_lead: {
    'ta-IN': 'அது எத பத்தினதுன்னு சொல்றோம். அப்புறம் அதே மாதிரி லெட்டர் வந்தவங்கள கண்டுபிடிக்கலாம்.',
    'hi-IN': 'हम बताएँगे कि वह किस बारे में है। फिर ऐसे किसी को ढूँढेंगे जिसे वैसी ही चिट्ठी मिली थी।',
    'en-IN': 'We’ll tell you what it’s about, then look for someone who has been through the same.',
  },
  letter_privacy: {
    'ta-IN': 'Naanum போட்டோவ வெச்சுக்காது. ஆனா அத படிக்கிற Sarvam 45 நாள் வரைக்கும் வெச்சிருக்கும், Naanum நடத்துறவங்க அங்க பாக்க முடியும். பேரு, முகவரி, போன் நம்பர், அக்கவுண்ட் நம்பர மறைச்சுட்டு போட்டோ எடுங்க.',
    'hi-IN': 'Naanum फ़ोटो नहीं रखता। पर उसे पढ़ने वाली सेवा Sarvam उसे 45 दिन तक रखती है, और Naanum चलाने वाले वहाँ उसे देख सकते हैं। फ़ोटो लेने से पहले नाम, पता, फ़ोन और खाता नंबर ढक दीजिए।',
    'en-IN': 'Naanum doesn’t keep the photo. Sarvam, which reads it, keeps it for up to 45 days, and the people who run Naanum could see it there. Cover names, addresses, and phone and account numbers before you take it.',
  },
  letter_photo: {
    'ta-IN': 'போட்டோ எடுங்க இல்ல தேர்ந்தெடுங்க',
    'hi-IN': 'फ़ोटो लीजिए या चुनिए',
    'en-IN': 'Take or choose a photo',
  },
  letter_about: {
    'ta-IN': 'இது இத பத்தினதுன்னு தோணுது',
    'hi-IN': 'लगता है यह इस बारे में है',
    'en-IN': 'It seems to be about this',
  },
  letter_facts: {
    'ta-IN': 'லெட்டர்ல இருக்கிற தேதிகளும் தொகைகளும்',
    'hi-IN': 'चिट्ठी में लिखी तारीख़ें और रक़म',
    'en-IN': 'Dates and amounts in the letter',
  },
  letter_check: {
    'ta-IN': 'இத படிச்சது கம்ப்யூட்டர், தப்பு இருக்கலாம். லெட்டர நீங்களே ஒரு தடவ பாத்துக்கோங்க.',
    'hi-IN': 'इसे कंप्यूटर ने पढ़ा है और ग़लती हो सकती है। चिट्ठी ख़ुद भी देख लीजिए।',
    'en-IN': 'A computer read this and may be wrong. Check it against the letter yourself.',
  },
  letter_words: {
    'ta-IN': 'படிச்ச வார்த்தைகள காட்டு',
    'hi-IN': 'पढ़े गए शब्द दिखाएँ',
    'en-IN': 'Show the words it read',
  },
  letter_find: {
    'ta-IN': 'இத கடந்து வந்தவர கண்டுபிடிங்க',
    'hi-IN': 'ऐसे किसी को ढूँढें जो इससे गुज़रा हो',
    'en-IN': 'Find someone who has been through this',
  },
  letter_again: {
    'ta-IN': 'வேற போட்டோ',
    'hi-IN': 'दूसरी फ़ोटो',
    'en-IN': 'Use another photo',
  },
  reading_letter: {
    'ta-IN': 'லெட்டர படிக்கிறோம்…',
    'hi-IN': 'चिट्ठी पढ़ रहे हैं…',
    'en-IN': 'Reading the letter…',
  },
  error_unreadable: {
    'ta-IN': 'படிக்க முடியல. ஒரு பக்கத்த மட்டும், நல்ல வெளிச்சத்துல, நேரா வெச்சு போட்டோ எடுங்க.',
    'hi-IN': 'पढ़ नहीं पाए। एक ही पन्ना, सीधा रखकर, अच्छी रोशनी में फ़ोटो लीजिए।',
    'en-IN': 'We couldn’t read that. Photograph one page, flat and in good light.',
  },
  hear_them_in: {
    'ta-IN': '{name} சொல்றத {language}ல கேளுங்க',
    'hi-IN': '{name} को {language} में सुनें',
    'en-IN': 'Hear {name} in {language}',
  },
  their_voice_note: {
    'ta-IN': 'மொழிபெயர்ப்ப படிக்கிறது {name} குரலோட கம்ப்யூட்டர் நகல். அவங்க அனுமதியோட செஞ்சது. மொழிபெயர்ப்புல தப்பு இருக்கலாம்.',
    'hi-IN': 'अनुवाद पढ़ने वाली आवाज़ {name} की आवाज़ की कंप्यूटर से बनी नकल है, उनकी मंज़ूरी से। अनुवाद में ग़लती हो सकती है।',
    'en-IN': 'A computer copied {name}’s voice, with their OK, to read the translation. The translation may have mistakes.',
  },
  making_voice: {
    'ta-IN': '{name} குரல் தயாராகுது…',
    'hi-IN': '{name} की आवाज़ तैयार हो रही है…',
    'en-IN': 'Getting {name}’s voice ready…',
  },
  agree_own_voice: {
    'ta-IN': 'மத்த மொழிக்காரங்களும் என் கதைய என் குரல்லயே கேக்கட்டும். கம்ப்யூட்டர் என் குரல நகல் எடுத்து மொழிபெயர்ப்ப படிக்கும். (கட்டாயம் இல்ல)',
    'hi-IN': 'दूसरी भाषाओं के लोग भी मेरी कहानी मेरी ही आवाज़ में सुनें। कंप्यूटर मेरी आवाज़ की नकल बनाकर अनुवाद पढ़ेगा। (ज़रूरी नहीं)',
    'en-IN': 'Let people hear my story in their language in my own voice. A computer copies my voice to read the translation. (Optional)',
  },
  own_voice_title: {
    'ta-IN': 'உங்க குரல், மத்த மொழிகள்ல',
    'hi-IN': 'आपकी आवाज़, दूसरी भाषाओं में',
    'en-IN': 'Your voice, in other languages',
  },
  own_voice_note: {
    'ta-IN': 'உங்க கதையோட, பதில்களோட மொழிபெயர்ப்ப மட்டும் உங்க குரலோட நகல் படிக்கும். அது கம்ப்யூட்டர் நகல்னு கேக்குறவங்களுக்கு எப்பவும் சொல்லுவோம். மொழிபெயர்ப்புல தப்பு இருக்கலாம். எப்ப வேணும்னாலும் நிறுத்தலாம், அப்போ எல்லா நகல்களும் நீக்கப்படும்.',
    'hi-IN': 'आपकी आवाज़ की नकल सिर्फ़ आपकी कहानी और जवाबों के अनुवाद पढ़ेगी। सुनने वालों को हमेशा बताया जाएगा कि यह कंप्यूटर की बनाई नकल है। अनुवाद में ग़लती हो सकती है। आप इसे कभी भी रोक सकते हैं, तब सारी नकलें हटा दी जाएँगी।',
    'en-IN': 'The copy of your voice only reads translations of your story and your replies. Listeners are always told a computer made it. The translations may have mistakes. You can stop this at any time, and every copy is then deleted.',
  },
  own_voice_on: {
    'ta-IN': 'அனுமதிக்கிறேன்',
    'hi-IN': 'मंज़ूरी दें',
    'en-IN': 'Allow it',
  },
  own_voice_off: {
    'ta-IN': 'நிறுத்து',
    'hi-IN': 'रोकें',
    'en-IN': 'Stop it',
  },
  own_voice_is_on: {
    'ta-IN': 'நீங்க அனுமதிச்சிருக்கீங்க.',
    'hi-IN': 'आपने मंज़ूरी दी है।',
    'en-IN': 'You have allowed this.',
  },
  hear_own_voice: {
    'ta-IN': 'உங்க குரல்ல கேளுங்க',
    'hi-IN': 'अपनी आवाज़ में सुनें',
    'en-IN': 'Hear it in your voice',
  },
  tidied: {
    'ta-IN': 'தடுமாறினதை மட்டும் எடுத்துட்டோம்.',
    'hi-IN': 'बस अटके हुए शब्द हटाए हैं।',
    'en-IN': 'We only took out the stumbles.',
  },
  exact_words: {
    'ta-IN': 'நான் சொன்னபடியே இருக்கட்டும்',
    'hi-IN': 'जैसा बोला, वैसा ही रखें',
    'en-IN': 'Keep my exact words',
  },
  edit: {
    'ta-IN': 'மாத்தணும்',
    'hi-IN': 'बदलें',
    'en-IN': 'Edit',
  },
  writing_down: {
    'ta-IN': 'நீங்க சொன்னத எழுதிட்டு இருக்கோம்…',
    'hi-IN': 'आपकी बात लिखी जा रही है…',
    'en-IN': 'Writing down what you said…',
  },
  finding: {
    'ta-IN': 'இதுல இருந்து முன்னேறி வந்த ஒருத்தர தேடுறோம்…',
    'hi-IN': 'ऐसे किसी को ढूँढ रहे हैं जो यहाँ से आगे बढ़ा…',
    'en-IN': 'Looking for someone who moved forward from this…',
  },
  finding_answer: {
    'ta-IN': '{name} சொன்னதுல தேடுறோம்…',
    'hi-IN': '{name} की बातों में ढूँढ रहे हैं…',
    'en-IN': 'Looking through what {name} has shared…',
  },
  been_through: {
    'ta-IN': '{name} கூட இங்க இருந்தவங்க தான். விடாம முன்னேறினாங்க',
    'hi-IN': '{name} भी यहाँ थे, और आगे बढ़ते रहे',
    'en-IN': '{name} has been there too, and kept going',
  },
  different_story: {
    'ta-IN': 'நீங்க சொன்னதுல இருந்து இந்த கதை வேற',
    'hi-IN': 'यह कहानी आपकी बात से अलग है',
    'en-IN': 'This story is about something different from what you said',
  },
  speaks_ta: {
    'ta-IN': 'தமிழ்ல பேசுறாங்க',
    'hi-IN': 'तमिल में बोलते हैं',
    'en-IN': 'Speaks Tamil',
  },
  speaks_hi: {
    'ta-IN': 'ஹிந்தியில பேசுறாங்க',
    'hi-IN': 'हिंदी में बोलते हैं',
    'en-IN': 'Speaks Hindi',
  },
  speaks_en: {
    'ta-IN': 'இங்கிலீஷ்ல பேசுறாங்க',
    'hi-IN': 'अंग्रेज़ी में बोलते हैं',
    'en-IN': 'Speaks English',
  },
  speaks_other: {
    'ta-IN': 'பேசுற மொழி: {language}',
    'hi-IN': '{language} में बोलते हैं',
    'en-IN': 'Speaks {language}',
  },
  listen: {
    'ta-IN': 'கேளுங்க',
    'hi-IN': 'सुनें',
    'en-IN': 'Listen',
  },
  pause: {
    'ta-IN': 'நிறுத்து',
    'hi-IN': 'रोकें',
    'en-IN': 'Pause',
  },
  show_ta: {
    'ta-IN': 'தமிழ்ல காட்டு',
    'hi-IN': 'तमिल में भी दिखाएँ',
    'en-IN': 'Show Tamil',
  },
  show_hi: {
    'ta-IN': 'ஹிந்தியில காட்டு',
    'hi-IN': 'हिंदी में भी दिखाएँ',
    'en-IN': 'Show Hindi',
  },
  show_en: {
    'ta-IN': 'இங்கிலீஷ்ல காட்டு',
    'hi-IN': 'अंग्रेज़ी में भी दिखाएँ',
    'en-IN': 'Show English',
  },
  show_other: {
    'ta-IN': '{language} மொழியில காட்டு',
    'hi-IN': '{language} में भी दिखाएँ',
    'en-IN': 'Show {language}',
  },
  hide_original: {
    'ta-IN': 'மறை',
    'hi-IN': 'छिपाएँ',
    'en-IN': 'Hide',
  },
  no_caption: {
    'ta-IN': 'இந்த மொழியில இன்னும் எழுத்து இல்ல',
    'hi-IN': 'इस भाषा में अभी लिखा हुआ नहीं है',
    'en-IN': 'No captions in this language yet',
  },
  sample: {
    'ta-IN': 'மாதிரி கதை, உண்மையான நபர் இல்ல',
    'hi-IN': 'नमूना कहानी, असली इंसान नहीं',
    'en-IN': 'Sample story, not a real person',
  },
  computer_voice: {
    'ta-IN': 'கம்ப்யூட்டர் குரல்',
    'hi-IN': 'कंप्यूटर की आवाज़',
    'en-IN': 'Computer voice',
  },
  computer_voice_real: {
    'ta-IN': 'இது அவங்க சொன்ன வார்த்தைகள் தான். கம்ப்யூட்டர் குரல் படிக்குது',
    'hi-IN': 'ये उन्हीं के शब्द हैं, कंप्यूटर की आवाज़ में',
    'en-IN': 'These are their real words, read by a computer voice',
  },
  automatic: {
    'ta-IN': 'தானியங்கி மொழிபெயர்ப்பு',
    'hi-IN': 'अपने-आप किया गया अनुवाद',
    'en-IN': 'Automatic translation',
  },
  automatic_rough: {
    'ta-IN': 'தானா மொழிபெயர்த்தது. இந்த மொழியில அடிக்கடி தப்பு வரும், அதனால மறுபடி கேட்டு உறுதி பண்ணிக்கோங்க',
    'hi-IN': 'अपने आप हुआ अनुवाद। इस भाषा में अक्सर ग़लती होती है, इसलिए पूछकर पक्का कर लें',
    'en-IN': 'Automatic translation. In this language it is often wrong, so ask again if something sounds odd',
  },
  softened: {
    'ta-IN': 'சில வார்த்தைகள் மென்மையா மாத்தப்பட்டிருக்கு',
    'hi-IN': 'कुछ शब्द नरम किए गए हैं',
    'en-IN': 'Some words were made gentler',
  },
  beeped: {
    'ta-IN': 'சில வார்த்தைகள் பீப் பண்ணப்பட்டிருக்கு',
    'hi-IN': 'कुछ शब्दों पर बीप लगाई गई है',
    'en-IN': 'Some words were beeped',
  },
  not_advice: {
    'ta-IN': 'இது ஒருத்தரோட அனுபவம், அறிவுரை இல்ல.',
    'hi-IN': 'यह एक इंसान का अनुभव है, सलाह नहीं।',
    'en-IN': 'This is one person’s experience, not advice.',
  },
  ask_person: {
    'ta-IN': '{name} கிட்ட கேளுங்க',
    'hi-IN': '{name} से पूछिए',
    'en-IN': 'Ask {name} something',
  },
  your_question: {
    'ta-IN': 'உங்க கேள்வி',
    'hi-IN': 'आपका सवाल',
    'en-IN': 'Your question',
  },
  someone_else: {
    'ta-IN': 'வேற ஒருத்தர கேளுங்க',
    'hi-IN': 'किसी और को सुनें',
    'en-IN': 'Hear someone else',
  },
  back_to_story: {
    'ta-IN': '{name} கதைய மறுபடி கேளுங்க',
    'hi-IN': '{name} की कहानी फिर से',
    'en-IN': 'Back to {name}’s story',
  },
  unanswered: {
    'ta-IN': '{name} இதுக்கு இன்னும் பதில் சொல்லல',
    'hi-IN': '{name} ने अभी इसका जवाब नहीं दिया है',
    'en-IN': '{name} hasn’t answered this yet',
  },
  unanswered_more: {
    'ta-IN': 'நாங்க எப்பவும் பதில கற்பனை பண்ண மாட்டோம். வேற ஏதாவது கேக்கலாம்.',
    'hi-IN': 'नानुम कभी अपनी तरफ़ से जवाब नहीं बनाता। आप कुछ और पूछ सकते हैं।',
    'en-IN': 'Naanum never makes up an answer. You can ask something else.',
  },
  feeling_question: {
    'ta-IN': 'இது உங்களுக்கு தைரியம் குடுத்துச்சா?',
    'hi-IN': 'क्या इससे आपको हिम्मत मिली?',
    'en-IN': 'Did this give you courage?',
  },
  feeling_yes: {
    'ta-IN': 'ஆமா',
    'hi-IN': 'हाँ',
    'en-IN': 'Yes',
  },
  feeling_little: {
    'ta-IN': 'கொஞ்சம்',
    'hi-IN': 'थोड़ा',
    'en-IN': 'A little',
  },
  feeling_no: {
    'ta-IN': 'இல்ல',
    'hi-IN': 'नहीं',
    'en-IN': 'No',
  },
  feeling_thanks: {
    'ta-IN': 'சொன்னதுக்கு நன்றி.',
    'hi-IN': 'बताने के लिए शुक्रिया।',
    'en-IN': 'Thank you for telling us.',
  },
  feeling_lifted: {
    'ta-IN': 'நன்றி. இன்னிக்கு ஒரு சின்ன அடி போதும்.',
    'hi-IN': 'शुक्रिया। आज के लिए एक छोटा क़दम काफ़ी है।',
    'en-IN': 'Thank you. One small step is enough for today.',
  },
  none_title: {
    'ta-IN': 'இதப் பத்தி இன்னும் யாரும் பேசல',
    'hi-IN': 'इस बारे में अभी किसी ने नहीं बताया',
    'en-IN': 'No one has shared this yet',
  },
  none_closest: {
    'ta-IN': 'இந்த கதை வேற ஒண்ண பத்தினது. ஆனாலும் உங்களுக்கு தைரியம் குடுக்கலாம்.',
    'hi-IN': 'यह कहानी किसी और बारे में है, फिर भी शायद आपको हिम्मत दे।',
    'en-IN': 'This story is about something different, but it may still give you courage.',
  },
  hear_person: {
    'ta-IN': '{name} பேசுறத கேளுங்க',
    'hi-IN': '{name} को सुनें',
    'en-IN': 'Hear {name}',
  },
  none_again: {
    'ta-IN': 'வேற மாதிரி சொல்றேன்',
    'hi-IN': 'दूसरे शब्दों में कहें',
    'en-IN': 'Say it another way',
  },
  help_title: {
    'ta-IN': 'நீங்க முக்கியம். இத தனியா தாங்க வேண்டாம்.',
    'hi-IN': 'आप मायने रखते हैं। आपको यह अकेले नहीं सहना है।',
    'en-IN': 'You matter, and you don’t have to face this alone.',
  },
  help_call: {
    'ta-IN': 'டெலி மானஸ் 14416 கூப்பிடுங்க',
    'hi-IN': 'टेली मानस 14416 पर कॉल करें',
    'en-IN': 'Call Tele MANAS 14416',
  },
  help_free: {
    'ta-IN': 'இலவசம். பகல், ராத்திரி எப்பவும் பேசலாம்.',
    'hi-IN': 'मुफ़्त। दिन हो या रात, कभी भी।',
    'en-IN': 'Free, at any hour of the day or night.',
  },
  help_danger: {
    'ta-IN': 'யாருக்காவது இப்பவே ஆபத்துன்னா 112 கூப்பிடுங்க',
    'hi-IN': 'अगर किसी को अभी ख़तरा है, 112 पर कॉल करें',
    'en-IN': 'If someone is in danger right now, call 112',
  },
  help_trust: {
    'ta-IN': 'இல்லன்னா நீங்க நம்புற ஒருத்தர இப்பவே கூப்பிடுங்க.',
    'hi-IN': 'या अभी किसी भरोसेमंद इंसान को फ़ोन करें।',
    'en-IN': 'Or call someone you trust, now.',
  },
  im_safe: {
    'ta-IN': 'நான் பாதுகாப்பா இருக்கேன், தொடரலாம்',
    'hi-IN': 'मैं सुरक्षित हूँ, आगे बढ़ें',
    'en-IN': 'I’m safe, continue',
  },
  go_back: {
    'ta-IN': 'திரும்பிப் போ',
    'hi-IN': 'वापस जाएँ',
    'en-IN': 'Go back',
  },
  error_silent: {
    'ta-IN': 'எதுவும் கேக்கல. மறுபடி முயற்சி பண்ணுங்க.',
    'hi-IN': 'कुछ सुनाई नहीं दिया। फिर से कोशिश करें।',
    'en-IN': 'I didn’t hear anything. Please try again.',
  },
  error_too_long: {
    'ta-IN': 'ரொம்ப நீளமா இருக்கு. 25 நொடிக்குள்ள பேசுங்க, இல்ல 500 எழுத்துக்குள்ள எழுதுங்க.',
    'hi-IN': 'यह बहुत लंबा है। 25 सेकंड के अंदर बोलें या 500 अक्षरों के अंदर लिखें।',
    'en-IN': 'That’s too long. Please keep it under 25 seconds, or 500 characters.',
  },
  error_language: {
    'ta-IN': 'எந்த மொழின்னு தெரியல. மேல உங்க மொழியத் தேர்ந்தெடுத்து மறுபடி சொல்லுங்க.',
    'hi-IN': 'समझ नहीं आया कि यह कौन सी भाषा है। ऊपर अपनी भाषा चुनकर फिर से कहिए।',
    'en-IN': 'We couldn’t tell which language that was. Choose yours at the top, then try again.',
  },
  error_no_voice: {
    'ta-IN': 'இந்த மொழிக்கு இன்னும் கம்ப்யூட்டர் குரல் இல்ல. உங்க குரல்லயே பதிவு பண்ணுங்க.',
    'hi-IN': 'इस भाषा के लिए अभी कंप्यूटर की आवाज़ नहीं है। अपनी आवाज़ में रिकॉर्ड कीजिए।',
    'en-IN': 'There’s no computer voice for this language yet. Please record your own voice.',
  },
  error_saved_today: {
    'ta-IN': 'இது வரைக்கும் சொன்ன பதில்கள் பத்திரமா இருக்கு. இப்பவே பகிரலாம், இல்ல கீழ இருக்கிற உங்க லிங்க வெச்சுக்கிட்டு நாளைக்கு வந்து இன்னும் சேர்க்கலாம்.',
    'hi-IN': 'अब तक के आपके जवाब सुरक्षित हैं। आप इन्हें अभी साझा कर सकते हैं, या नीचे दिया अपना लिंक सँभालकर रखें और कल आकर और जोड़ें।',
    'en-IN': 'Your answers so far are safely saved. You can share them now, or keep your link below and come back tomorrow to add more.',
  },
  error_daily_limit: {
    'ta-IN': 'இன்னிக்கு இருந்த அளவு முடிஞ்சிடுச்சு. முதல் பக்கத்துல இருக்கிற கதைகள இன்னும் கேக்கலாம்.',
    'hi-IN': 'आज की सीमा पूरी हो गई है। पहले पेज की कहानियाँ आप अब भी सुन सकते हैं।',
    'en-IN': 'Naanum has reached today’s limit. You can still hear the stories on the first screen.',
  },
  error_unavailable: {
    'ta-IN': 'இப்போ இது முடியல. கொஞ்ச நேரம் கழிச்சு மறுபடி முயற்சி பண்ணுங்க.',
    'hi-IN': 'अभी यह नहीं हो पाया। थोड़ी देर में फिर कोशिश करें।',
    'en-IN': 'That didn’t work just now. Please try again in a moment.',
  },
  error_gone: {
    'ta-IN': 'இந்த கதை இப்போ இங்க இல்ல.',
    'hi-IN': 'यह कहानी अब यहाँ नहीं है।',
    'en-IN': 'This story is no longer here.',
  },
  error_mic_blocked: {
    'ta-IN': 'மைக்குக்கு அனுமதி இல்ல. பிரவுசர் செட்டிங்ஸ்ல அனுமதி குடுங்க, இல்ல டைப் பண்ணுங்க.',
    'hi-IN': 'माइक की अनुमति नहीं है। ब्राउज़र की सेटिंग में अनुमति दें या लिखकर बताएँ।',
    'en-IN': 'The microphone is blocked. Allow it in your browser’s settings, or type instead.',
  },
  error_mic_missing: {
    'ta-IN': 'மைக் கிடைக்கல. டைப் பண்ணலாம்.',
    'hi-IN': 'माइक नहीं मिला। आप लिखकर बता सकते हैं।',
    'en-IN': 'No microphone was found. You can type instead.',
  },
  error_mic_ready: {
    'ta-IN': 'மைக் தயார். இப்போ அழுத்திப் பிடிச்சு பேசுங்க.',
    'hi-IN': 'माइक तैयार है। अब दबाकर बोलिए।',
    'en-IN': 'The microphone is ready. Hold the button and speak.',
  },
  leave_story: {
    'ta-IN': 'உங்க கதைய சொல்லி இன்னொருத்தருக்கு தைரியம் குடுங்க',
    'hi-IN': 'अपनी कहानी सुनाइए, किसी को हिम्मत दीजिए',
    'en-IN': 'Share your story and give someone courage',
  },
  left_out: {
    'ta-IN': 'சில வார்த்தைகள் விடப்பட்டிருக்கு',
    'hi-IN': 'कुछ शब्द हटा दिए गए हैं',
    'en-IN': 'Some words were left out',
  },
  tell_title: {
    'ta-IN': 'உங்க கதை ஒருத்தருக்கு தைரியம் குடுக்கும்',
    'hi-IN': 'आपकी कहानी किसी को हिम्मत दे सकती है',
    'en-IN': 'Your story can give someone courage',
  },
  tell_lead: {
    'ta-IN': 'நீங்க எப்படி முன்னேறி வந்தீங்கன்னு சொல்லுங்க. ஆறு சின்ன கேள்வி, ஒவ்வொண்ணுக்கும் 25 நொடி வரைக்கும். முதல் கேள்விக்கு மட்டும் பதில் சொன்னா போதும்.',
    'hi-IN': 'बताइए कि आप कैसे आगे बढ़े। छह छोटे सवाल, हर एक के लिए 25 सेकंड तक। सिर्फ़ पहला ज़रूरी है।',
    'en-IN': 'Tell them how you moved forward. Six short questions, up to 25 seconds each. Only the first one is needed.',
  },
  tell_name: {
    'ta-IN': 'உங்கள எப்படி கூப்பிடணும்?',
    'hi-IN': 'आपको किस नाम से पुकारें?',
    'en-IN': 'What should we call you?',
  },
  tell_name_hint: {
    'ta-IN': 'உண்மையான பேர் வேண்டாம். ஒரு புனைப்பேர் போதும்.',
    'hi-IN': 'असली नाम नहीं, कोई भी उपनाम चुनिए।',
    'en-IN': 'Pick a nickname, not your real name.',
  },
  tell_language: {
    'ta-IN': 'எந்த மொழியில பேசுவீங்க?',
    'hi-IN': 'आप किस भाषा में बोलेंगे?',
    'en-IN': 'Which language will you speak?',
  },
  tell_theme: {
    'ta-IN': 'எத பத்தின கதை?',
    'hi-IN': 'कहानी किस बारे में है?',
    'en-IN': 'What is it about?',
  },
  theme_exam: {
    'ta-IN': 'பரீட்சை',
    'hi-IN': 'परीक्षा',
    'en-IN': 'An exam',
  },
  theme_job: {
    'ta-IN': 'வேலை',
    'hi-IN': 'नौकरी',
    'en-IN': 'A job',
  },
  theme_money: {
    'ta-IN': 'பணம்',
    'hi-IN': 'पैसे',
    'en-IN': 'Money',
  },
  theme_confidence: {
    'ta-IN': 'தன்னம்பிக்கை, இல்லன்னா புதுசா ஒண்ணு தொடங்குறது',
    'hi-IN': 'आत्मविश्वास, या कुछ नया शुरू करना',
    'en-IN': 'Confidence, or starting something new',
  },
  theme_motivation: {
    'ta-IN': 'ஊக்கம், மறுபடி எழுந்து நிக்கிறது',
    'hi-IN': 'प्रेरणा, या फिर से उठ खड़े होना',
    'en-IN': 'Motivation, or getting going again',
  },
  theme_legal: {
    'ta-IN': 'சட்டம் சம்பந்தமா',
    'hi-IN': 'क़ानूनी मामला',
    'en-IN': 'A legal matter',
  },
  theme_abroad: {
    'ta-IN': 'வெளிநாட்டு வாழ்க்கை',
    'hi-IN': 'विदेश में ज़िंदगी',
    'en-IN': 'Life abroad',
  },
  theme_other: {
    'ta-IN': 'வேற ஏதோ',
    'hi-IN': 'कुछ और',
    'en-IN': 'Something else',
  },
  know_title: {
    'ta-IN': 'ஆரம்பிக்கிறதுக்கு முன்னாடி',
    'hi-IN': 'शुरू करने से पहले',
    'en-IN': 'Before you start',
  },
  know_public: {
    'ta-IN': 'பொதுவான இணையதளத்துல, முன்பின் தெரியாதவங்க உங்க கதைய கேப்பாங்க.',
    'hi-IN': 'आपकी कहानी एक सार्वजनिक वेबसाइट पर अनजान लोग सुनेंगे।',
    'en-IN': 'Strangers will hear your story on a public website.',
  },
  know_voice: {
    'ta-IN': 'உங்களுக்கு தெரிஞ்சவங்க உங்க குரல அடையாளம் கண்டுபிடிக்கலாம்.',
    'hi-IN': 'आपको जानने वाले लोग आपकी आवाज़ पहचान सकते हैं।',
    'en-IN': 'People who know you may recognise your voice.',
  },
  know_sarvam: {
    'ta-IN': 'உங்க பதிவ எழுத்தா மாத்தவும் மொழிபெயர்க்கவும் Sarvam சேவைய பயன்படுத்துறோம்.',
    'hi-IN': 'आपकी रिकॉर्डिंग को लिखने और अनुवाद करने के लिए Sarvam की सेवा इस्तेमाल होती है।',
    'en-IN': 'Sarvam’s service processes your recording to write it down and translate it.',
  },
  know_remove: {
    'ta-IN': 'உங்க தனிப்பட்ட லிங்க் மூலமா எப்ப வேணாலும் கதைய நீக்கலாம்.',
    'hi-IN': 'अपने निजी लिंक से आप कहानी कभी भी हटा सकते हैं।',
    'en-IN': 'You can remove your story at any time with your private link.',
  },
  agree_adult: {
    'ta-IN': 'எனக்கு 18 வயசு முடிஞ்சிடுச்சு.',
    'hi-IN': 'मेरी उम्र 18 साल या उससे ज़्यादा है।',
    'en-IN': 'I am 18 or over.',
  },
  agree_story: {
    'ta-IN': 'மேல இருக்கிறத படிச்சேன். என் கதைய பகிர சம்மதம்.',
    'hi-IN': 'मैंने ऊपर लिखी बातें पढ़ ली हैं और कहानी साझा करने के लिए सहमति है।',
    'en-IN': 'I’ve read this and agree to share my story.',
  },
  agree_video: {
    'ta-IN': 'எங்க ஹேக்கத்தான் வீடியோவுலயும் பயன்படுத்தலாம். (கட்டாயம் இல்ல)',
    'hi-IN': 'इसे हमारे हैकाथॉन वीडियो में भी दिखाया जा सकता है। (ज़रूरी नहीं)',
    'en-IN': 'It may also appear in our hackathon video. (Optional)',
  },
  tell_start: {
    'ta-IN': 'ஆரம்பிக்கலாம்',
    'hi-IN': 'शुरू करें',
    'en-IN': 'Start',
  },
  count: {
    'ta-IN': '{total} கேள்வில {number}',
    'hi-IN': '{total} में से {number}',
    'en-IN': '{number} of {total}',
  },
  prompt_1: {
    'ta-IN': 'இன்னிக்கு எப்படி இருக்கீங்க? எத கடந்து வந்தீங்க?',
    'hi-IN': 'आज आप कैसे हैं, और क्या पार करके यहाँ तक पहुँचे?',
    'en-IN': 'How are you today, and what did you come through?',
  },
  prompt_2: {
    'ta-IN': 'உங்க கூட நின்னது யாரு? அவங்ககிட்ட எப்படி சொன்னீங்க?',
    'hi-IN': 'आपके साथ कौन खड़ा रहा, और आपने उन्हें कैसे बताया?',
    'en-IN': 'Who stood by you, and how did you tell them?',
  },
  prompt_3: {
    'ta-IN': 'ரொம்ப கஷ்டமான நாள்ல எது உங்கள தாங்குச்சு?',
    'hi-IN': 'सबसे मुश्किल दिन में किस बात ने आपको थामे रखा?',
    'en-IN': 'What kept you going on the hardest day?',
  },
  prompt_4: {
    'ta-IN': 'எந்த சின்ன முயற்சி ரொம்ப உதவுச்சு?',
    'hi-IN': 'किस छोटे क़दम ने सबसे ज़्यादा मदद की?',
    'en-IN': 'What small step helped you most?',
  },
  prompt_5: {
    'ta-IN': 'இப்போ எத நினைச்சு பெருமைப்படுறீங்க?',
    'hi-IN': 'अब आपको किस बात पर गर्व है?',
    'en-IN': 'What are you proud of now?',
  },
  prompt_6: {
    'ta-IN': 'இன்னிக்கு தொடங்குற ஒருத்தருக்கு என்ன சொல்வீங்க?',
    'hi-IN': 'आज शुरुआत कर रहे किसी इंसान से क्या कहेंगे?',
    'en-IN': 'What would you tell someone starting out today?',
  },
  first_needed: {
    'ta-IN': 'பேர், போன் நம்பர், வேலை பாக்குற இடம் சொல்ல வேண்டாம்.',
    'hi-IN': 'नाम, फ़ोन नंबर या काम की जगह मत बताइए।',
    'en-IN': 'Please leave out names, phone numbers and workplaces.',
  },
  next_question: {
    'ta-IN': 'அடுத்த கேள்வி',
    'hi-IN': 'अगला सवाल',
    'en-IN': 'Next question',
  },
  record_again: {
    'ta-IN': 'மறுபடி சொல்றேன்',
    'hi-IN': 'फिर से बताएँ',
    'en-IN': 'Answer again',
  },
  skip: {
    'ta-IN': 'இத விட்டுடலாம்',
    'hi-IN': 'यह सवाल छोड़ें',
    'en-IN': 'Skip this one',
  },
  see_all: {
    'ta-IN': 'என் முழு கதைய பாக்குறேன்',
    'hi-IN': 'मेरी पूरी कहानी देखें',
    'en-IN': 'See my whole story',
  },
  other_languages: {
    'ta-IN': 'மத்த மொழிகள்ல பாக்க',
    'hi-IN': 'बाकी भाषाओं में देखें',
    'en-IN': 'See it in the other languages',
  },
  choose_hurt: {
    'ta-IN': 'ஒரு வார்த்தை யாரையாவது காயப்படுத்தலாம்',
    'hi-IN': 'एक शब्द किसी को चोट पहुँचा सकता है',
    'en-IN': 'One word may hurt someone',
  },
  choose_hurt_why: {
    'ta-IN': 'உங்க உணர்வு அப்படியே இருக்கும். அந்த வார்த்தைய மட்டும் என்ன பண்ணலாம்னு நீங்களே முடிவு பண்ணுங்க.',
    'hi-IN': 'आपकी भावना वैसी ही रहेगी। सिर्फ़ उस शब्द का क्या करना है, यह आप तय करें।',
    'en-IN': 'Your feeling stays as it is. You decide what happens to that word.',
  },
  choose_details: {
    'ta-IN': 'இதுல தனிப்பட்ட தகவல் இருக்கு',
    'hi-IN': 'इसमें निजी जानकारी है',
    'en-IN': 'This gives away private details',
  },
  choose_details_why: {
    'ta-IN': 'பேர், நம்பர், இடம் மூலமா யாரையாவது அடையாளம் கண்டுபிடிக்கலாம்.',
    'hi-IN': 'नाम, नंबर या जगह से किसी की पहचान हो सकती है।',
    'en-IN': 'A name, number or place could show who someone is.',
  },
  choose_cannot: {
    'ta-IN': 'இந்த வார்த்தைய மட்டும் எடுக்க முடியல. அது இல்லாம மறுபடி சொல்லுங்க.',
    'hi-IN': 'सिर्फ़ इस शब्द को हटाना नहीं हो पाया। इसके बिना फिर से बताइए।',
    'en-IN': 'We couldn’t take out just that word. Please answer again without it.',
  },
  as_recorded: {
    'ta-IN': 'நீங்க சொன்னது',
    'hi-IN': 'जैसा आपने कहा',
    'en-IN': 'As you said it',
  },
  with_beep: {
    'ta-IN': 'பீப் போட்டது',
    'hi-IN': 'बीप के साथ',
    'en-IN': 'With the beep',
  },
  your_choice: {
    'ta-IN': 'நீங்க சொல்லாம எதுவும் மாறாது.',
    'hi-IN': 'आपके चुने बिना कुछ नहीं बदलेगा।',
    'en-IN': 'Nothing changes unless you choose it.',
  },
  beep_it: {
    'ta-IN': 'பீப் போடுங்க',
    'hi-IN': 'बीप लगाएँ',
    'en-IN': 'Beep it',
  },
  leave_out: {
    'ta-IN': 'அந்த வார்த்தைய விட்டுடுங்க',
    'hi-IN': 'उस शब्द को हटा दें',
    'en-IN': 'Leave the word out',
  },
  use_kinder: {
    'ta-IN': 'மென்மையான வார்த்தைகள்ல காட்டுங்க:',
    'hi-IN': 'नरम शब्दों में दिखाएँ:',
    'en-IN': 'Show kinder words instead:',
  },
  choose_now: {
    'ta-IN': 'ஒரு வார்த்தைய பத்தி முடிவு பண்ணணும்',
    'hi-IN': 'एक शब्द के बारे में तय करना है',
    'en-IN': 'Decide about a word',
  },
  add_answer: {
    'ta-IN': 'இதுக்கும் பதில் சொல்றேன்',
    'hi-IN': 'इसका जवाब भी दें',
    'en-IN': 'Answer this too',
  },
  captions_note: {
    'ta-IN': 'எழுத்து கம்ப்யூட்டர் எழுதினது, தப்பு இருக்கலாம். உங்க வார்த்தைகள் தப்பா இருந்தா மறுபடி சொல்லுங்க.',
    'hi-IN': 'लिखे हुए शब्द कंप्यूटर ने बनाए हैं, ग़लती हो सकती है। आपके शब्द ग़लत हों तो फिर से बताइए।',
    'en-IN': 'A computer wrote the captions, so there may be mistakes. If your own words are wrong, answer again.',
  },
  story_draft: {
    'ta-IN': 'ஒரு தடவ கேட்டுப் பாருங்க',
    'hi-IN': 'एक बार सुन लीजिए',
    'en-IN': 'Listen to it once',
  },
  story_draft_note: {
    'ta-IN': 'இது சரின்னு தோணினா மட்டும் பகிருங்க. நீங்க பகிர்ற வரைக்கும் இத வேற யாரும் கேக்க முடியாது.',
    'hi-IN': 'ठीक लगे तभी साझा करें। जब तक आप साझा नहीं करते, इसे कोई और नहीं सुन सकता।',
    'en-IN': 'Share it only if it feels right. Until you do, nobody else can listen to it.',
  },
  story_review: {
    'ta-IN': 'நன்றி. உங்க கதை வந்து சேர்ந்துடுச்சு.',
    'hi-IN': 'शुक्रिया। आपकी कहानी मिल गई है।',
    'en-IN': 'Thank you. We have your story.',
  },
  story_review_note: {
    'ta-IN': 'நாங்க ஒரு தடவ கேட்டுட்டு வெளியிடுவோம். இப்போ ஏதாவது மாத்தினா, மறுபடி பகிரணும்.',
    'hi-IN': 'हम एक बार सुनकर इसे प्रकाशित करेंगे। अभी कुछ बदला तो फिर से साझा करना होगा।',
    'en-IN': 'We’ll listen once before it goes out. If you change an answer now, you’ll need to share it again.',
  },
  story_declined: {
    'ta-IN': 'இந்த கதைய வெளியிட முடியல',
    'hi-IN': 'यह कहानी प्रकाशित नहीं हो पाई',
    'en-IN': 'We couldn’t publish this story',
  },
  story_declined_note: {
    'ta-IN': 'இத வேற யாரும் கேக்க முடியாது. வேணும்னா கீழ நீக்கிடலாம்.',
    'hi-IN': 'इसे कोई और नहीं सुन सकता। चाहें तो नीचे से हटा सकते हैं।',
    'en-IN': 'Nobody else can listen to it. You can remove it below.',
  },
  out_now: {
    'ta-IN': 'உங்க கதை இப்போ வெளிய இருக்கு',
    'hi-IN': 'आपकी कहानी अब सबके लिए है',
    'en-IN': 'Your story is out there now',
  },
  out_note: {
    'ta-IN': 'எத்தன பேர் கேட்டாங்கன்னும், அவங்க கேள்விகளையும் இங்க பாக்கலாம்.',
    'hi-IN': 'कितने लोगों ने सुनी और उनके सवाल, यहाँ दिखेंगे।',
    'en-IN': 'Come back here to see how many people it reaches, and what they ask you.',
  },
  reached_one: {
    'ta-IN': 'உங்க கதை {count} நபர்கிட்ட போய் சேர்ந்திருக்கு',
    'hi-IN': 'आपकी कहानी {count} इंसान तक पहुँची',
    'en-IN': 'Your story reached {count} person',
  },
  reached_many: {
    'ta-IN': 'உங்க கதை {count} பேர்கிட்ட போய் சேர்ந்திருக்கு',
    'hi-IN': 'आपकी कहानी {count} लोगों तक पहुँची',
    'en-IN': 'Your story reached {count} people',
  },
  reached_note: {
    'ta-IN': 'அவங்களுக்கு தைரியம் குடுத்ததுக்கு நன்றி.',
    'hi-IN': 'उन्हें हिम्मत देने के लिए शुक्रिया।',
    'en-IN': 'Thank you for giving them courage.',
  },
  approve: {
    'ta-IN': 'என் கதைய பகிருங்க',
    'hi-IN': 'मेरी कहानी साझा करें',
    'en-IN': 'Share my story',
  },
  approve_first: {
    'ta-IN': 'முதல் கேள்விக்கு பதில் சொன்ன அப்புறம் பகிரலாம்.',
    'hi-IN': 'पहले सवाल का जवाब देने के बाद साझा कर सकते हैं।',
    'en-IN': 'You can share it once the first question is answered.',
  },
  approve_choose: {
    'ta-IN': 'முதல்ல அந்த வார்த்தைய பத்தி முடிவு பண்ணுங்க.',
    'hi-IN': 'पहले उस शब्द के बारे में तय कर लें।',
    'en-IN': 'Please decide about the marked word first.',
  },
  notices_title: {
    'ta-IN': 'யாராவது பதில் சொன்னா தெரிஞ்சுக்கோங்க',
    'hi-IN': 'कोई जवाब दे तो जानिए',
    'en-IN': 'Know when someone answers',
  },
  notices_note: {
    'ta-IN': 'யாராவது நானும்னு சொன்னா, பதில் சொன்னா, இல்ல நீங்க கடந்து வந்த ஒன்ன பகிர்ந்தா, இங்க சொல்லும். யாரோட வார்த்தைகளும் அதுல தெரியாது. ஆஃப் பண்ற வரைக்கும் இந்த பிரவுசரையும் எந்த குரல் உங்களோடதுன்னும் நினைவுல வெச்சிருக்கும்.',
    'hi-IN': 'कोई “मैं भी” कहे, जवाब दे, या ऐसा कुछ बताए जिससे आप भी गुज़रे हैं, तो यहाँ सूचना आएगी। उसमें किसी के शब्द नहीं दिखेंगे। बंद करने तक नानुम यह ब्राउज़र और आपकी आवाज़ें याद रखता है।',
    'en-IN': 'When someone says Naanum, answers you, or shares something you’ve lived too. It never shows anyone’s words. Until you turn it off, Naanum remembers this browser and which voices are yours.',
  },
  notices_on: {
    'ta-IN': 'அறிவிப்புகள ஆன் பண்ணு',
    'hi-IN': 'सूचनाएँ चालू करें',
    'en-IN': 'Turn on notifications',
  },
  notices_off: {
    'ta-IN': 'அறிவிப்புகள ஆஃப் பண்ணு',
    'hi-IN': 'सूचनाएँ बंद करें',
    'en-IN': 'Turn off notifications',
  },
  notices_are_on: {
    'ta-IN': 'அறிவிப்புகள் ஆன்ல இருக்கு.',
    'hi-IN': 'सूचनाएँ चालू हैं।',
    'en-IN': 'Notifications are on.',
  },
  notices_this: {
    'ta-IN': 'இந்த குரலுக்கும் சொல்லு',
    'hi-IN': 'इस आवाज़ के बारे में भी बताएँ',
    'en-IN': 'Tell me about this voice too',
  },
  notices_blocked: {
    'ta-IN': 'இந்த பிரவுசர் நானும் அறிவிப்புகள தடுக்குது. பிரவுசர் செட்டிங்ஸ்ல இந்த தளத்துக்கு அனுமதி கொடுக்கலாம்.',
    'hi-IN': 'यह ब्राउज़र नानुम की सूचनाएँ रोक रहा है। ब्राउज़र की सेटिंग में इस साइट को अनुमति दे सकते हैं।',
    'en-IN': 'This browser is blocking Naanum’s notifications. You can allow them for this site in the browser’s settings.',
  },
  notices_iphone: {
    'ta-IN': 'iPhone-ல அறிவிப்புகள் வர, Share-அ தொட்டு Add to Home Screen-அ தேர்ந்தெடுங்க. அங்கிருந்து நானும்-அ திறந்து, அங்கயே உங்க குரல பதிவு பண்ணுங்க.',
    'hi-IN': 'iPhone पर सूचनाएँ पाने के लिए Share छूकर Add to Home Screen चुनें। फिर नानुम वहीं से खोलें और अपनी आवाज़ वहीं रिकॉर्ड करें।',
    'en-IN': 'To get notifications on an iPhone, tap Share, then Add to Home Screen. Open Naanum from there, and record your voice there.',
  },
  notices_failed: {
    'ta-IN': 'இப்போ முடியல. திரும்ப முயற்சி பண்ணுங்க.',
    'hi-IN': 'अभी नहीं हो पाया। फिर से कोशिश करें।',
    'en-IN': 'That didn’t work. Please try again.',
  },
  link_title: {
    'ta-IN': 'இந்த லிங்க பத்திரமா வெச்சுக்கோங்க',
    'hi-IN': 'यह लिंक सँभालकर रखें',
    'en-IN': 'Keep this link',
  },
  link_note: {
    'ta-IN': 'கதைய மாத்தவும் நீக்கவும் இந்த லிங்க் வேணும். வேற யாருக்கும் அனுப்ப வேண்டாம்.',
    'hi-IN': 'कहानी बदलने या हटाने के लिए यही लिंक चाहिए। इसे किसी और को न भेजें।',
    'en-IN': 'You need it to change or remove your story. Don’t send it to anyone else.',
  },
  link_copy: {
    'ta-IN': 'லிங்க காப்பி பண்ணு',
    'hi-IN': 'लिंक कॉपी करें',
    'en-IN': 'Copy my link',
  },
  link_copied: {
    'ta-IN': 'காப்பி ஆயிடுச்சு. உங்களுக்கே அனுப்பி வெச்சுக்கோங்க.',
    'hi-IN': 'कॉपी हो गया। इसे ख़ुद को भेजकर रख लें।',
    'en-IN': 'Copied. Send it to yourself so you don’t lose it.',
  },
  remove: {
    'ta-IN': 'என் கதைய நீக்கணும்',
    'hi-IN': 'मेरी कहानी हटाएँ',
    'en-IN': 'Remove my story',
  },
  remove_sure: {
    'ta-IN': 'உங்க கதை, பதிவுகள் எல்லாம் நிரந்தரமா நீக்கப்படும். திரும்ப கொண்டுவர முடியாது. நீக்கலாமா?',
    'hi-IN': 'आपकी कहानी और सारी रिकॉर्डिंग हमेशा के लिए हट जाएँगी। इन्हें वापस नहीं लाया जा सकता। हटा दें?',
    'en-IN': 'Your story and all its recordings will be removed for good. This can’t be undone. Remove it?',
  },
  removed: {
    'ta-IN': 'உங்க கதை நீக்கப்பட்டுடுச்சு',
    'hi-IN': 'आपकी कहानी हटा दी गई है',
    'en-IN': 'Your story has been removed',
  },
  removed_note: {
    'ta-IN': 'பதிவுகள், எழுத்து எல்லாம் எங்ககிட்ட இருந்து நீக்கப்பட்டுடுச்சு.',
    'hi-IN': 'रिकॉर्डिंग और लिखे हुए शब्द, सब हमारे यहाँ से हट गए हैं।',
    'en-IN': 'The recordings and captions are gone from Naanum.',
  },
  gone_note: {
    'ta-IN': 'லிங்க் முழுசா இருக்கான்னு பாருங்க. பழைய அழைப்பா இருந்தா, அனுப்பினவங்ககிட்ட புது லிங்க் கேளுங்க.',
    'hi-IN': 'देखिए कि लिंक पूरा है या नहीं। पुराना न्योता हो तो भेजने वाले से नया लिंक माँगिए।',
    'en-IN': 'Check that you have the whole link. If it’s an old invitation, ask the person who sent it for a new one.',
  },
  to_listening: {
    'ta-IN': 'கதைகள கேக்கலாம்',
    'hi-IN': 'कहानियाँ सुनें',
    'en-IN': 'Listen to stories',
  },
  help_kept: {
    'ta-IN': 'நீங்க சொன்னது பத்திரமா இருக்கு. தயாரா இருக்கும்போது தொடரலாம்.',
    'hi-IN': 'आपने जो कहा वह सुरक्षित है। जब ठीक लगे तब आगे बढ़ें।',
    'en-IN': 'What you said is safe. You can carry on when you’re ready.',
  },
  try_again: {
    'ta-IN': 'மறுபடி முயற்சி பண்ணு',
    'hi-IN': 'फिर कोशिश करें',
    'en-IN': 'Try again',
  },
  opening: {
    'ta-IN': 'திறக்குது',
    'hi-IN': 'खुल रहा है',
    'en-IN': 'Opening',
  },
  checking: {
    'ta-IN': 'கேட்டு எழுதிட்டு இருக்கோம். கொஞ்ச நேரம் ஆகலாம்',
    'hi-IN': 'सुनकर लिख रहे हैं। थोड़ा समय लग सकता है',
    'en-IN': 'Listening and writing it down. This can take a little while',
  },
  making: {
    'ta-IN': 'தயார் பண்ணிட்டு இருக்கோம்',
    'hi-IN': 'तैयार कर रहे हैं',
    'en-IN': 'Getting it ready',
  },
  sending: {
    'ta-IN': 'அனுப்பிட்டு இருக்கோம்',
    'hi-IN': 'भेज रहे हैं',
    'en-IN': 'Sending',
  },
  removing: {
    'ta-IN': 'நீக்கிட்டு இருக்கோம்',
    'hi-IN': 'हटा रहे हैं',
    'en-IN': 'Removing',
  },
  error_refused: {
    'ta-IN': 'இத சேர்க்க முடியல, வெச்சுக்கவும் இல்ல. இது யாரையாவது தாக்குற மாதிரியோ மிரட்டுற மாதிரியோ இருக்கு. வேற மாதிரி சொல்லிப் பாருங்க.',
    'hi-IN': 'यह जोड़ा नहीं गया और रखा भी नहीं गया। इसमें किसी पर हमला या धमकी लगती है। किसी और तरह से बताकर देखिए।',
    'en-IN': 'We couldn’t add this and haven’t kept it. It seems to attack or threaten someone. Try saying it another way.',
  },
  error_closed: {
    'ta-IN': 'இந்த கதைய இனி மாத்த முடியாது.',
    'hi-IN': 'यह कहानी अब बदली नहीं जा सकती।',
    'en-IN': 'This story can no longer be changed.',
  },
  error_changed: {
    'ta-IN': 'ஏதோ மாறியிருக்கு, இல்ல விடுபட்டிருக்கு. கதைய இன்னொரு தடவ பாருங்க.',
    'hi-IN': 'कुछ बदल गया है या छूट गया है। कहानी एक बार फिर देख लीजिए।',
    'en-IN': 'Something is missing or has changed. Please look at your story again.',
  },
  other_person: {
    'ta-IN': 'மத்தவங்க',
    'hi-IN': 'सामने वाले',
    'en-IN': 'The other person',
  },
  time_left: {
    'ta-IN': '{time} இருக்கு',
    'hi-IN': '{time} बाकी',
    'en-IN': '{time} left',
  },
  two_left: {
    'ta-IN': 'இன்னும் 2 நிமிஷம் இருக்கு',
    'hi-IN': '2 मिनट बाकी हैं',
    'en-IN': '2 minutes left',
  },
  live_start: {
    'ta-IN': 'வணக்கம் சொல்லுங்க. யார் வேணாலும் முதல்ல பேசலாம்.',
    'hi-IN': 'नमस्ते कहिए। कोई भी पहले बोल सकता है।',
    'en-IN': 'Say hello. Either of you can start.',
  },
  live_theirs: {
    'ta-IN': '{name} பேசுறாங்க',
    'hi-IN': '{name} बोल रहे हैं',
    'en-IN': '{name} is speaking',
  },
  live_coming: {
    'ta-IN': '{name} சொன்னது வந்துட்டு இருக்கு',
    'hi-IN': '{name} की बात आ रही है',
    'en-IN': 'What {name} said is on its way',
  },
  live_typing: {
    'ta-IN': '{name} டைப் பண்றாங்க',
    'hi-IN': '{name} लिख रहे हैं',
    'en-IN': '{name} is typing',
  },
  live_mine: {
    'ta-IN': 'நீங்க பேசுறீங்க',
    'hi-IN': 'आप बोल रहे हैं',
    'en-IN': 'You’re speaking',
  },
  live_sending: {
    'ta-IN': 'நீங்க சொன்னத சரிபாத்து அனுப்புறோம்',
    'hi-IN': 'आपकी बात जाँचकर भेज रहे हैं',
    'en-IN': 'Checking and sending what you said',
  },
  live_your_turn: {
    'ta-IN': 'இப்போ நீங்க பேசலாம்',
    'hi-IN': 'अब आपकी बारी',
    'en-IN': 'Your turn',
  },
  live_wait: {
    'ta-IN': '{name} இப்போ பதில் சொல்லலாம்',
    'hi-IN': 'अब {name} जवाब दे सकते हैं',
    'en-IN': '{name} can answer now',
  },
  live_away: {
    'ta-IN': '{name} இணைப்பு போயிடுச்சு. கொஞ்சம் காத்திருக்கோம்.',
    'hi-IN': '{name} का कनेक्शन टूट गया। थोड़ा रुक रहे हैं।',
    'en-IN': '{name} lost their connection. We’re waiting a little.',
  },
  live_connecting: {
    'ta-IN': 'இணைக்கிறோம்',
    'hi-IN': 'जोड़ रहे हैं',
    'en-IN': 'Connecting',
  },
  live_not_kept: {
    'ta-IN': 'இங்க பேசுறது எதுவும் பேசி முடிச்சதும் இருக்காது. முழுப் பேர், நம்பர், முகவரி சொல்ல வேண்டாம்.',
    'hi-IN': 'यहाँ कही कोई बात बाद में नहीं रखी जाती। पूरा नाम, नंबर या पता न बताएँ।',
    'en-IN': 'Nothing said here is kept afterwards. Please don’t share full names, numbers or addresses.',
  },
  invented: {
    'ta-IN': 'கற்பனை கதாபாத்திரம்',
    'hi-IN': 'काल्पनिक किरदार',
    'en-IN': 'Invented character',
  },
  their_voice: {
    'ta-IN': 'அவங்க குரல்',
    'hi-IN': 'उनकी आवाज़',
    'en-IN': 'Their voice',
  },
  hear_ta: {
    'ta-IN': 'தமிழ்ல கேளுங்க, கம்ப்யூட்டர் குரல்',
    'hi-IN': 'तमिल में सुनें, कंप्यूटर की आवाज़',
    'en-IN': 'Hear in Tamil, computer voice',
  },
  hear_hi: {
    'ta-IN': 'ஹிந்தியில கேளுங்க, கம்ப்யூட்டர் குரல்',
    'hi-IN': 'हिंदी में सुनें, कंप्यूटर की आवाज़',
    'en-IN': 'Hear in Hindi, computer voice',
  },
  hear_en: {
    'ta-IN': 'இங்கிலீஷ்ல கேளுங்க, கம்ப்யூட்டர் குரல்',
    'hi-IN': 'अंग्रेज़ी में सुनें, कंप्यूटर की आवाज़',
    'en-IN': 'Hear in English, computer voice',
  },
  hear_other: {
    'ta-IN': '{language} மொழியில கேளுங்க, கம்ப்யூட்டர் குரல்',
    'hi-IN': '{language} में सुनें, कंप्यूटर की आवाज़',
    'en-IN': 'Hear in {language}, computer voice',
  },
  your_words: {
    'ta-IN': 'உங்க வார்த்தைகள்',
    'hi-IN': 'आपके शब्द',
    'en-IN': 'Your words',
  },
  send: {
    'ta-IN': 'அனுப்பு',
    'hi-IN': 'भेजें',
    'en-IN': 'Send',
  },
  not_sent: {
    'ta-IN': 'இது இன்னும் போகல. உங்களுக்கு மட்டும் தான் தெரியும்.',
    'hi-IN': 'यह अभी भेजा नहीं गया। सिर्फ़ आपको दिख रहा है।',
    'en-IN': 'This hasn’t been sent. Only you can see it.',
  },
  say_otherwise: {
    'ta-IN': 'இல்லன்னா கீழ வேற மாதிரி சொல்லுங்க.',
    'hi-IN': 'या नीचे किसी और तरह से कहिए।',
    'en-IN': 'Or say it another way below.',
  },
  unsure_title: {
    'ta-IN': 'இத வேற மாதிரி சொல்லுங்க',
    'hi-IN': 'इसे किसी और तरह से कहिए',
    'en-IN': 'Please say this another way',
  },
  unsure_why: {
    'ta-IN': 'இது யாரையாவது காயப்படுத்துமான்னு எங்களுக்கு உறுதியா தெரியல.',
    'hi-IN': 'हमें पक्का नहीं पता कि इससे किसी को चोट पहुँचेगी या नहीं।',
    'en-IN': 'We can’t tell whether this could hurt someone.',
  },
  leave_talk: {
    'ta-IN': 'கிளம்புறேன்',
    'hi-IN': 'बातचीत छोड़ें',
    'en-IN': 'Leave',
  },
  report: {
    'ta-IN': 'புகார் சொல்ல',
    'hi-IN': 'शिकायत करें',
    'en-IN': 'Report',
  },
  report_title: {
    'ta-IN': 'என்ன ஆச்சு?',
    'hi-IN': 'क्या हुआ?',
    'en-IN': 'What went wrong?',
  },
  report_note: {
    'ta-IN': 'ஒண்ண தேர்ந்தெடுத்ததும் பேச்சு முடிஞ்சிடும். காரணம் மட்டும் எங்களுக்கு வரும், பேசினது வராது.',
    'hi-IN': 'चुनते ही बातचीत ख़त्म हो जाएगी। हमें सिर्फ़ कारण मिलेगा, आपकी बातें नहीं।',
    'en-IN': 'Choosing one ends the talk. We only get the reason, not what was said.',
  },
  report_note_after: {
    'ta-IN': 'காரணம் மட்டும் எங்களுக்கு வரும், பேசினது வராது.',
    'hi-IN': 'हमें सिर्फ़ कारण मिलेगा, आपकी बातें नहीं।',
    'en-IN': 'We only get the reason, not what was said.',
  },
  report_unkind: {
    'ta-IN': 'மோசமா பேசினாங்க',
    'hi-IN': 'बुरा बर्ताव किया',
    'en-IN': 'They were unkind',
  },
  report_unsafe: {
    'ta-IN': 'எனக்கு பாதுகாப்பா தோணல',
    'hi-IN': 'मुझे असुरक्षित लगा',
    'en-IN': 'I felt unsafe',
  },
  report_personal: {
    'ta-IN': 'தனிப்பட்ட விவரம் கேட்டாங்க',
    'hi-IN': 'निजी जानकारी माँगी',
    'en-IN': 'They asked for private details',
  },
  report_other: {
    'ta-IN': 'வேற காரணம்',
    'hi-IN': 'कोई और कारण',
    'en-IN': 'Something else',
  },
  live_help_note: {
    'ta-IN': 'இந்த பேச்சுல யாரோ ஆபத்துல இருக்குற மாதிரி இருந்துச்சு. அந்த வார்த்தைகள் மத்தவங்களுக்கு போகல.',
    'hi-IN': 'इस बातचीत में लगा कि कोई ख़तरे में हो सकता है। वे शब्द आगे नहीं भेजे गए।',
    'en-IN': 'Something in this talk sounded like someone may be in danger. Those words weren’t passed on.',
  },
  back_to_talk: {
    'ta-IN': 'பேச்சுக்கு திரும்பலாம்',
    'hi-IN': 'बातचीत पर लौटें',
    'en-IN': 'Back to the talk',
  },
  end_left: {
    'ta-IN': 'பேச்சு முடிஞ்சிடுச்சு',
    'hi-IN': 'बातचीत ख़त्म हो गई',
    'en-IN': 'The talk has ended',
  },
  end_time: {
    'ta-IN': 'உங்க 10 நிமிஷம் முடிஞ்சிடுச்சு. ஒருத்தருக்கொருத்தர் துணையா இருந்ததுக்கு நன்றி.',
    'hi-IN': 'आपके 10 मिनट पूरे हुए। एक-दूसरे का साथ देने के लिए शुक्रिया।',
    'en-IN': 'Your 10 minutes are up. Thank you for being there for each other.',
  },
  end_hate: {
    'ta-IN': 'பேச்சு நிறுத்தப்பட்டுச்சு',
    'hi-IN': 'बातचीत रोक दी गई',
    'en-IN': 'The talk was stopped',
  },
  end_hate_note: {
    'ta-IN': 'ரெண்டு தடவ, யாரையோ தாக்குற மாதிரியோ மிரட்டுற மாதிரியோ இருந்துச்சு.',
    'hi-IN': 'दो बार किसी पर हमला या धमकी जैसी बात लगी।',
    'en-IN': 'Twice, something seemed to attack or threaten someone.',
  },
  end_lost: {
    'ta-IN': 'இணைப்பு போயிடுச்சு',
    'hi-IN': 'कनेक्शन टूट गया',
    'en-IN': 'The connection was lost',
  },
  end_over: {
    'ta-IN': 'இந்த பேச்சு இப்போ இல்ல',
    'hi-IN': 'यह बातचीत अब खुली नहीं है',
    'en-IN': 'This talk is no longer open',
  },
  end_moved: {
    'ta-IN': 'இந்த பேச்சு வேற பக்கத்துல திறந்திருக்கு',
    'hi-IN': 'यह बातचीत दूसरी विंडो में खुली है',
    'en-IN': 'This talk is open in another window',
  },
  end_note: {
    'ta-IN': 'பேசினது எதுவும் வெச்சுக்கல.',
    'hi-IN': 'कही गई कोई बात रखी नहीं गई।',
    'en-IN': 'Nothing that was said has been kept.',
  },
  end_reported: {
    'ta-IN': 'சொன்னதுக்கு நன்றி. பேச்சு முடிஞ்சிடுச்சு.',
    'hi-IN': 'बताने के लिए धन्यवाद। बातचीत ख़त्म हो गई।',
    'en-IN': 'Thank you for telling us. The talk has ended.',
  },
  back_to_my_story: {
    'ta-IN': 'என் கதைக்கு திரும்பலாம்',
    'hi-IN': 'मेरी कहानी पर लौटें',
    'en-IN': 'Back to my story',
  },
  available_now: {
    'ta-IN': '{name} இப்போ பேச இருக்காங்க',
    'hi-IN': '{name} अभी बात कर सकते हैं',
    'en-IN': '{name} is free to talk now',
  },
  available_more: {
    'ta-IN': 'ஒவ்வொருத்தரும் அவங்க மொழியிலயே, மாறி மாறி பேசலாம்.',
    'hi-IN': 'दोनों अपनी-अपनी भाषा में, बारी-बारी से बात कर सकते हैं।',
    'en-IN': 'You take turns, each in your own language.',
  },
  talk_to: {
    'ta-IN': '{name} கிட்ட பேசுங்க',
    'hi-IN': '{name} से बात करें',
    'en-IN': 'Talk to {name}',
  },
  meet_turns: {
    'ta-IN': 'மாறி மாறி பேசுவீங்க, 10 நிமிஷம் வரைக்கும்.',
    'hi-IN': 'बारी-बारी से बात होगी, 10 मिनट तक।',
    'en-IN': 'You take turns, for up to 10 minutes.',
  },
  meet_checked: {
    'ta-IN': 'ஒவ்வொரு தடவையும் சரிபாத்து, மொழிபெயர்த்து அனுப்புவோம். இத Sarvam-ங்குற கம்பெனியோட AI பண்ணுது.',
    'hi-IN': 'हर बार जाँचकर और अनुवाद करके भेजते हैं। यह Sarvam कंपनी का AI करता है।',
    'en-IN': 'Each turn is checked and translated before it’s sent. AI from a company called Sarvam does this.',
  },
  ask_to_talk: {
    'ta-IN': 'பேசலாமான்னு கேளுங்க',
    'hi-IN': 'बात करने के लिए पूछें',
    'en-IN': 'Ask to talk',
  },
  asking_them: {
    'ta-IN': '{name} கிட்ட கேட்டுட்டு இருக்கோம்',
    'hi-IN': '{name} से पूछ रहे हैं',
    'en-IN': 'Asking {name}',
  },
  asking_left: {
    'ta-IN': 'பதில் சொல்ல {count} நொடி இருக்கு. இந்த பக்கத்த மூடாதீங்க.',
    'hi-IN': 'जवाब के लिए {count} सेकंड हैं। यह पेज खुला रखिए।',
    'en-IN': 'They have {count} seconds to answer. Keep this page open.',
  },
  stop_asking: {
    'ta-IN': 'வேண்டாம்',
    'hi-IN': 'रहने दें',
    'en-IN': 'Stop asking',
  },
  declined: {
    'ta-IN': '{name} இப்போ பேச முடியல. அவங்க கதைய கேக்கலாம்.',
    'hi-IN': '{name} अभी बात नहीं कर पा रहे। उनकी कहानी आप सुन सकते हैं।',
    'en-IN': '{name} can’t talk right now. You can still listen to their story.',
  },
  try_both: {
    'ta-IN': 'நேரடிப் பேச்சு எப்படி இருக்கும்னு பாருங்க',
    'hi-IN': 'देखिए लाइव बातचीत कैसी होती है',
    'en-IN': 'See how a live talk works',
  },
  live_title: {
    'ta-IN': 'நேரடியா பேசுங்க',
    'hi-IN': 'लाइव बात करें',
    'en-IN': 'Talk live',
  },
  live_note: {
    'ta-IN': 'உங்க கதைய கேட்ட ஒருத்தர் உங்ககிட்ட பேச கேக்கலாம். மாறி மாறி, 10 நிமிஷம் வரைக்கும். பேசினது எதுவும் வெச்சுக்க மாட்டோம்.',
    'hi-IN': 'आपकी कहानी सुनने वाला कोई आपसे बात करना चाह सकता है। बारी-बारी से, 10 मिनट तक। कही गई कोई बात रखी नहीं जाती।',
    'en-IN': 'Someone who heard your story can ask to talk with you. You take turns, for up to 10 minutes, and nothing said is kept.',
  },
  live_on: {
    'ta-IN': 'இப்போ பேச தயார்',
    'hi-IN': 'अभी बात कर सकते हैं',
    'en-IN': 'I’m free to talk now',
  },
  live_off: {
    'ta-IN': 'இப்போ வேண்டாம்',
    'hi-IN': 'अब नहीं',
    'en-IN': 'Stop',
  },
  live_open: {
    'ta-IN': 'நீங்க இருக்கீங்கன்னு தெரியும். இந்த பக்கத்த திறந்தே வைங்க. ஒரு மணி நேரத்துல தானா நின்னுடும்.',
    'hi-IN': 'लोगों को दिख रहा है कि आप बात कर सकते हैं। यह पेज खुला रखिए। एक घंटे में यह अपने-आप बंद हो जाएगा।',
    'en-IN': 'People can see you’re free. Keep this page open. It switches off by itself after an hour.',
  },
  live_closed: {
    'ta-IN': 'இப்போ நீங்க இருக்கீங்கன்னு காட்டல.',
    'hi-IN': 'अब लोगों को नहीं दिख रहा कि आप बात कर सकते हैं।',
    'en-IN': 'You’re no longer shown as free to talk.',
  },
  wants_ta: {
    'ta-IN': 'தமிழ் பேசுற ஒருத்தர் உங்ககிட்ட பேச விரும்புறாங்க',
    'hi-IN': 'तमिल बोलने वाला कोई आपसे बात करना चाहता है',
    'en-IN': 'Someone who speaks Tamil would like to talk',
  },
  wants_hi: {
    'ta-IN': 'ஹிந்தி பேசுற ஒருத்தர் உங்ககிட்ட பேச விரும்புறாங்க',
    'hi-IN': 'हिंदी बोलने वाला कोई आपसे बात करना चाहता है',
    'en-IN': 'Someone who speaks Hindi would like to talk',
  },
  wants_en: {
    'ta-IN': 'இங்கிலீஷ் பேசுற ஒருத்தர் உங்ககிட்ட பேச விரும்புறாங்க',
    'hi-IN': 'अंग्रेज़ी बोलने वाला कोई आपसे बात करना चाहता है',
    'en-IN': 'Someone who speaks English would like to talk',
  },
  wants_other: {
    'ta-IN': '{language} பேசுற ஒருத்தர் உங்ககிட்ட பேச விரும்புறாங்க',
    'hi-IN': '{language} बोलने वाला कोई आपसे बात करना चाहता है',
    'en-IN': 'Someone who speaks {language} would like to talk',
  },
  wants_left: {
    'ta-IN': 'பதில் சொல்ல {count} நொடி இருக்கு',
    'hi-IN': 'जवाब के लिए {count} सेकंड हैं',
    'en-IN': '{count} seconds to answer',
  },
  talk_now: {
    'ta-IN': 'பேசலாம்',
    'hi-IN': 'बात करें',
    'en-IN': 'Talk now',
  },
  not_now: {
    'ta-IN': 'இப்போ முடியாது',
    'hi-IN': 'अभी नहीं',
    'en-IN': 'Not now',
  },
  wants_gone: {
    'ta-IN': 'அவங்க கேக்குறத நிறுத்திட்டாங்க.',
    'hi-IN': 'उन्होंने पूछना बंद कर दिया।',
    'en-IN': 'They’ve stopped asking.',
  },
  both_title: {
    'ta-IN': 'ரெண்டு பேராவும் பேசிப் பாருங்க',
    'hi-IN': 'दोनों तरफ़ से बात करके देखिए',
    'en-IN': 'Try both sides of a talk',
  },
  both_lead: {
    'ta-IN': 'ரெண்டு பேருக்காகவும் நீங்களே பேசுங்க, இல்ல டைப் பண்ணுங்க. ஒவ்வொருத்தருக்கும் அது அவங்க மொழியில போகும். ராஹி ஒரு கற்பனை கதாபாத்திரம்.',
    'hi-IN': 'दोनों की तरफ़ से आप ही बोलिए या लिखिए। हर बात सामने वाले को उसकी भाषा में मिलेगी। राही एक काल्पनिक किरदार है।',
    'en-IN': 'Speak or type for both people. Each one gets it in their own language. Raahi is an invented character.',
  },
  both_you: {
    'ta-IN': 'நீங்க பேசுற மொழி',
    'hi-IN': 'आपकी भाषा',
    'en-IN': 'You speak',
  },
  both_raahi: {
    'ta-IN': 'ராஹி பேசுற மொழி',
    'hi-IN': 'राही की भाषा',
    'en-IN': 'Raahi speaks',
  },
  both_start: {
    'ta-IN': 'ஆரம்பிக்கலாம்',
    'hi-IN': 'शुरू करें',
    'en-IN': 'Start',
  },
  your_side: {
    'ta-IN': 'உங்க பக்கம்',
    'hi-IN': 'आपकी तरफ़',
    'en-IN': 'Your side',
  },
  raahi_side: {
    'ta-IN': 'ராஹி பக்கம்',
    'hi-IN': 'राही की तरफ़',
    'en-IN': 'Raahi’s side',
  },
  new_there: {
    'ta-IN': '{side}, புதுசா வந்திருக்கு',
    'hi-IN': '{side}, नया आया है',
    'en-IN': '{side}, something new',
  },
  both_again: {
    'ta-IN': 'புதுசா ஆரம்பிக்கலாம்',
    'hi-IN': 'नई बातचीत शुरू करें',
    'en-IN': 'Start a new one',
  },
  error_hate: {
    'ta-IN': 'இது போகல. யாரையோ தாக்குற மாதிரியோ மிரட்டுற மாதிரியோ இருக்கு. மறுபடி நடந்தா பேச்சு முடிஞ்சிடும்.',
    'hi-IN': 'यह नहीं भेजा गया। इसमें किसी पर हमला या धमकी लगती है। दोबारा हुआ तो बातचीत ख़त्म हो जाएगी।',
    'en-IN': 'This wasn’t sent. It seems to attack or threaten someone. If it happens again, the talk ends.',
  },
  error_their_turn: {
    'ta-IN': 'அவங்க முதல்ல ஆரம்பிச்சுட்டாங்க. அவங்க முடிச்சதும் அனுப்புங்க.',
    'hi-IN': 'उन्होंने पहले शुरू कर दिया। उनके बाद भेजिए।',
    'en-IN': 'They started first. Please send yours when they’ve finished.',
  },
  error_not_available: {
    'ta-IN': 'அவங்க இப்போ பேச முடியல.',
    'hi-IN': 'वे अभी बात नहीं कर पा रहे।',
    'en-IN': 'They can’t talk right now.',
  },
  error_over: {
    'ta-IN': 'இந்த பேச்சு முடிஞ்சிடுச்சு.',
    'hi-IN': 'यह बातचीत ख़त्म हो चुकी है।',
    'en-IN': 'This talk has ended.',
  },
  unanswered_send: {
    'ta-IN': 'நாங்க எப்பவும் பதில கற்பனை பண்ண மாட்டோம். ஆனா உங்க கேள்விய {name}-க்கு அனுப்பலாம்.',
    'hi-IN': 'नानुम कभी अपनी तरफ़ से जवाब नहीं बनाता। पर आप अपना सवाल {name} को भेज सकते हैं।',
    'en-IN': 'Naanum never makes up an answer. But you can send your question to {name}.',
  },
  send_note: {
    'ta-IN': 'உங்க கேள்வி மட்டும் தான் போகும், நீங்க யாருன்னு போகாது. பதில் வந்தா, இதே பிரவுசர்ல இங்க கேக்கலாம்.',
    'hi-IN': 'सिर्फ़ आपका सवाल जाएगा, आप कौन हैं यह नहीं। जवाब आने पर इसी ब्राउज़र में यहीं सुन पाएँगे।',
    'en-IN': 'Only your question is sent, not who you are. If there’s a reply, you’ll find it here in this same browser.',
  },
  send_question: {
    'ta-IN': '{name}-க்கு அனுப்புங்க',
    'hi-IN': '{name} को भेजें',
    'en-IN': 'Send to {name}',
  },
  question_sent: {
    'ta-IN': 'உங்க கேள்வி {name}-க்கு போயிடுச்சு. பதில் வந்தா, முதல் பக்கத்துல காட்டுவோம்.',
    'hi-IN': 'आपका सवाल {name} तक पहुँच गया है। जवाब आने पर पहले पन्ने पर दिखेगा।',
    'en-IN': 'Your question is with {name} now. If they reply, you’ll see it on the first page.',
  },
  question_reword: {
    'ta-IN': 'கொஞ்சம் வேற மாதிரி கேளுங்க. யாரையும் புண்படுத்துற வார்த்தை, பேரு, நம்பர், இடம் எதுவும் வேண்டாம்.',
    'hi-IN': 'इसे थोड़ा और नरमी से पूछिए। चुभने वाले शब्द, नाम, नंबर या जगह न लिखें।',
    'en-IN': 'Please ask it another way. Leave out words that could hurt, and any names, numbers or places.',
  },
  question_refused: {
    'ta-IN': 'இத அனுப்ப முடியாது. இது மத்தவங்கள புண்படுத்தலாம்.',
    'hi-IN': 'यह नहीं भेजा जा सकता। इससे लोगों को चोट पहुँच सकती है।',
    'en-IN': 'This can’t be sent, because it could hurt people.',
  },
  question_full: {
    'ta-IN': '{name}-கிட்ட இப்போ நிறைய கேள்விகள் இருக்கு. இன்னொரு நாள் கேளுங்க.',
    'hi-IN': '{name} के पास अभी काफ़ी सवाल हैं। किसी और दिन पूछिए।',
    'en-IN': '{name} has plenty of questions right now. Please try again another day.',
  },
  reply_ready: {
    'ta-IN': '{name} உங்க கேள்விக்கு பதில் சொல்லிருக்காங்க. கேளுங்க',
    'hi-IN': '{name} ने आपके सवाल का जवाब दिया है। सुनिए',
    'en-IN': '{name} answered your question. Listen',
  },
  other_voice: {
    'ta-IN': 'என் குரலுக்கு பதிலா கம்ப்யூட்டர் குரல் படிக்கட்டும். (கட்டாயம் இல்ல)',
    'hi-IN': 'मेरी आवाज़ की जगह कंप्यूटर की आवाज़ मेरे शब्द पढ़े। (ज़रूरी नहीं)',
    'en-IN': 'Let a computer voice read my words instead of mine. (Optional)',
  },
  know_other_voice: {
    'ta-IN': 'கேக்குறவங்களுக்கு உங்க குரல் கேக்காது. உங்க வார்த்தைகள கம்ப்யூட்டர் குரல் படிக்கும். உங்க பதிவ நாங்க வெச்சுக்க மாட்டோம்.',
    'hi-IN': 'सुनने वालों को आपकी आवाज़ नहीं सुनाई देगी। कंप्यूटर की आवाज़ आपके शब्द पढ़ेगी, और हम आपकी रिकॉर्डिंग नहीं रखते।',
    'en-IN': 'Listeners won’t hear your voice. A computer voice reads your words, and we don’t keep your recording.',
  },
  asked_title: {
    'ta-IN': 'உங்க பதிலுக்காக காத்திருக்காங்க',
    'hi-IN': 'लोग आपसे सुनना चाहते हैं',
    'en-IN': 'People would love to hear from you',
  },
  asked_by: {
    'ta-IN': 'உங்க கதைய கேட்ட ஒருத்தர் கேக்குறாங்க',
    'hi-IN': 'आपकी कहानी सुनने वाले किसी ने पूछा है',
    'en-IN': 'Someone who heard your story asks',
  },
  asked_original: {
    'ta-IN': 'அவங்க எழுதின மாதிரியே பாக்க',
    'hi-IN': 'जैसा उन्होंने लिखा, वैसा देखें',
    'en-IN': 'See it as they asked it',
  },
  reply_public: {
    'ta-IN': 'உங்க பதில் உங்க கதையோட சேரும். எல்லாரும் கேக்கலாம்.',
    'hi-IN': 'आपका जवाब आपकी कहानी में जुड़ेगा, और सब उसे सुन पाएँगे।',
    'en-IN': 'Your reply becomes part of your story, so everyone can hear it.',
  },
  reply_now: {
    'ta-IN': 'பதில் சொல்லுங்க',
    'hi-IN': 'जवाब दें',
    'en-IN': 'Reply',
  },
  reply_hear: {
    'ta-IN': 'உங்க பதில பாருங்க',
    'hi-IN': 'अपना जवाब देखें',
    'en-IN': 'See your reply',
  },
  reply_share: {
    'ta-IN': 'இந்த பதில பகிருங்க',
    'hi-IN': 'यह जवाब साझा करें',
    'en-IN': 'Share this reply',
  },
  reply_shared: {
    'ta-IN': 'நன்றி. ஒருத்தர் சரிபாத்ததும் உங்க பதில் வெளிய வரும்.',
    'hi-IN': 'शुक्रिया। जाँच के बाद आपका जवाब सबको सुनाई देगा।',
    'en-IN': 'Thank you. Your reply goes out once someone has checked it.',
  },
  reply_unshared: {
    'ta-IN': 'இந்த பதில நீங்க இன்னும் பகிரல.',
    'hi-IN': 'यह जवाब आपने अभी साझा नहीं किया है।',
    'en-IN': 'You haven’t shared this reply yet.',
  },
  reply_returned: {
    'ta-IN': 'போன பதில பகிர முடியல. இன்னொரு தடவ சொல்ல முடியுமா?',
    'hi-IN': 'पिछला जवाब साझा नहीं हो पाया। क्या आप एक बार और बता सकते हैं?',
    'en-IN': 'The last reply couldn’t be shared. Could you record it once more?',
  },
  leave_question: {
    'ta-IN': 'இந்த கேள்விய விட்டுடலாம்',
    'hi-IN': 'यह सवाल रहने दें',
    'en-IN': 'Leave this question',
  },
  leave_sure: {
    'ta-IN': 'இந்த கேள்வியும் உங்க பதிலும் நீக்கப்படும். விட்டுடலாமா?',
    'hi-IN': 'यह सवाल और आपका जवाब हट जाएँगे। रहने दें?',
    'en-IN': 'This question and your reply to it will be removed. Leave it?',
  },
  to_my_story: {
    'ta-IN': 'என் கதைக்கு திரும்ப',
    'hi-IN': 'मेरी कहानी पर वापस',
    'en-IN': 'Back to my story',
  },
  answer_today: {
    'ta-IN': 'உங்க குரல்ல சொல்லுங்க',
    'hi-IN': 'अपनी आवाज़ में बताइए',
    'en-IN': 'Say it in your voice',
  },
  feed_empty: {
    'ta-IN': 'இதுக்கு இன்னும் யாரும் பேசல. உங்க குரல் முதல் குரலா இருக்கட்டும்.',
    'hi-IN': 'इस पर अभी कोई नहीं बोला। पहली आवाज़ आपकी हो सकती है।',
    'en-IN': 'Nobody has answered this yet. Yours can be the first voice.',
  },
  first_listener: {
    'ta-IN': 'முதல்ல கேக்குறது நீங்க தான்',
    'hi-IN': 'सबसे पहले आप सुनिए',
    'en-IN': 'Be the first to listen',
  },
  heard_by: {
    'ta-IN': '{count} பேர் கேட்டாங்க',
    'hi-IN': 'सुनने वाले: {count}',
    'en-IN': '{count} listened',
  },
  naanum_by: {
    'ta-IN': '{count} பேர் நானும்னு சொன்னாங்க',
    'hi-IN': '“मैं भी” कहने वाले: {count}',
    'en-IN': '{count} said Naanum',
  },
  passed_by: {
    'ta-IN': '{count} பேர் ரீபோஸ்ட் பண்ணாங்க',
    'hi-IN': 'रीपोस्ट करने वाले: {count}',
    'en-IN': '{count} reposted',
  },
  heard_languages: {
    'ta-IN': '{count} மொழியில கேட்டாங்க',
    'hi-IN': '{count} भाषाओं में सुना गया',
    'en-IN': 'Languages it was heard in: {count}',
  },
  say_naanum: {
    'ta-IN': 'நானும்!',
    'hi-IN': 'मैं भी!',
    'en-IN': 'Naanum, me too',
  },
  save: {
    'ta-IN': 'சேமிக்க',
    'hi-IN': 'सहेजें',
    'en-IN': 'Save',
  },
  saved: {
    'ta-IN': 'சேமிச்சாச்சு',
    'hi-IN': 'सहेजा गया',
    'en-IN': 'Saved',
  },
  repost: {
    'ta-IN': 'ரீபோஸ்ட்',
    'hi-IN': 'रीपोस्ट',
    'en-IN': 'Repost',
  },
  reposted: {
    'ta-IN': 'ரீபோஸ்ட் ஆச்சு',
    'hi-IN': 'रीपोस्ट हुआ',
    'en-IN': 'Reposted',
  },
  send_on: {
    'ta-IN': 'அனுப்ப',
    'hi-IN': 'भेजें',
    'en-IN': 'Send',
  },
  link_ready: {
    'ta-IN': 'லிங்க் காப்பி ஆயிடுச்சு',
    'hi-IN': 'लिंक कॉपी हो गया',
    'en-IN': 'Link copied',
  },
  answer_too: {
    'ta-IN': 'இதே கேள்விக்கு நீங்களும் பேசுங்க',
    'hi-IN': 'इसी सवाल पर आप भी बोलिए',
    'en-IN': 'Answer this question too',
  },
  timeline: {
    'ta-IN': 'என் டைம்லைன்',
    'hi-IN': 'मेरी टाइमलाइन',
    'en-IN': 'My timeline',
  },
  timeline_mine: {
    'ta-IN': 'என் குரல்கள்',
    'hi-IN': 'मेरी आवाज़ें',
    'en-IN': 'My voices',
  },
  timeline_saved: {
    'ta-IN': 'நான் சேமிச்சது',
    'hi-IN': 'मेरी सहेजी हुई',
    'en-IN': 'Saved',
  },
  timeline_saved_note: {
    'ta-IN': 'இது உங்களுக்கு மட்டும் தான் தெரியும்.',
    'hi-IN': 'यह सिर्फ़ आपको दिखता है।',
    'en-IN': 'Only you can see these.',
  },
  timeline_reposted: {
    'ta-IN': 'நான் ரீபோஸ்ட் பண்ணது',
    'hi-IN': 'मेरे रीपोस्ट',
    'en-IN': 'Reposted',
  },
  timeline_send: {
    'ta-IN': 'என் ரீபோஸ்ட்கள அனுப்புங்க',
    'hi-IN': 'मेरे रीपोस्ट भेजिए',
    'en-IN': 'Send my reposts to someone',
  },
  timeline_send_note: {
    'ta-IN': 'லிங்க் வெச்சிருக்கிற யாரும் உங்க ரீபோஸ்ட்கள பாக்கலாம். நீங்க யாருன்னு அதுல இருக்காது.',
    'hi-IN': 'जिसके पास लिंक है वह आपके रीपोस्ट देख सकता है। उसमें यह नहीं लिखा होता कि आप कौन हैं।',
    'en-IN': 'Anyone with the link can see your reposts. It doesn’t say who you are.',
  },
  timeline_empty: {
    'ta-IN': 'மனசுக்கு பிடிச்ச குரல சேமிங்க, இல்ல ரீபோஸ்ட் பண்ணுங்க. அது இங்க வந்து சேரும்.',
    'hi-IN': 'जो आवाज़ दिल को छू जाए, उसे सहेजिए या रीपोस्ट कीजिए। वह यहाँ मिलेगी।',
    'en-IN': 'Save or repost a voice you love, and it will be waiting here.',
  },
  timeline_theirs: {
    'ta-IN': 'இந்த குரல்கள் உங்களுக்காக',
    'hi-IN': 'ये आवाज़ें आपके लिए',
    'en-IN': 'These voices were sent to you',
  },
  timeline_theirs_note: {
    'ta-IN': 'ஒருத்தர் இத உங்களுக்காக ரீபோஸ்ட் பண்ணிருக்காங்க.',
    'hi-IN': 'किसी ने इन्हें आपके लिए रीपोस्ट किया है।',
    'en-IN': 'Someone reposted them and shared the link.',
  },
  timeline_theirs_empty: {
    'ta-IN': 'இப்போ இங்க எந்த குரலும் இல்ல.',
    'hi-IN': 'अभी यहाँ कोई आवाज़ नहीं है।',
    'en-IN': 'There are no voices here right now.',
  },
  alike_title: {
    'ta-IN': 'இவங்களும் பேசிருக்காங்க',
    'hi-IN': 'इन्होंने भी कुछ कहा है',
    'en-IN': 'Hear these people too',
  },
  keep_here: {
    'ta-IN': 'இந்த போன்ல என் டைம்லைன்ல வெச்சுக்கோங்க',
    'hi-IN': 'इस फ़ोन पर मेरी टाइमलाइन में रखें',
    'en-IN': 'Keep it in my timeline on this phone',
  },
  keep_here_note: {
    'ta-IN': 'இந்த போன பயன்படுத்துற யாரும் இத திறக்கலாம், நீக்கலாம்.',
    'hi-IN': 'इस फ़ोन का इस्तेमाल करने वाला कोई भी इसे खोल या हटा सकता है।',
    'en-IN': 'Anyone who uses this phone can then open it and remove it.',
  },
  kept_here: {
    'ta-IN': 'உங்க டைம்லைன்ல இருக்கு',
    'hi-IN': 'आपकी टाइमलाइन में है',
    'en-IN': 'It’s in your timeline',
  },
  forget_here: {
    'ta-IN': 'இந்த போன்ல இருந்து எடுத்துடுங்க',
    'hi-IN': 'इस फ़ोन से हटा दें',
    'en-IN': 'Take it off this phone',
  },
  q_unstuck: {
    'ta-IN': 'இந்த வாரம் சிக்கின இடத்துல இருந்து எது உங்கள நகர்த்துச்சு?',
    'hi-IN': 'इस हफ़्ते अटके हुए थे, तो किस चीज़ ने आगे बढ़ाया?',
    'en-IN': 'What got you unstuck this week?',
  },
  q_first_job: {
    'ta-IN': 'உங்க முதல் வேலை என்ன கத்துக் குடுத்துச்சு?',
    'hi-IN': 'आपकी पहली नौकरी ने क्या सिखाया?',
    'en-IN': 'What did your first job teach you?',
  },
  q_new_place: {
    'ta-IN': 'புது ஊர்ல சொந்த ஊர் மாதிரி உணர எது உதவுச்சு?',
    'hi-IN': 'नई जगह में अपनापन महसूस करने में किसने मदद की?',
    'en-IN': 'What helped you feel at home in a new place?',
  },
  q_kindness: {
    'ta-IN': 'உங்களுக்கு தேவைப்பட்டப்போ யார் அன்பா இருந்தாங்க?',
    'hi-IN': 'ज़रूरत के वक़्त आपके साथ कौन अच्छे से पेश आया?',
    'en-IN': 'Who was kind to you when you needed it?',
  },
  q_money: {
    'ta-IN': 'பணத்த பத்தி நீங்க கத்துக்கிட்ட நல்ல விஷயம் என்ன?',
    'hi-IN': 'पैसों के बारे में आपने सबसे अच्छी बात क्या सीखी?',
    'en-IN': 'What is the best thing you have learned about money?',
  },
  q_studies: {
    'ta-IN': 'படிப்புல கஷ்டமான நேரத்த தாண்ட எது உதவுச்சு?',
    'hi-IN': 'पढ़ाई के मुश्किल समय में किस चीज़ ने साथ दिया?',
    'en-IN': 'What helped you through a hard time in your studies?',
  },
  q_change: {
    'ta-IN': 'உங்கள சுத்தி எத மாத்த ஆசப்படுறீங்க?',
    'hi-IN': 'अपने आसपास आप क्या बदलना चाहेंगे?',
    'en-IN': 'What would you like to change around you?',
  },
  q_proud: {
    'ta-IN': 'மனசுக்குள்ள எத நினைச்சு பெருமைப்படுறீங்க?',
    'hi-IN': 'मन ही मन आपको किस बात पर गर्व है?',
    'en-IN': 'What are you quietly proud of?',
  },
  topics: {
    'ta-IN': 'தலைப்புகள்',
    'hi-IN': 'विषय',
    'en-IN': 'Topics',
  },
  your_turn: {
    'ta-IN': 'இப்ப உங்க முறை',
    'hi-IN': 'अब आपकी बारी',
    'en-IN': 'Your turn',
  },
  feed_note: {
    'ta-IN': 'ஒவ்வொரு குரலும் ஒருத்தரோட அனுபவம். இது ஆலோசனை இல்ல.',
    'hi-IN': 'हर आवाज़ एक इंसान का अनुभव है, सलाह नहीं।',
    'en-IN': 'Each voice is one person’s experience, not advice.',
  },
  naanum_word: {
    'ta-IN': 'நானும்',
    'hi-IN': 'मैं भी',
    'en-IN': 'Naanum',
  },
  side_kind: {
    'ta-IN': 'அன்பான ஃபில்டர்',
    'hi-IN': 'नरम फ़िल्टर',
    'en-IN': 'Kind Filter',
  },
  side_kind_more: {
    'ta-IN': 'மத்தவங்கள காயப்படுத்துற வார்த்தைய பீப் பண்ணும், இல்ல மென்மையா மாத்தும். எப்படின்னு நீங்க முடிவு பண்ணுங்க.',
    'hi-IN': 'दूसरों को चोट पहुँचाने वाले शब्द पर बीप लगता है, या वह नरम हो जाता है। कैसे, यह आप चुनते हैं।',
    'en-IN': 'Words that hurt others are beeped or made gentler. You choose how.',
  },
  side_read: {
    'ta-IN': 'எல்லாருக்கும் புரியும்',
    'hi-IN': 'सब समझते हैं',
    'en-IN': 'Everyone understands',
  },
  side_read_more: {
    'ta-IN': 'Sarvam மொழிபெயர்க்குது. ஒவ்வொருத்தரும் அவங்க மொழியில படிக்கலாம்.',
    'hi-IN': 'Sarvam अनुवाद करता है। हर कोई अपनी भाषा में पढ़ता है।',
    'en-IN': 'Sarvam translates it, so people read you in their own language.',
  },
  side_talk: {
    'ta-IN': 'நேரடியா பேசுங்க',
    'hi-IN': 'सीधे बात कीजिए',
    'en-IN': 'Talk live',
  },
  side_talk_more: {
    'ta-IN': 'நீங்க கேட்ட குரலுக்கு சொந்தக்காரர் கூட நேரடியா பேசுங்க. ரெண்டு பேரும் அவங்கவங்க மொழியில பேசலாம்.',
    'hi-IN': 'जिसकी आवाज़ आपने सुनी, उससे सीधे बात कीजिए। दोनों अपनी-अपनी भाषा में।',
    'en-IN': 'Talk one-to-one with someone whose voice you heard, each in your own language.',
  },
  side_yes: {
    'ta-IN': 'உங்க சம்மதம் தான் முதல்ல',
    'hi-IN': 'पहले आपकी हाँ',
    'en-IN': 'Your yes comes first',
  },
  side_yes_more: {
    'ta-IN': 'நீங்க சரின்னு சொல்லாம எதுவும் வெளிய போகாது. ஒவ்வொரு குரலையும் ஒருத்தர் கேட்ட பிறகு தான் வெளியிடுவோம்.',
    'hi-IN': 'आपकी हाँ के बिना कुछ बाहर नहीं जाता। हर आवाज़ को कोई इंसान सुनता है, तभी वह सबको मिलती है।',
    'en-IN': 'Nothing goes out without it. A person also listens to every voice before others can.',
  },
  flow_title: {
    'ta-IN': 'உங்க குரல் போற வழி',
    'hi-IN': 'आपकी आवाज़ का रास्ता',
    'en-IN': 'Where your voice goes',
  },
  flow_example: {
    'ta-IN': 'உதாரணம்',
    'hi-IN': 'उदाहरण',
    'en-IN': 'Example',
  },
  flow_live: {
    'ta-IN': 'உங்க குரல், இப்போ',
    'hi-IN': 'आपकी आवाज़, अभी',
    'en-IN': 'Your voice, right now',
  },
  flow_hint: {
    'ta-IN': 'ஃபோன்ல பேசுங்க. உங்க குரல் போற வழிய இங்க பாக்கலாம்.',
    'hi-IN': 'फ़ोन पर बोलिए, और अपनी आवाज़ का रास्ता यहाँ देखिए।',
    'en-IN': 'Speak on the phone, and watch your own voice here.',
  },
  flow_beep: {
    'ta-IN': 'பீப்',
    'hi-IN': 'बीप',
    'en-IN': 'beep',
  },
  step_speak: {
    'ta-IN': 'நீங்க பேசுறீங்க',
    'hi-IN': 'आप बोलते हैं',
    'en-IN': 'You speak',
  },
  step_type: {
    'ta-IN': 'நீங்க எழுதுனீங்க',
    'hi-IN': 'आपने लिखा',
    'en-IN': 'You type',
  },
  step_held: {
    'ta-IN': 'உங்க ஃபோன்லயே இருக்கு',
    'hi-IN': 'अभी आपके फ़ोन पर ही है',
    'en-IN': 'Still only on your phone',
  },
  step_send: {
    'ta-IN': 'Naanum-க்கு போகுது',
    'hi-IN': 'Naanum तक पहुँचना',
    'en-IN': 'Reaching Naanum',
  },
  step_writing: {
    'ta-IN': 'எழுத்தா மாத்துறோம்',
    'hi-IN': 'शब्दों में लिखना',
    'en-IN': 'Writing down your words',
  },
  step_safety: {
    'ta-IN': 'நீங்க பாதுகாப்பா இருக்கீங்களான்னு பாக்குறோம்',
    'hi-IN': 'देखना कि आप सुरक्षित हैं',
    'en-IN': 'Checking that you’re safe',
  },
  step_kindness: {
    'ta-IN': 'அன்பான ஃபில்டர்',
    'hi-IN': 'नरम फ़िल्टर',
    'en-IN': 'Kind Filter',
  },
  step_translating: {
    'ta-IN': 'மொழிபெயர்க்கிறோம்',
    'hi-IN': 'अनुवाद',
    'en-IN': 'Translating',
  },
  step_voice: {
    'ta-IN': 'குரல் தயாராகுது',
    'hi-IN': 'आवाज़ बनाना',
    'en-IN': 'Making the voice',
  },
  step_matching: {
    'ta-IN': 'இதே மாதிரி அனுபவம் உள்ளவர தேடுறோம்',
    'hi-IN': 'ऐसा ही अनुभव खोजना',
    'en-IN': 'Finding a person with the same experience',
  },
  step_yes: {
    'ta-IN': 'உங்க சம்மதத்துக்கு காத்திருக்கோம்',
    'hi-IN': 'आपकी हाँ का इंतज़ार',
    'en-IN': 'Waiting for your yes',
  },
  step_choose: {
    'ta-IN': 'ஒரு வார்த்தை காயப்படுத்தலாம். எப்படி மாத்தணும்னு நீங்க சொல்லுங்க',
    'hi-IN': 'एक शब्द चोट पहुँचा सकता है। क्या करना है, आप चुनिए',
    'en-IN': 'One word may hurt someone. You choose what happens',
  },
  step_ready: {
    'ta-IN': 'உங்க ஃபோன்ல ரெடி',
    'hi-IN': 'आपके फ़ोन पर तैयार',
    'en-IN': 'Ready on your phone',
  },
  step_stopped: {
    'ta-IN': 'இங்கயே நின்னுடுச்சு',
    'hi-IN': 'यह यहीं रुक गया',
    'en-IN': 'It stopped here',
  },
  motto_say: {
    'ta-IN': 'மனசுல இருக்கறத சொல்லுங்க.',
    'hi-IN': 'मन की बात कहिए।',
    'en-IN': 'Say what you feel.',
  },
  motto_find: {
    'ta-IN': 'நானும்னு சொல்றவங்கள கண்டுபிடிங்க.',
    'hi-IN': '“मैं भी” कहने वालों से मिलिए।',
    'en-IN': 'Find who feels it too.',
  },
  found_one: {
    'ta-IN': 'இதே வழியில வந்த ஒருத்தர் இருக்காங்க',
    'hi-IN': 'एक इंसान इस राह से गुज़रा है',
    'en-IN': 'Someone has been there too',
  },
  found_many: {
    'ta-IN': 'இதே வழியில வந்தவங்க {count} பேர் இருக்காங்க',
    'hi-IN': '{count} लोग इस राह से गुज़रे हैं',
    'en-IN': '{count} people have been there too',
  },
  respond: {
    'ta-IN': 'பதில்',
    'hi-IN': 'जवाब',
    'en-IN': 'Respond',
  },
  responses: {
    'ta-IN': 'பதில்கள்',
    'hi-IN': 'जवाब',
    'en-IN': 'Responses',
  },
  respond_first: {
    'ta-IN': '{name} கிட்ட முதல் பதில நீங்க சொல்லுங்க',
    'hi-IN': '{name} को पहला जवाब आप दीजिए',
    'en-IN': 'Be the first to respond to {name}',
  },
  respond_voice: {
    'ta-IN': 'உங்க குரல்ல பதில் சொல்லுங்க',
    'hi-IN': 'अपनी आवाज़ में जवाब दीजिए',
    'en-IN': 'Respond with your voice',
  },
  respond_note: {
    'ta-IN': 'இந்த குரல திறக்குற எல்லாரும் உங்க பதில கேக்கலாம். அதுக்கு முன்னாடி நாங்க ஒரு தடவ கேப்போம்.',
    'hi-IN': 'यह आवाज़ खोलने वाला हर इंसान आपका जवाब सुन सकेगा। उससे पहले हम उसे एक बार सुनेंगे।',
    'en-IN': 'Everyone who opens this voice can hear your response. We listen to it once before that.',
  },
  response_to: {
    'ta-IN': '{name} க்கு பதில்',
    'hi-IN': '{name} को जवाब',
    'en-IN': 'Response to {name}',
  },
  respond_title: {
    'ta-IN': '{name} க்கு உங்க பதில்',
    'hi-IN': '{name} को आपका जवाब',
    'en-IN': 'Your response to {name}',
  },
  respond_gone: {
    'ta-IN': 'உங்க பதில்',
    'hi-IN': 'आपका जवाब',
    'en-IN': 'Your response',
  },
  respond_posted_note: {
    'ta-IN': 'நாங்க ஒரு தடவ கேட்ட பிறகு, அந்த குரல திறக்குற எல்லாரும் இத கேக்கலாம்.',
    'hi-IN': 'हम इसे एक बार सुनेंगे। फिर वह आवाज़ खोलने वाला हर इंसान इसे सुन सकेगा।',
    'en-IN': 'We’ll listen to it once. Then everyone who opens that voice can hear it.',
  },
  responded_by: {
    'ta-IN': '{count} பேர் பதில் சொன்னாங்க',
    'hi-IN': 'जवाब देने वाले: {count}',
    'en-IN': '{count} responded',
  },
  hear_responses: {
    'ta-IN': 'பதில்கள கேளுங்க ({count})',
    'hi-IN': 'जवाब सुनिए ({count})',
    'en-IN': 'Hear the responses ({count})',
  },
  side_find: {
    'ta-IN': 'உங்கள மாதிரி ஒருத்தர கண்டுபிடிங்க',
    'hi-IN': 'अपने जैसे लोग खोजिए',
    'en-IN': 'Find people like you',
  },
  side_find_more: {
    'ta-IN': 'உங்க நிலைமைய பேசுங்க. அதே அனுபவம் உள்ளவங்கள Naanum தேடி, அவங்க குரல காட்டும்.',
    'hi-IN': 'अपना हाल बोलकर बताइए। Naanum ऐसे अनुभव वाले लोगों की आवाज़ें खोजकर दिखाता है।',
    'en-IN': 'Say what you’re going through. Naanum shows you the voices of people who have lived it.',
  },
  side_share: {
    'ta-IN': 'மனசுல இருக்கறத பகிருங்க',
    'hi-IN': 'अपनी बात साझा कीजिए',
    'en-IN': 'Share what you feel',
  },
  side_share_more: {
    'ta-IN': '25 செகண்ட் வரைக்கும் பேசுங்க. யார் வேணா கேட்டு, அவங்க குரல்ல பதில் சொல்லலாம்.',
    'hi-IN': '25 सेकंड तक बोलिए। कोई भी सुन सकता है और अपनी आवाज़ में जवाब दे सकता है।',
    'en-IN': 'Speak for up to 25 seconds. Anyone can listen, and respond with their own voice.',
  },
  open_voice: {
    'ta-IN': '{name} க்கு பதில் சொல்லுங்க',
    'hi-IN': '{name} को जवाब दीजिए',
    'en-IN': 'Respond to {name}',
  },
  send_topic: {
    'ta-IN': 'நண்பர்களுக்கு அனுப்புங்க',
    'hi-IN': 'दोस्तों को भेजिए',
    'en-IN': 'Send to friends',
  },
  tab_feed: {
    'ta-IN': 'ஃபீட்',
    'hi-IN': 'फ़ीड',
    'en-IN': 'Feed',
  },
  tab_find: {
    'ta-IN': 'தேடுங்க',
    'hi-IN': 'खोजिए',
    'en-IN': 'Find',
  },
  tab_timeline: {
    'ta-IN': 'டைம்லைன்',
    'hi-IN': 'टाइमलाइन',
    'en-IN': 'Timeline',
  },
  tab_settings: {
    'ta-IN': 'செட்டிங்ஸ்',
    'hi-IN': 'सेटिंग',
    'en-IN': 'Settings',
  },
  helper_link: {
    'ta-IN': 'எப்படி ஆரம்பிக்கிறதுன்னு தெரியலையா?',
    'hi-IN': 'समझ नहीं आ रहा कैसे शुरू करें?',
    'en-IN': 'Not sure how to begin?',
  },
  helper_title: {
    'ta-IN': 'எப்படி ஆரம்பிக்கிறதுன்னு தெரியலையா?',
    'hi-IN': 'समझ नहीं आ रहा कैसे शुरू करें?',
    'en-IN': 'Not sure how to begin?',
  },
  helper_lead: {
    'ta-IN': 'Naanum உதவியாளரோட ரெண்டு நிமிஷம் பேசுங்க. உங்க மனசுல இருக்கிறத கண்டுபிடிக்க சின்னச் சின்ன கேள்வி கேக்கும். அப்புறம் அத உங்க குரல்ல நீங்களே சொல்லுங்க.',
    'hi-IN': 'Naanum के सहायक से दो मिनट बात कीजिए। आपके मन की बात ढूँढने के लिए वह छोटे-छोटे सवाल पूछेगा। फिर उसे आप अपनी आवाज़ में कहिए।',
    'en-IN': 'Talk with Naanum’s helper for up to two minutes. It asks small questions until you find what you want to say. Then you say it yourself, in your own voice.',
  },
  helper_kept: {
    'ta-IN': 'உதவியாளர் ஒரு AI, மனுஷங்க இல்ல. இந்தப் பேச்ச Sarvam நடத்துது. குரலும் வார்த்தைகளும் அங்க சேமிக்கப்படலாம், Naanum நிர்வாகியால அத பாக்க முடியும். இது எதுவும் போஸ்ட் ஆகாது. பேரு, ஃபோன் நம்பர் மாதிரி தனிப்பட்ட விவரங்கள் சொல்ல வேண்டாம்.',
    'hi-IN': 'सहायक एक AI है, इंसान नहीं। यह बातचीत Sarvam चलाता है। आवाज़ और शब्द वहाँ रखे जा सकते हैं, और Naanum के एडमिन उन्हें देख सकते हैं। यहाँ की कोई बात पोस्ट नहीं होती। नाम या फ़ोन नंबर जैसी निजी बातें न बताएँ।',
    'en-IN': 'The helper is an AI, not a person. Sarvam runs this talk and may keep the recording and the words, and Naanum’s administrator can open them there. Nothing said here is posted. Please don’t say names, phone numbers or other private details.',
  },
  helper_start: {
    'ta-IN': 'பேச ஆரம்பிங்க',
    'hi-IN': 'बात शुरू करें',
    'en-IN': 'Start talking',
  },
  helper_connecting: {
    'ta-IN': 'இணைக்கிறோம்…',
    'hi-IN': 'जोड़ रहे हैं…',
    'en-IN': 'Connecting…',
  },
  helper_left: {
    'ta-IN': 'சாதாரணமா பேசுங்க. {time} இருக்கு',
    'hi-IN': 'आराम से बोलिए। {time} बाकी',
    'en-IN': 'Just talk. {time} left',
  },
  helper_stop: {
    'ta-IN': 'முடிக்கலாம்',
    'hi-IN': 'बातचीत ख़त्म करें',
    'en-IN': 'End the talk',
  },
  helper_ready: {
    'ta-IN': 'இப்போ உங்க முறை',
    'hi-IN': 'अब आपकी बारी',
    'en-IN': 'Now it’s your turn',
  },
  helper_ready_lead: {
    'ta-IN': 'சொல்ல வேண்டியது உங்ககிட்டயே இருக்கு. வட்டமான பட்டன அழுத்திப் பிடிச்சு, உங்க குரல்ல சொல்லுங்க.',
    'hi-IN': 'जो कहना है, वो आपके पास ही है। गोल बटन दबाकर रखिए और अपनी आवाज़ में कहिए।',
    'en-IN': 'You already have the words. Hold the round button, and say it in your own voice.',
  },
  helper_say: {
    'ta-IN': 'என் குரல்ல சொல்றேன்',
    'hi-IN': 'अपनी आवाज़ में कहूँ',
    'en-IN': 'Say it in my own voice',
  },
  helper_you: {
    'ta-IN': 'நீங்க',
    'hi-IN': 'आप',
    'en-IN': 'You',
  },
  helper_name: {
    'ta-IN': 'உதவியாளர் (AI)',
    'hi-IN': 'सहायक (AI)',
    'en-IN': 'The helper (AI)',
  },
  error_helper_mic: {
    'ta-IN': 'மைக்ரோஃபோன பயன்படுத்த முடியல. பிரவுசர் செட்டிங்ஸ்ல அனுமதி குடுத்துட்டு மறுபடியும் முயற்சி பண்ணுங்க.',
    'hi-IN': 'माइक्रोफ़ोन इस्तेमाल नहीं हो पाया। ब्राउज़र की सेटिंग में अनुमति देकर फिर कोशिश करें।',
    'en-IN': 'The microphone can’t be used. Allow it in your browser’s settings, then try again.',
  },
  sign_link: {
    'ta-IN': 'சைகை மொழியில பாருங்க',
    'hi-IN': 'सांकेतिक भाषा में देखें',
    'en-IN': 'See it in sign language',
  },
  sign_strip: {
    'ta-IN': 'எல்லா குரலும், சைகை மொழியில',
    'hi-IN': 'हर आवाज़, सांकेतिक भाषा में',
    'en-IN': 'Every voice, in sign language',
  },
  sign_strip_more: {
    'ta-IN': 'இவங்க சைகையில சொல்றத பாருங்க. சோதனை முயற்சி.',
    'hi-IN': 'इन्हें इशारों में कहते देखिए। परीक्षण।',
    'en-IN': 'Watch it signed. A trial.',
  },
  sign_example: {
    'ta-IN': 'உதாரணம்',
    'hi-IN': 'उदाहरण',
    'en-IN': 'An example',
  },
  side_sign: {
    'ta-IN': 'சைகை மொழியில பாருங்க',
    'hi-IN': 'सांकेतिक भाषा में देखिए',
    'en-IN': 'See it in sign language',
  },
  side_sign_more: {
    'ta-IN': 'குரலுக்கு கீழ மஞ்சள் கைகள தட்டுங்க. ஒரு 3D மனிதர் இந்திய சைகை மொழியில காட்டுவாரு. சோதனை முயற்சி.',
    'hi-IN': 'किसी भी आवाज़ के नीचे पीले हाथ छुइए। एक 3D व्यक्ति उसे भारतीय सांकेतिक भाषा में दिखाएगा। परीक्षण।',
    'en-IN': 'Tap the yellow hands under any voice, and a 3D person signs it in Indian Sign Language. A trial.',
  },
  sign_title: {
    'ta-IN': 'எந்த மொழியும், இந்திய சைகை மொழியில',
    'hi-IN': 'कोई भी भाषा, भारतीय सांकेतिक भाषा में',
    'en-IN': 'Any language, in Indian Sign Language',
  },
  sign_lead: {
    'ta-IN': 'டைப் பண்ணுங்க, இல்லனா பேசுங்க. இவங்க அத சைகையில சொல்லுவாங்க.',
    'hi-IN': 'लिखिए या बोलिए। ये उसे इशारों में कहेंगे।',
    'en-IN': 'Type or speak. This person will sign it.',
  },
  sign_label: {
    'ta-IN': 'சைகையில பாக்க வேண்டியத டைப் பண்ணுங்க',
    'hi-IN': 'जो इशारों में देखना है, लिखिए',
    'en-IN': 'What should be signed?',
  },
  sign_kept: {
    'ta-IN': 'இங்க சொல்றது எதுவும் போஸ்ட் ஆகாது.',
    'hi-IN': 'यहाँ कही कोई बात पोस्ट नहीं होती।',
    'en-IN': 'Nothing you say here is posted.',
  },
  sign_from: {
    'ta-IN': 'இந்த சைகைகள் எல்லாம் உண்மையான சைகை மொழி பதிவுகள்ல இருந்து வந்தவை: INCLUDE, ISL-CSLTR, Amrita SLR, ISLAN (CC BY 4.0).',
    'hi-IN': 'ये इशारे असली सांकेतिक भाषा की रिकॉर्डिंग से लिए गए हैं: INCLUDE, ISL-CSLTR, Amrita SLR, ISLAN (CC BY 4.0)।',
    'en-IN': 'The movements come from recordings of real signers: INCLUDE, ISL-CSLTR, Amrita SLR and ISLAN (CC BY 4.0).',
  },
  sign_making: {
    'ta-IN': 'சைகையா மாத்துறோம்…',
    'hi-IN': 'इशारों में बदल रहे हैं…',
    'en-IN': 'Turning it into signs…',
  },
  sign_play: {
    'ta-IN': 'சைகைய காட்டுங்க',
    'hi-IN': 'इशारे दिखाएँ',
    'en-IN': 'Show the signs',
  },
  sign_hear: {
    'ta-IN': 'குரல கேளுங்க',
    'hi-IN': 'आवाज़ सुनें',
    'en-IN': 'Hear the voice',
  },
  sign_again: {
    'ta-IN': 'மறுபடியும்',
    'hi-IN': 'फिर से',
    'en-IN': 'Again',
  },
  sign_slower: {
    'ta-IN': 'மெதுவா',
    'hi-IN': 'धीरे',
    'en-IN': 'Slower',
  },
  sign_person: {
    'ta-IN': 'சைகை மொழியில பேசுற ஒருத்தர்',
    'hi-IN': 'सांकेतिक भाषा में बोलता एक व्यक्ति',
    'en-IN': 'A person signing',
  },
  sign_missing: {
    'ta-IN': 'புள்ளி கோடு இருக்கிற வார்த்தைக்கு எங்ககிட்ட இன்னும் சைகை இல்ல.',
    'hi-IN': 'जिन शब्दों के नीचे बिंदु हैं, उनका इशारा हमारे पास अभी नहीं है।',
    'en-IN': 'We don’t have a sign yet for the dotted words.',
  },
  sign_trial: {
    'ta-IN': 'சோதனை முயற்சி. தானியங்கி சைகை, காது கேளாத ஒருத்தர் இன்னும் சரிபார்க்கல. முக்கியமான விஷயத்துக்கு மொழிபெயர்ப்பாளர கேளுங்க.',
    'hi-IN': 'यह परीक्षण है। इशारे अपने आप बने हैं, किसी बधिर व्यक्ति ने अभी जाँचे नहीं हैं। ज़रूरी बातों के लिए दुभाषिए से पूछें।',
    'en-IN': 'Trial. Automatic signing, not yet checked by a deaf signer. For anything important, ask an interpreter.',
  },
  error_no_3d: {
    'ta-IN': 'இந்த ஃபோன்ல 3D காட்ட முடியல.',
    'hi-IN': 'इस फ़ोन पर 3D नहीं दिखाया जा सकता।',
    'en-IN': 'This phone can’t show 3D.',
  },
  held_title: {
    'ta-IN': 'உங்க குரல் தயார்',
    'hi-IN': 'आपकी आवाज़ तैयार है',
    'en-IN': 'Your recording is ready',
  },
  post_voice: {
    'ta-IN': 'போஸ்ட் பண்ணுங்க',
    'hi-IN': 'पोस्ट करें',
    'en-IN': 'Post',
  },
  posted: {
    'ta-IN': 'சூப்பர்! உங்க குரல் வந்து சேர்ந்துடுச்சு',
    'hi-IN': 'वाह! आपकी आवाज़ मिल गई',
    'en-IN': 'Thank you. We have your voice',
  },
  posted_note: {
    'ta-IN': 'ஒரு தடவ கேட்டுட்டு ஃபீட்ல போடுவோம்.',
    'hi-IN': 'एक बार सुनकर हम इसे फ़ीड में डालेंगे।',
    'en-IN': 'We’ll listen to it once, and then it goes into the feed.',
  },
  mine_draft: {
    'ta-IN': 'இன்னும் போஸ்ட் பண்ணல',
    'hi-IN': 'अभी पोस्ट नहीं हुआ',
    'en-IN': 'Not posted yet',
  },
  mine_review: {
    'ta-IN': 'போஸ்ட் ஆகுறதுக்கு முன்னாடி கேட்டுட்டு இருக்கோம்',
    'hi-IN': 'फ़ीड में जाने से पहले सुना जा रहा है',
    'en-IN': 'Being listened to before it goes out',
  },
  mine_declined: {
    'ta-IN': 'இத வெளியிட முடியல',
    'hi-IN': 'यह प्रकाशित नहीं हो सकी',
    'en-IN': 'This couldn’t go out',
  },
  leave_draft: {
    'ta-IN': 'இன்னும் போஸ்ட் பண்ணல. விட்டுட்டு போகலாமா?',
    'hi-IN': 'अभी पोस्ट नहीं हुआ है। छोड़कर जाएँ?',
    'en-IN': 'You haven’t posted this yet. Leave it?',
  },
  t_unstuck: {
    'ta-IN': 'இந்த வாரம்',
    'hi-IN': 'इस हफ़्ते',
    'en-IN': 'This week',
  },
  t_first_job: {
    'ta-IN': 'முதல் வேலை',
    'hi-IN': 'पहली नौकरी',
    'en-IN': 'First job',
  },
  t_new_place: {
    'ta-IN': 'புது ஊர்',
    'hi-IN': 'नई जगह',
    'en-IN': 'New places',
  },
  t_kindness: {
    'ta-IN': 'அன்பு',
    'hi-IN': 'दयालुता',
    'en-IN': 'Kindness',
  },
  t_money: {
    'ta-IN': 'பணம்',
    'hi-IN': 'पैसा',
    'en-IN': 'Money',
  },
  t_studies: {
    'ta-IN': 'படிப்பு',
    'hi-IN': 'पढ़ाई',
    'en-IN': 'Studies',
  },
  t_change: {
    'ta-IN': 'மாற்றம்',
    'hi-IN': 'बदलाव',
    'en-IN': 'Change',
  },
  t_proud: {
    'ta-IN': 'பெருமை',
    'hi-IN': 'गर्व',
    'en-IN': 'Proud moments',
  },
  smile: {
    'ta-IN': 'என்ன சிரிக்க வைங்க',
    'hi-IN': 'मुझे हँसाइए',
    'en-IN': 'Make me smile',
  },
  wins: {
    'ta-IN': 'சின்னச் சின்ன வெற்றிகள்',
    'hi-IN': 'छोटी-छोटी जीतें',
    'en-IN': 'Small wins',
  },
  food: {
    'ta-IN': 'சாப்பாடும் ஊரும்',
    'hi-IN': 'खाना और जगहें',
    'en-IN': 'Food and places',
  },
  theme_smile: {
    'ta-IN': 'சிரிக்க வெச்ச ஒரு விஷயம்',
    'hi-IN': 'जिससे चेहरे पर मुस्कान आई',
    'en-IN': 'Something that made you smile',
  },
  theme_wins: {
    'ta-IN': 'ஒரு சின்ன வெற்றி',
    'hi-IN': 'एक छोटी जीत',
    'en-IN': 'A small win',
  },
  theme_food: {
    'ta-IN': 'சாப்பாடும் ஊரும்',
    'hi-IN': 'खाना और जगहें',
    'en-IN': 'Food and places',
  },
  q_smile: {
    'ta-IN': 'இன்னைக்கு உங்கள சிரிக்க வெச்சது எது?',
    'hi-IN': 'आज किस बात पर आप मुस्कुराए?',
    'en-IN': 'What made you smile today?',
  },
  q_small_win: {
    'ta-IN': 'எந்த சின்ன வெற்றி உங்களுக்கு சந்தோஷம் குடுத்துச்சு?',
    'hi-IN': 'किस छोटी जीत से आप ख़ुश हैं?',
    'en-IN': 'What small win are you happy about?',
  },
  q_song: {
    'ta-IN': 'இப்போ திரும்பத் திரும்ப கேக்குற பாட்டு எது?',
    'hi-IN': 'इन दिनों कौन सा गाना बार-बार सुन रहे हैं?',
    'en-IN': 'Which song is on repeat for you?',
  },
  q_food: {
    'ta-IN': 'உங்க பக்கத்துல சாப்பாடு எங்க செமையா இருக்கும்?',
    'hi-IN': 'आपके आसपास सबसे अच्छा खाना कहाँ मिलता है?',
    'en-IN': 'Where is the best food near you?',
  },
  q_laugh: {
    'ta-IN': 'உங்கள எப்பவும் சிரிக்க வைக்கிறது யாரு?',
    'hi-IN': 'आपको हमेशा कौन हँसाता है?',
    'en-IN': 'Who always makes you laugh?',
  },
  q_city: {
    'ta-IN': 'உங்க ஊர் எப்படி? ஒரே வரில சொல்லுங்க.',
    'hi-IN': 'आपका शहर कैसा है? एक लाइन में बताइए।',
    'en-IN': 'What is your city like, in one line?',
  },
  q_hot_take: {
    'ta-IN': 'சாப்பாடு, சினிமா, கிரிக்கெட் பத்தி உங்க அதிரடி கருத்து என்ன?',
    'hi-IN': 'खाने, फ़िल्मों या क्रिकेट पर आपकी सबसे बेबाक राय क्या है?',
    'en-IN': 'What is your hot take on food, films or cricket?',
  },
  t_smile: {
    'ta-IN': 'சிரிப்பு',
    'hi-IN': 'मुस्कान',
    'en-IN': 'Smiles',
  },
  t_small_win: {
    'ta-IN': 'சின்ன வெற்றி',
    'hi-IN': 'छोटी जीत',
    'en-IN': 'Small wins',
  },
  t_song: {
    'ta-IN': 'ரிப்பீட் பாட்டு',
    'hi-IN': 'रिपीट पर गाना',
    'en-IN': 'On repeat',
  },
  t_food: {
    'ta-IN': 'சாப்பாடு',
    'hi-IN': 'खाना',
    'en-IN': 'Best food',
  },
  t_laugh: {
    'ta-IN': 'சிரிக்க வைப்பவங்க',
    'hi-IN': 'हँसाने वाले',
    'en-IN': 'Funny people',
  },
  t_city: {
    'ta-IN': 'என் ஊர்',
    'hi-IN': 'मेरा शहर',
    'en-IN': 'My city',
  },
  t_hot_take: {
    'ta-IN': 'அதிரடி கருத்து',
    'hi-IN': 'बेबाक राय',
    'en-IN': 'Hot takes',
  },
  t_hackathon: {
    'ta-IN': 'Sarvam ஹேக்கத்தான்',
    'hi-IN': 'Sarvam हैकाथॉन',
    'en-IN': 'Sarvam Hackathon',
  },
  q_hackathon: {
    'ta-IN': 'Sarvam ஹேக்கத்தான் உங்களுக்கு எப்படி இருந்துச்சு?',
    'hi-IN': 'Sarvam हैकाथॉन आपके लिए कैसा रहा?',
    'en-IN': 'What has the Sarvam Hackathon been like for you?',
  },
  t_open: {
    'ta-IN': 'எதுவா இருந்தாலும்',
    'hi-IN': 'कुछ भी',
    'en-IN': 'Anything',
  },
  q_open: {
    'ta-IN': 'உங்க மனசுல என்ன இருக்கு?',
    'hi-IN': 'आपके मन में क्या है?',
    'en-IN': 'What is on your mind?',
  },
  held_lead: {
    'ta-IN': 'இது இன்னும் இந்த போன்ல மட்டும் தான் இருக்கு. போஸ்ட் பண்ணதும் எழுத்தா மாத்தி சரிபார்ப்போம். ஒரு தடவ கேட்ட பிறகு தான் மத்தவங்க கேப்பாங்க.',
    'hi-IN': 'यह अभी सिर्फ़ इस फ़ोन पर है। पोस्ट करने पर हम इसे लिखकर जाँचेंगे। एक बार सुनने के बाद ही दूसरे लोग इसे सुनेंगे।',
    'en-IN': 'It is still only on this phone. When you post it, we write it down and check it, and listen to it once before anyone else can.',
  },
  coach: {
    'ta-IN': 'இந்த பட்டன தட்டி மனசுல இருக்கறத சொல்லுங்க. இந்தியா முழுக்க அவங்கவங்க மொழியில புரிஞ்சுக்குவாங்க.',
    'hi-IN': 'यह बटन छूकर मन की बात कहिए। पूरे भारत में लोग अपनी भाषा में समझेंगे।',
    'en-IN': 'Tap this button and say what you feel. People across India will understand it in their own language.',
  },
  more_choices: {
    'ta-IN': 'மத்த விருப்பங்கள்',
    'hi-IN': 'और विकल्प',
    'en-IN': 'More choices',
  },
  agree_again: {
    'ta-IN': 'போஸ்ட் பண்ணா, உங்களுக்கு 18 வயசு முடிஞ்சிடுச்சுன்னும், இந்த குரல யார் வேணா கேக்கலாம்னும் சம்மதிக்கிறீங்க.',
    'hi-IN': 'पोस्ट करके आप मानते हैं कि आप 18 साल या उससे बड़े हैं और यह आवाज़ कोई भी सुन सकता है।',
    'en-IN': 'By posting, you confirm that you are 18 or over and agree that anyone can hear this voice.',
  },
  stat_voices: {
    'ta-IN': 'குரல்கள்',
    'hi-IN': 'आवाज़ें',
    'en-IN': 'voices',
  },
  stat_heard: {
    'ta-IN': 'கேட்டவங்க',
    'hi-IN': 'सुनने वाले',
    'en-IN': 'listeners',
  },
  discard: {
    'ta-IN': 'வேண்டாம்',
    'hi-IN': 'रहने दें',
    'en-IN': 'Discard',
  },
  tour_hear: {
    'ta-IN': 'பூவ தட்டுங்க. ஒரு குரல் மொழிகள தாண்டி வரும்.',
    'hi-IN': 'फूल छुइए। एक आवाज़ भाषाएँ पार करके आएगी।',
    'en-IN': 'Tap the flower. Hear a voice cross languages.',
  },
  tour_example: {
    'ta-IN': 'இது ஒரு மாதிரி, கம்ப்யூட்டர் குரல். குரல் மலையாளத்துலயே இருக்கும். வார்த்தைகள் மாறும்.',
    'hi-IN': 'यह एक नमूना है, कंप्यूटर की आवाज़ में। आवाज़ मलयालम में रहती है, शब्द बदलते हैं।',
    'en-IN': 'An example, in a computer voice. The voice stays in Malayalam. The words become yours.',
  },
  tour_naanum: {
    'ta-IN': 'உங்களுக்கும் அப்படி தோணுச்சா? நானும்னு சொல்லுங்க.',
    'hi-IN': 'आपको भी ऐसा लगा? नानुम कहिए।',
    'en-IN': 'Felt that too? Say Naanum.',
  },
  tour_said: {
    'ta-IN': 'அவ்வளவு தான்! எங்கயோ ஒருத்தர் இப்போ சிரிப்பாங்க.',
    'hi-IN': 'बस इतना ही! यह तमिल में “मैं भी” है। कहीं कोई अभी मुस्कुराएगा।',
    'en-IN': 'That’s it! It’s Tamil for “me too”. One tap, and someone far away smiles.',
  },
  tour_name: {
    'ta-IN': 'இங்க நீங்க யாரு?',
    'hi-IN': 'यहाँ आप कौन हैं?',
    'en-IN': 'Who are you in here?',
  },
  tour_another: {
    'ta-IN': 'வேற பேர்',
    'hi-IN': 'दूसरा नाम',
    'en-IN': 'Another one',
  },
  tour_name_note: {
    'ta-IN': 'இந்த போன்லயே இருக்கும். நீங்க போஸ்ட் பண்ற குரல்ல மட்டும் தெரியும். அக்கவுண்ட் வேண்டாம்.',
    'hi-IN': 'यह इसी फ़ोन पर रहता है, और सिर्फ़ आपकी पोस्ट की हुई आवाज़ों पर दिखता है। कोई अकाउंट नहीं।',
    'en-IN': 'It stays on this phone, and shows only on voices you post. No account, no password.',
  },
  tour_name_yes: {
    'ta-IN': 'இது நான் தான்',
    'hi-IN': 'यही मैं हूँ',
    'en-IN': 'That’s me',
  },
  tour_turn: {
    'ta-IN': 'உங்க முறை, {name}',
    'hi-IN': 'आपकी बारी, {name}',
    'en-IN': 'Your turn, {name}',
  },
  tour_speak: {
    'ta-IN': 'சொல்லுங்க',
    'hi-IN': 'बोलिए',
    'en-IN': 'Say it out loud',
  },
  tour_speak_note: {
    'ta-IN': 'எந்த மொழியா இருந்தாலும் சரி. நீங்க போஸ்ட் பண்ற வரைக்கும் யாரும் கேக்க முடியாது.',
    'hi-IN': 'किसी भी भारतीय भाषा में। जब तक आप पोस्ट नहीं करते, कोई नहीं सुनता।',
    'en-IN': 'In any Indian language. Nobody hears it until you post it.',
  },
  tour_next: {
    'ta-IN': 'அடுத்து',
    'hi-IN': 'आगे',
    'en-IN': 'Next',
  },
  tour_skip: {
    'ta-IN': 'இத விட்டுடலாம்',
    'hi-IN': 'छोड़ें',
    'en-IN': 'Skip the tour',
  },
  tour_look: {
    'ta-IN': 'முதல்ல சுத்தி பாக்குறேன்',
    'hi-IN': 'पहले देख लूँ',
    'en-IN': 'Look around first',
  },
  tour_again: {
    'ta-IN': 'டூர மறுபடி பாருங்க',
    'hi-IN': 'टूर फिर से देखें',
    'en-IN': 'Watch the tour again',
  },
  settings_name: {
    'ta-IN': 'உங்க பேர் இங்க',
    'hi-IN': 'यहाँ आपका नाम',
    'en-IN': 'Your name in here',
  },
  crossed: {
    'ta-IN': 'உங்க வார்த்தைகள், மத்த மொழிகள்ல',
    'hi-IN': 'आपके शब्द, दूसरी भाषाओं में',
    'en-IN': 'Your words, in other languages',
  },
  close: {
    'ta-IN': 'மூடு',
    'hi-IN': 'बंद करें',
    'en-IN': 'Close',
  },
};

const ALWAYS_OPEN = ['open', 'hackathon']; // the last one comes first
/** The shared questions, as short topic names. */
export const TOPICS = Object.keys(STRINGS).filter((key) => key.startsWith('t_')).map((key) => key.slice(2)).sort((a, b) => ALWAYS_OPEN.indexOf(b) - ALWAYS_OPEN.indexOf(a));

/** Whether this names a question that everybody gets. */
export const isQuestion = (name) => Boolean(STRINGS[`q_${name}`]);

const loaded = {};

/** Fetches a language's automatic screen texts once. Until they arrive, or if they can't, the page is in English. */
export async function loadTexts(language) {
  if (!AUTOMATIC.includes(language) || loaded[language]) return false;
  loaded[language] = {};
  try { loaded[language] = (await import(`./screens/${language}.js`)).default; } catch { return false; }
  return true;
}

const found = (key, language) => STRINGS[key][language] ?? loaded[language]?.[key];

export function t(key, language, blanks = {}) {
  return (found(key, language) ?? STRINGS[key]['en-IN']).replace(/\{(\w+)\}/g, (_, name) => blanks[name]);
}

/** The language the page is really in: English, until or unless there are texts in this one. */
export const screenLanguage = (language) => (WRITTEN.includes(language) || Object.keys(loaded[language] ?? {}).length ? language : 'en-IN');

/** The language this text will really be shown in. */
export const shownIn = (key, language) => (found(key, language) ? language : 'en-IN');

/** How far to trust a translation. Sarvam's newer languages, the ones without a voice, often come out wrong. */
export const translatedNote = (from, to, language) => t(hasVoice(from) && hasVoice(to) ? 'automatic' : 'automatic_rough', language);

/** A text about a language: speaks, show, hear or wants. */
export function about(kind, spoken, language) {
  const own = `${kind}_${spoken.split('-')[0]}`;
  if (STRINGS[own]?.[language]) return t(own, language);
  const key = `${kind}_other`;
  return t(key, language, { language: nameOf(spoken, shownIn(key, language)) });
}
