# Future Speech & Viseme Interface Contract (V7.0-B)

Implemented `VisemeFrame` store (`useVoiceStore`) + `viseme_aa`/`viseme_oh`/`viseme_ee`/`viseme_sil`/`jawOpen` morph target hooks in `DoctorCharacter.tsx`. Strictly inactive unless `speech_state === 'PLAYING'`; never fabricates speech lip movement during V6.0-A.
