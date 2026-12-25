# Contextual Answer Understanding Report
`nlp/conversation/answer_interpreter.py` preserves extra symptoms in compound answers, enforces hedged `'not really'` -> `UNCERTAIN` + clarification, and links laterality (`E_55`), duration, and severity to active questions or anchors.
