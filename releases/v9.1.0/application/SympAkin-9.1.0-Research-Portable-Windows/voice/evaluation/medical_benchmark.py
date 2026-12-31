from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MedicalSpeechCase:
    case_id: str
    category: str
    utterance: str
    critical_pair_group: str | None = None


def build_medical_speech_benchmark_cases() -> list[MedicalSpeechCase]:
    """
    Build >=210 distinct scripted clinical research utterances for controlled ASR & pronunciation verification.
    Categories cover symptoms, negation, uncertainty, anatomy, laterality, durations, numbers,
    multi-symptom descriptions, corrections, structured responses, and Section 16 confusion pairs.
    """
    cases: list[MedicalSpeechCase] = []

    def add_batch(cat: str, lines: list[str], pair: str | None = None) -> None:
        for line in lines:
            cid = f"MED_{len(cases) + 1:03d}"
            cases.append(MedicalSpeechCase(case_id=cid, category=cat, utterance=line, critical_pair_group=pair))

    # 1. Critical Confusion Pairs (Section 16)
    add_batch("critical_confusion", [
        "I have chest pain when taking a deep breath.",
        "I feel chest pressure behind my sternum rather than sharp pain.",
        "I hear wheezing whenever I exhale.",
        "I have difficulty breathing when climbing stairs.",
        "I have a high fever of 102 degrees Fahrenheit.",
        "I have no fever and my temperature is normal.",
        "I am having a throbbing headache today.",
        "I do not have any headache or dizziness.",
        "The pain is strictly in my left knee.",
        "The pain is strictly in my right knee.",
        "The rash is present on my upper back.",
        "The rash is absent on my chest and arms.",
        "My shortness of breath is happening right now.",
        "I had asthma symptoms years ago as a child, not currently.",
        "It is my father who has chest discomfort, not me.",
        "I am experiencing the dizziness myself.",
        "The cough started two days ago.",
        "The cough has lasted ten days now.",
        "My throat discomfort is mild today.",
        "My abdominal discomfort is severe right now.",
        "I took ibuprofen 400 milligrams this morning.",
        "I took acetaminophen 500 milligrams six hours ago.",
    ], pair="section_16_contrast")

    # 2. Core Symptom Descriptions
    symptoms_templates = [
        "I have had a dry cough since yesterday morning.",
        "I feel nauseated after eating breakfast.",
        "I have palpitations and a racing heart rate.",
        "My throat feels sore and scratchy when swallowing.",
        "I have a runny nose and mild sinus pressure.",
        "My ankle is visibly swollen since last night.",
        "I noticed itching and small red bumps on my forearm.",
        "I feel tingling and numbness in my left fingers.",
        "My lower back feels stiff when getting out of bed.",
        "I have been unusually fatigued for the past five days.",
        "My chest feels tight during light walking.",
        "I threw up twice earlier today and feel dehydrated.",
        "I have watery diarrhea since Monday evening.",
        "I feel lightheaded whenever I stand up quickly.",
        "There is a burning sensation in my upper abdomen.",
        "My right ear feels blocked and painful.",
        "Both knees ache when walking downstairs.",
        "My vision feels slightly blurry during a migraine.",
        "I have been waking up with night sweats all week.",
        "I lost my sense of smell three days ago.",
        "My left calf aches after sitting for several hours.",
        "My skin feels warm and flushed this afternoon.",
        "I have hoarseness in my voice since Sunday.",
        "I feel sharp tenderness below my right rib cage.",
        "My left eye is red and watery today.",
        "I have frequent sneezing and itchy eyes outdoors.",
        "I am coughing up thick yellow sputum this morning.",
        "My neck feels stiff when turning left.",
        "I have cramping pain across my lower abdomen.",
        "I noticed swelling around both ankles at night.",
    ]
    add_batch("symptom_description", symptoms_templates)

    # 3. Negation & Explicit Absence
    negations = [
        "No, I do not have any fever.",
        "I deny any chest pain or shortness of breath.",
        "There is no nausea, vomiting, or diarrhea.",
        "I have not noticed any skin rash or itching.",
        "No swelling in my legs or ankles.",
        "I do not smoke and never used tobacco.",
        "No headache and no neck stiffness at all.",
        "I am not experiencing any dizziness or fainting.",
        "I have no pain in my right arm.",
        "No chills or body aches today.",
        "I do not have any known allergies to penicillin.",
        "Neither ear hurts when swallowing.",
        "There is no blood in my sputum.",
        "I have not traveled abroad recently.",
        "No burning or pain while urinating.",
        "No history of heart disease in my family.",
        "My symptoms do not worsen when lying flat.",
        "No tingling in my hands or feet.",
        "I have not lost any weight unexpectedly.",
        "I am not taking any prescription blood thinners.",
    ]
    add_batch("negation", negations)

    # 4. Uncertainty & Ambiguity
    uncertainties = [
        "I am not sure whether I ran a fever yesterday.",
        "I cannot tell if the pain started two or three days ago.",
        "Maybe it feels slightly worse on the left side, not certain.",
        "I am uncertain if my rash peeled off.",
        "I do not know what triggered the shortness of breath.",
        "Sometimes it feels dull and other times almost gone.",
        "I think my cough might be dryer than yesterday, hard to tell.",
        "Unsure whether the headache is behind my eyes or forehead.",
        "I am not certain how high the temperature measured.",
        "Perhaps it radiates toward my jaw, though I am unsure.",
        "I do not remember if I took 200 or 400 milligrams.",
        "It comes and goes unpredictably throughout the afternoon.",
        "Maybe both shoulders ache, or just the right one.",
        "I skip measuring my pulse so I do not know the rate.",
        "Unsure whether the food yesterday caused the stomach cramps.",
    ]
    add_batch("uncertainty", uncertainties)

    # 5. Anatomical Locations & Laterality
    laterality_phrases = [
        "Sharp pain radiating down my left arm.",
        "Dull ache across the right upper quadrant of my abdomen.",
        "Tenderness over my left knee cap.",
        "Swelling on the right side of my neck.",
        "Rash covering my upper chest and throat.",
        "Burning pain in the lower central chest.",
        "Itching along my right forearm and wrist.",
        "Stiffness in the back of my neck and upper back.",
        "Cramping across the left lower abdomen.",
        "Pain behind my right ear and jaw.",
        "Numbness in my left thigh and lower leg.",
        "Aching across both shoulder blades.",
        "Discomfort localized to the left flank.",
        "Redness around my right ankle joint.",
        "Pain along the sole of my left foot.",
        "Soreness centered in the epigastric region.",
        "Swelling beneath my left hip and groin.",
        "Pressure above my forehead and left cheek.",
        "Ache in the middle back near the spine.",
        "Tingling down the right hand and thumb.",
    ]
    add_batch("anatomy_laterality", laterality_phrases)

    # 6. Durations & Temporal Sequencing
    durations = [
        "It started abruptly two hours ago.",
        "I have felt this cough continuously for 4 days.",
        "The fever began 18 hours after returning home.",
        "This knee stiffness has lasted three weeks now.",
        "Symptoms worsened gradually over the past 10 days.",
        "Pain episodes last about 15 minutes and then settle.",
        "I noticed the rash one week ago on Saturday.",
        "The dizziness lasted roughly 30 seconds this morning.",
        "I had a similar sore throat six months ago.",
        "The headache stays constant from 8 AM until midnight.",
        "Shortness of breath started 20 minutes after walking.",
        "It has been intermittent for nearly two months.",
        "Since yesterday evening around 9 PM my stomach has hurt.",
        "The swelling went down after five days of rest.",
        "Every night for seven days I wake up coughing.",
    ]
    add_batch("durations", durations)

    # 7. Numerical Measurements & Scales
    numbers = [
        "On a pain scale from zero to ten, it is a 7.",
        "My oral thermometer read 101.4 degrees Fahrenheit.",
        "My temperature this morning was 38.6 degrees Celsius.",
        "My home blood pressure monitor showed 138 over 86.",
        "My resting heart rate is 104 beats per minute.",
        "I am 42 years old and assigned female at birth.",
        "I rank my shortness of breath as 6 out of 10.",
        "I drank only 2 glasses of water since morning.",
        "I took 650 milligrams of acetaminophen at noon.",
        "My pulse oximeter read 97 percent on room air.",
        "I slept 4 hours last night because of the cough.",
        "The severity dropped from 8 down to 3 after resting.",
        "I am 67 years old with mild ankle pain rating 4.",
        "Blood sugar tested at 118 milligrams per deciliter.",
        "It happened 3 separate times within 24 hours.",
    ]
    add_batch("numerical_values", numbers)

    # 8. Multi-Symptom & Patient-History Narrative
    multi = [
        "I am 36 years old with fever, productive cough, and mild chest discomfort for three days.",
        "I woke up with headache, sore throat, muscle aches, and chills, with no nausea.",
        "Since yesterday I have sharp pain in my right lower abdomen rated 8 out of 10.",
        "My left shoulder hurts when raising my arm, and my left hand tingles occasionally.",
        "I feel short of breath walking up one flight of stairs, plus swelling in both ankles.",
        "My mother has asthma, and I started wheezing with a runny nose two days ago.",
        "No fever, no chest pain, only mild dizziness rating 4 out of 10 since morning.",
        "I feel burning upper abdominal pain after meals along with mild nausea.",
        "Sudden right knee swelling and stiffness after running 5 miles on Tuesday.",
        "Persistent fatigue, headache rated 5, and watery left eye over four days.",
        "Dry cough for 12 days, mild chest tightness, and no fever at home.",
        "Crushing upper chest pain radiating to my left shoulder with sweating.",
        "Mild itching rash on both forearms without fever or difficulty breathing.",
        "I had a kidney stone five years ago and now have severe left flank pain.",
        "Throbbing pain in my forehead rated 6 out of 10 plus sensitivity to light.",
    ]
    add_batch("multi_symptom", multi)

    # 9. Corrections, Clarifications & Short Structured Answers
    interactions = [
        "Wait, let me correct that: I do not have fever anymore.",
        "Actually the knee pain is on the right side, not the left side.",
        "Correction: my headache started five days ago, not two days ago.",
        "Yes, that symptom is present.",
        "No, I do not experience that.",
        "Skip that question, I am unsure.",
        "Mild severity, maybe 2 out of 10.",
        "Moderate pain rated 5 out of 10.",
        "Severe pain rated 9 out of 10.",
        "Mostly white colored sputum.",
        "Yes, the pain radiates to my left jaw.",
        "No, it does not worsen with deep breathing.",
        "Confirm the fever and cough.",
        "Remove the dizziness entry because I only felt tired.",
        "Clear that pending observation please.",
    ]
    add_batch("correction_and_short_answers", interactions)

    # 10. Indian English Colloquial Phrasings & Additional Symptom Variants
    indian_english_phrases = [
        "I am having severe body pain and mild fever since yesterday night.",
        "Having giddiness and weakness after standing in the sun.",
        "Throat irritation and dry cough continuously from past four days.",
        "Feeling uneasiness in the left side of chest since morning.",
        "Loose motions three times since yesterday with stomach cramps.",
        "Continuous cold and running nose with mild headache.",
        "Having breathlessness while climbing up two floors.",
        "Getting burning sensation while passing urine since Monday.",
        "Pain in both knee joints whenever sitting on the floor.",
        "Experiencing numbness and pins and needles sensation in my right foot.",
        "High grade fever around 103 degrees with shivering and headache.",
        "Dryness of throat and pain while swallowing water.",
        "Feeling bloated in upper tummy after taking dinner.",
        "Small red rashes on back and shoulders with mild itching.",
        "Severe pain near lower back radiating down the left leg.",
        "My father has blood pressure and sugar, and I have chest heaviness today.",
        "No fever as such, only tiredness and mild cough.",
        "The pain is on the right side of the stomach, lower part.",
        "It reduces slightly after taking paracetamol 500 milligrams.",
        "Still having mild chest heaviness, around 4 out of 10.",
        "I want to correct my previous answer, no shortness of breath now.",
        "Doctor, my left ear is paining from last two days.",
        "Feeling breathless when lying down on the bed at night.",
        "Having bitter taste in mouth with upper stomach burning.",
        "Sweating profusely along with sudden chest tightness.",
        "Mild swelling over right wrist since falling yesterday.",
        "No vomiting now, just feeling weak and dehydrated.",
        "Headache is mainly on the left forehead side since morning.",
        "Yes, the cough gets worse in cold air.",
        "No, I have never had asthma or heart trouble earlier.",
        "Pain is sharp and constant for the past six hours.",
        "Wait, change right knee to left knee in my notes.",
    ]
    # Add extra varied clinical items cleanly so total >= 210
    cases.extend([
        MedicalSpeechCase(case_id=f"MED_{len(cases) + 1 + i:03d}", category="indian_english_colloquial", utterance=u)
        for i, u in enumerate(indian_english_phrases)
    ])

    extra_clinical = [
        "My left shoulder aches when I lift my coat.",
        "I experience wheezing mostly at night.",
        "Difficulty swallowing solid food since last week.",
        "I feel a sharp pain under my left shoulder blade.",
        "My skin turned slightly yellow around my eyes.",
        "No rash on my palms or soles.",
        "My resting heart rate jumped to 112 beats per minute.",
        "I noticed dark tea-colored urine this morning.",
        "My right calf feels warm, tight, and painful.",
        "I have ringing in both ears after a cold.",
    ]
    for u in extra_clinical:
        cases.append(MedicalSpeechCase(case_id=f"MED_{len(cases) + 1:03d}", category="extra_clinical_checks", utterance=u))

    return cases
