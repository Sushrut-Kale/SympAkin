# Reference Resolution Report
- `nlp/conversation/reference_resolver.py` resolves `'it'`, `'that'`, `'the first one'`, `'both'`, `'neither'`, `'the left one'`, `'the headache'`, `'the previous question'`.
- Refuses guessing when >=2 candidate anchors exist (`"I have headache and stomach pain. It started yesterday."`) -> triggers targeted clarification.
- Synthetic reference accuracy: `1.0`.
