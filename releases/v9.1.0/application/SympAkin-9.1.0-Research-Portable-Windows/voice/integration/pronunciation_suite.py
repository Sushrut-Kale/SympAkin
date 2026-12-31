from __future__ import annotations

from voice.tts.pronunciation import normalize_for_speech


MEDICAL_PRONUNCIATION_CASES: list[dict[str, str]] = [
    {"id": "PRON_01", "category": "greeting", "text": "Hello. I am the SympAkin AI medical research assistant. Please describe your symptoms in your own words."},
    {"id": "PRON_02", "category": "symptom", "text": "Are you experiencing shortness of breath, wheezing, or dyspnea when climbing stairs?"},
    {"id": "PRON_03", "category": "symptom", "text": "Do you have substernal chest pressure radiating to your left arm or jaw?"},
    {"id": "PRON_04", "category": "symptom", "text": "Please confirm whether fever, nausea, diaphoresis, or chills are currently present."},
    {"id": "PRON_05", "category": "anatomy", "text": "You highlighted pain at your left knee, epigastric region, and thoracic spine."},
    {"id": "PRON_06", "category": "abbreviations", "text": "Did your SOB begin before your BP measured 142/90 and HR reached 108 bpm?"},
    {"id": "PRON_07", "category": "units_numbers", "text": "Did you take ibuprofen 400 mg when your temperature reached 101.8 °F for 3 days?"},
    {"id": "PRON_08", "category": "scale", "text": "On a scale from 0 to 10, how severe is your headache, for example 7/10?"},
    {"id": "PRON_09", "category": "reasoning", "text": "Based on DDXPlus EIG selection, does your cough produce purulent sputum?"},
    {"id": "PRON_10", "category": "disease_label", "text": "In research summary output, differential comparisons include acute bronchitis, pneumonia, gastroesophageal reflux, and tension headache."},
    {"id": "PRON_11", "category": "safety", "text": "Urgent symptom warning: please seek immediate in-person emergency medical evaluation. SympAkin cannot manage medical emergencies."},
    {"id": "PRON_12", "category": "limitation", "text": "This assessment is a local research summary only and has not been evaluated by a licensed clinician."},
]


def audit_pronunciation_normalization() -> list[dict[str, str]]:
    """Verify normalized speech forms preserve clinical meaning while expanding medical tokens."""
    rows = []
    for item in MEDICAL_PRONUNCIATION_CASES:
        norm = normalize_for_speech(item["text"])
        rows.append({
            "id": item["id"],
            "category": item["category"],
            "original": item["text"],
            "normalized_for_tts": norm,
        })
    return rows
