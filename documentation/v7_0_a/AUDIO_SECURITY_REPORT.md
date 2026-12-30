# Audio Upload & Endpoint Security Verification
- Verified in `voice/audio/validation.py`, `backend/app/main.py` (`max_voice_body_bytes = 15 MB` scoped strictly to `/api/v1/voice/transcribe`), and `backend/tests/test_v7_0_a_voice_api.py`.
- Enforces magic-byte header signatures, `extra='forbid'` Pydantic validation (422), token checks (401/403), and path-free base64 memory transport.
