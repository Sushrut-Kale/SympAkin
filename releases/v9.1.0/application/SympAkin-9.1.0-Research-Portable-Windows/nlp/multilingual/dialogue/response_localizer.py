"""Reviewed, patient-friendly deterministic response templates for EN, HI, and MR.

Strictly avoids robotic literal translation, never implies clinical licensure,
and always uses approved static wording for safety-critical notices.
"""
from __future__ import annotations

LOCALIZED_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "GREETING": "Hello. I am the SympAkin AI research assistant. I am not a licensed doctor. Please describe your symptoms in your own words.",
        "INITIAL_COMPLAINT_REQUEST": "Please tell me your main symptoms or discomfort today.",
        "ACKNOWLEDGMENT": "Thank you. I have recorded the observations you confirmed.",
        "CLARIFICATION_NEEDED": "I want to make sure I understood correctly. Could you please clarify or confirm the highlighted item?",
        "CONFIRMATION_PROMPT": "Please review and confirm each proposed observation before I include it in the assessment.",
        "UNKNOWN_RECORDED": "Understood — I have noted that as unknown, not absent.",
        "UNSUPPORTED_OBSERVATION": "That observation is outside the current 49-condition research scope, so I have preserved it separately without affecting the calculation.",
        "CORRECTION_STAGED": "I have staged your correction. Please confirm it to replace the previous entry.",
        "PAUSE": "Your assessment is paused. You can resume anytime.",
        "RESUME": "Welcome back. Let us continue from where we paused.",
        "LANGUAGE_CHANGED": "Language updated. Your confirmed observations and assessment remain unchanged.",
        "SESSION_COMPLETION": "Thank you. Based on your confirmed answers, the structured research assessment is complete.",
        "INSUFFICIENT_INFORMATION": "There is not enough supported information within the current research scope. Please consult a qualified physician.",
        "SAFETY_ESCALATION": "URGENT SAFETY NOTICE: Your description includes possible emergency warning signs. Please seek immediate emergency medical care or call your local emergency number right away.",
        "FAREWELL": "Thank you for using SympAkin for research. Remember to consult a licensed healthcare professional for medical advice.",
        "RESEARCH_DISCLAIMER": "Research prototype only — not a clinical diagnosis or replacement for a licensed doctor.",
    },
    "hi": {
        "GREETING": "नमस्ते। मैं सिम्पअकिन एआई शोध सहायक हूँ। मैं पंजीकृत डॉक्टर नहीं हूँ। कृपया अपने लक्षण अपनी भाषा में बताइए।",
        "INITIAL_COMPLAINT_REQUEST": "आज आपको मुख्य रूप से क्या तकलीफ या लक्षण महसूस हो रहे हैं?",
        "ACKNOWLEDGMENT": "धन्यवाद। मैंने आपकी पुष्टि की हुई जानकारी दर्ज कर ली है।",
        "CLARIFICATION_NEEDED": "सही समझने के लिए कृपया इस जानकारी को स्पष्ट या सत्यापित करें।",
        "CONFIRMATION_PROMPT": "आगे बढ़ने से पहले कृपया प्रत्येक प्रस्तावित लक्षण की समीक्षा और पुष्टि करें।",
        "UNKNOWN_RECORDED": "ठीक है — मैंने इसे 'अज्ञात' के रूप में दर्ज किया है, 'अनुपस्थित' नहीं।",
        "UNSUPPORTED_OBSERVATION": "यह लक्षण वर्तमान 49-रोग शोध दायरे से बाहर है, इसलिए इसे अलग से सुरक्षित रखा गया है।",
        "CORRECTION_STAGED": "आपका सुधार तैयार है। पुरानी प्रविष्टि बदलने के लिए कृपया इसकी पुष्टि करें।",
        "PAUSE": "आपका आकलन रोक दिया गया है। जब चाहें फिर से शुरू कर सकते हैं।",
        "RESUME": "फिर से स्वागत है। हम वहीं से आगे बढ़ते हैं जहाँ रोका था।",
        "LANGUAGE_CHANGED": "भाषा बदल दी गई है। आपकी पुष्टि की गई जानकारी और आकलन पूरी तरह सुरक्षित हैं।",
        "SESSION_COMPLETION": "धन्यवाद। आपके पुष्टि किए गए उत्तरों के आधार पर संरचित शोध आकलन पूरा हुआ।",
        "INSUFFICIENT_INFORMATION": "वर्तमान शोध दायरे में पर्याप्त जानकारी उपलब्ध नहीं है। कृपया किसी योग्य चिकित्सक से परामर्श लें।",
        "SAFETY_ESCALATION": "अत्यावश्यक सुरक्षा सूचना: आपके विवरण में संभावित आपातकालीन संकेत हैं। कृपया तुरंत आपातकालीन चिकित्सा सहायता लें या अपने स्थानीय आपातकालीन नंबर पर कॉल करें।",
        "FAREWELL": "सिम्पअकिन शोध सहायक का उपयोग करने के लिए धन्यवाद। चिकित्सीय सलाह के लिए कृपया योग्य डॉक्टर से मिलें।",
        "RESEARCH_DISCLAIMER": "केवल शोध प्रोटोटाइप — यह नैदानिक निदान या डॉक्टर का विकल्प नहीं है।",
    },
    "mr": {
        "GREETING": "नमस्कार. मी सिम्पअकिन एआय संशोधन सहाय्यक आहे. मी नोंदणीकृत डॉक्टर नाही. कृपया तुमची लक्षणे तुमच्या भाषेत सांगा.",
        "INITIAL_COMPLAINT_REQUEST": "आज तुम्हाला मुख्यत्वे कोणता त्रास किंवा लक्षणे जाणवत आहेत?",
        "ACKNOWLEDGMENT": "धन्यवाद. तुम्ही पुष्टी केलेली माहिती मी नोंदवली आहे.",
        "CLARIFICATION_NEEDED": "योग्य समजून घेण्यासाठी कृपया ही माहिती स्पष्ट किंवा पुष्टी करा.",
        "CONFIRMATION_PROMPT": "पुढे जाण्यापूर्वी कृपया प्रत्येक प्रस्तावित लक्षणाची पडताळणी आणि पुष्टी करा.",
        "UNKNOWN_RECORDED": "समजलं — मी हे 'माहीत नाही' म्हणून नोंदवलं आहे, 'नाही' म्हणून नव्हे.",
        "UNSUPPORTED_OBSERVATION": "हे लक्षण सध्याच्या 49-आजारांच्या संशोधन व्याप्तीबाहेर आहे, म्हणून ते स्वतंत्रपणे जतन केले आहे.",
        "CORRECTION_STAGED": "तुमची दुरुस्ती तयार आहे. जुनी नोंद बदलण्यासाठी कृपया याची पुष्टी करा.",
        "PAUSE": "तुमचं मूल्यांकन थांबवलं आहे. हवं तेव्हा पुन्हा सुरू करू शकता.",
        "RESUME": "पुन्हा स्वागत आहे. आपण थांबलो होतो तिथून पुढे सुरू करूया.",
        "LANGUAGE_CHANGED": "भाषा बदलली आहे. तुमची पुष्टी केलेली माहिती आणि मूल्यांकन तसेच सुरक्षित आहे.",
        "SESSION_COMPLETION": "धन्यवाद. तुम्ही पुष्टी केलेल्या उत्तरांवरून संरचित संशोधन मूल्यांकन पूर्ण झाले आहे.",
        "INSUFFICIENT_INFORMATION": "सध्याच्या संशोधन व्याप्तीमध्ये पुरेशी माहिती उपलब्ध नाही. कृपया तज्ञ डॉक्टरांचा सल्ला घ्या.",
        "SAFETY_ESCALATION": "तातडीची सुरक्षा सूचना: तुमच्या वर्णनात संभाव्य आणीबाणीची लक्षणे आढळली आहेत. कृपया त्वरित आपत्कालीन वैद्यकीय मदत घ्या किंवा स्थानिक आपत्कालीन क्रमांकावर संपर्क साधा.",
        "FAREWELL": "सिम्पअकिन संशोधन सहाय्यक वापरल्याबद्दल धन्यवाद. वैद्यकीय सल्ल्यासाठी कृपया नोंदणीकृत डॉक्टरांचा सल्ला घ्या.",
        "RESEARCH_DISCLAIMER": "केवळ संशोधन प्रोटोटाइप — हे वैद्यकीय निदान किंवा डॉक्टरांना पर्याय नाही.",
    },
}


def localize_template(template_key: str, response_language: str = "en") -> str:
    lang = (response_language or "en").lower()[:2]
    if lang not in LOCALIZED_TEMPLATES:
        lang = "en"
    bucket = LOCALIZED_TEMPLATES[lang]
    return bucket.get(template_key) or LOCALIZED_TEMPLATES["en"].get(template_key, "")
