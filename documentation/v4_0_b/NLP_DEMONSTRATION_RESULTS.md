# TWENTY SYNTHETIC CLINICAL DEMONSTRATION OUTPUTS (V4.0-B)

### Case 1: `"I have a severe headache for two days but no fever."`
- **Observations:** `severe headache` [9:24] (SYMPTOM, `SYMP:0000130`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_53`, status=`SUPPORTED`, attrs=`{'duration': {'value': 2.0, 'unit': 'day', 'text': 'for two days'}, 'severity': 'severe'}`); `fever` [45:50] (SYMPTOM, `HP:0001945`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_91`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'severe headache', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_91', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'fever', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 2: `"I feel dizzy sometimes and maybe have a fever."`
- **Observations:** `dizzy` [7:12] (SYMPTOM, `HP:0002321`, `UNCERTAIN`, `CURRENT`, `PATIENT`, eid=`None`, status=`CLARIFICATION_REQUIRED`, attrs=`{'frequency': 'sometimes'}`); `fever` [40:45] (SYMPTOM, `HP:0001945`, `UNCERTAIN`, `CURRENT`, `PATIENT`, eid=`E_91`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `{'parsed_type': 'AMBIGUOUS_BINARY', 'presence_status': 'UNCERTAIN', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': True, 'clarification_prompt': "Could you clarify 'I feel dizzy sometimes and maybe have a fever.' with a clearer Yes, No, or Not sure?", 'additional_observations_present': True, 'notes': None}`
- **Clarifications:** AMBIGUOUS_DIZZY_VS_VERTIGO: Could you clarify what you mean by 'dizzy'?; AMBIGUOUS_STRUCTURED_ANSWER: Could you clarify 'I feel dizzy sometimes and maybe have a fever.' with a clearer Yes, No, or Not sure?
- **Committable Updates:** `[{'evidence_id': 'E_91', 'presence_status': 'UNCERTAIN', 'value': None, 'source_observation': 'fever', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 3: `"My father has diabetes, but I do not."`
- **Observations:** `diabetes` [14:22] (DISEASE, `MONDO:0005015`, `PRESENT`, `CURRENT`, `FAMILY_MEMBER`, eid=`None`, status=`NOT_APPLICABLE`, attrs=`{}`); `diabetes` [14:22] (DISEASE, `MONDO:0005015`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`None`, status=`NOT_APPLICABLE`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 4: `"I had a cough last week, but it is gone now."`
- **Observations:** `cough` [8:13] (SYMPTOM, `HP:0012735`, `ABSENT`, `HISTORICAL`, `PATIENT`, eid=`E_201`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_201', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'cough', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 5: `"No fever or vomiting, but I have stomach pain."`
- **Observations:** `fever` [3:8] (SYMPTOM, `HP:0001945`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_91`, status=`SUPPORTED`, attrs=`{}`); `vomiting` [12:20] (SYMPTOM, `HP:0002013`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_148`, status=`SUPPORTED`, attrs=`{}`); `stomach pain` [33:45] (SYMPTOM, `HP:0002027`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`None`, status=`CLARIFICATION_REQUIRED`, attrs=`{'location': 'stomach'}`)
- **Answer Parse:** `{'parsed_type': 'MULTIPLE', 'presence_status': 'ABSENT', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': False, 'clarification_prompt': None, 'additional_observations_present': True, 'notes': None}`
- **Clarifications:** ANATOMICAL_LOCALIZATION_NEEDED: Could you clarify what you mean by 'stomach pain'?
- **Committable Updates:** `[{'evidence_id': 'E_91', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'fever', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_148', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'vomiting', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 6: `"My left shoulder hurts when I move."`
- **Observations:** `left shoulder hurts` [3:22] (SYMPTOM, `CURATED:REGIONAL_PAIN`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_53`, status=`SUPPORTED`, attrs=`{'laterality': 'left', 'location': 'shoulder', 'trigger_or_aggravating': 'when i move'}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'left shoulder hurts', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 7: `"I have chest pain and difficulty breathing."`
- **Observations:** `chest pain` [7:17] (SYMPTOM, `HP:0100749`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_55`, status=`SUPPORTED`, attrs=`{'location': 'chest'}`); `difficulty breathing` [22:42] (SYMPTOM, `HP:0002094`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_66`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `{'parsed_type': 'MULTIPLE', 'presence_status': 'PRESENT', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': False, 'clarification_prompt': None, 'additional_observations_present': True, 'notes': None}`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'chest pain', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_55', 'presence_status': 'PRESENT', 'value': 'V_101', 'source_observation': 'chest pain', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_66', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'difficulty breathing', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `True`

### Case 8: `"I deny chest pain but feel short of breath."`
- **Observations:** `chest pain` [7:17] (SYMPTOM, `HP:0100749`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_55`, status=`SUPPORTED`, attrs=`{'location': 'chest'}`); `short of breath` [27:42] (SYMPTOM, `HP:0002094`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_66`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_55', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'chest pain', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_66', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'short of breath', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 9: `"I have had a headache for three days and a cough since yesterday."`
- **Observations:** `headache` [13:21] (SYMPTOM, `HP:0002315`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_53`, status=`SUPPORTED`, attrs=`{'duration': {'value': 3.0, 'unit': 'day', 'text': 'for three days'}}`); `cough` [43:48] (SYMPTOM, `HP:0012735`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_201`, status=`SUPPORTED`, attrs=`{'onset': 'since yesterday'}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'headache', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_201', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'cough', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 10: `"My temperature is 102°F."`
- **Observations:** `temperature is 102°F` [3:23] (CLINICAL_MEASUREMENT, `LOINC:8310-5`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`None`, status=`UNSUPPORTED`, attrs=`{'measurement': {'value': 102.0, 'unit': 'degF', 'original_unit': '°F'}}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 11: `"I feel like everything is spinning."`
- **Observations:** `feel like everything is spinning` [2:34] (SYMPTOM, `HP:0002321_VERTIGO`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`None`, status=`UNSUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 12: `"I am not sure whether the pain is severe."`
- **Observations:** `pain is severe` [26:40] (SYMPTOM, `76948002`, `UNCERTAIN`, `CURRENT`, `PATIENT`, eid=`None`, status=`UNSUPPORTED`, attrs=`{'severity': 'severe'}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 13: `"If I develop a fever, what should I do?"`
- **Observations:** `fever` [15:20] (SYMPTOM, `HP:0001945`, `UNKNOWN`, `HYPOTHETICAL`, `PATIENT`, eid=`None`, status=`NOT_APPLICABLE`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 14: `"Actually, I don't have a headache."`
- **Observations:** `headache` [25:33] (SYMPTOM, `HP:0002315`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_53`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `{'parsed_type': 'CORRECTION', 'presence_status': 'ABSENT', 'value': None, 'normalized_units': None, 'is_correction': True, 'is_ambiguous': False, 'clarification_prompt': None, 'additional_observations_present': True, 'notes': 'Patient corrected prior statement to ABSENT.'}`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'headache', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 15: `"I have hedache and nausia."`
- **Observations:** `hedache` [7:14] (SYMPTOM, `HP:0002315`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_53`, status=`SUPPORTED`, attrs=`{}`); `nausia` [19:25] (SYMPTOM, `422587007`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_148`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `{'parsed_type': 'MULTIPLE', 'presence_status': 'PRESENT', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': False, 'clarification_prompt': None, 'additional_observations_present': True, 'notes': None}`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_53', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'hedache', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_148', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'nausia', 'license_tier': 'research_only'}]` | **Safety Escalation:** `False`

### Case 16: `"My nose is blocked, but I can breathe normally."`
- **Observations:** `nose is blocked` [3:18] (SYMPTOM, `HP:0001742`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_144`, status=`SUPPORTED`, attrs=`{}`); `breathe normally` [30:46] (SYMPTOM, `HP:0002094`, `ABSENT`, `CURRENT`, `PATIENT`, eid=`E_66`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_144', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'nose is blocked', 'license_tier': 'unrestricted'}, {'evidence_id': 'E_66', 'presence_status': 'ABSENT', 'value': None, 'source_observation': 'breathe normally', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`

### Case 17: `"I don't know."`
- **Observations:** _None_
- **Answer Parse:** `{'parsed_type': 'UNKNOWN', 'presence_status': 'UNKNOWN', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': True, 'clarification_prompt': None, 'additional_observations_present': False, 'notes': 'Uncertain / unknown answer.'}`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 18: `"I would rather not answer."`
- **Observations:** _None_
- **Answer Parse:** `{'parsed_type': 'SKIPPED', 'presence_status': 'UNKNOWN', 'value': None, 'normalized_units': None, 'is_correction': False, 'is_ambiguous': False, 'clarification_prompt': None, 'additional_observations_present': False, 'notes': 'Patient declined to answer; mapped to UNKNOWN (never ABSENT).'}`
- **Clarifications:** _None_
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 19: `"My chest feels tight, but I don't know if it is pain."`
- **Observations:** `chest feels tight` [3:20] (SYMPTOM, `HP:0030148`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`None`, status=`CLARIFICATION_REQUIRED`, attrs=`{'location': 'chest'}`); `pain` [48:52] (SYMPTOM, `E_53`, `UNCERTAIN`, `CURRENT`, `PATIENT`, eid=`None`, status=`CLARIFICATION_REQUIRED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** AMBIGUOUS_CHEST_PAIN_VS_TIGHTNESS: Are you feeling sharp/aching pain in your chest, or tightness/pressure?; MULTI_CONCEPT_ALIAS_4: 'pain' matches multiple medical concepts; please select the closest meaning.
- **Committable Updates:** `[]` | **Safety Escalation:** `False`

### Case 20: `"My mother has asthma and I have a cough."`
- **Observations:** `asthma` [14:20] (DISEASE, `MONDO:0004979`, `PRESENT`, `CURRENT`, `FAMILY_MEMBER`, eid=`None`, status=`NOT_APPLICABLE`, attrs=`{}`); `cough` [34:39] (SYMPTOM, `HP:0012735`, `PRESENT`, `CURRENT`, `PATIENT`, eid=`E_201`, status=`SUPPORTED`, attrs=`{}`)
- **Answer Parse:** `None`
- **Clarifications:** _None_
- **Committable Updates:** `[{'evidence_id': 'E_201', 'presence_status': 'PRESENT', 'value': None, 'source_observation': 'cough', 'license_tier': 'unrestricted'}]` | **Safety Escalation:** `False`
