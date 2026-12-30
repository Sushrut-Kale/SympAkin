# Text Normalization Report

Implements NFC normalization, nukta canonicalization, zero-width stripping, Devanagari digit conversion (`०-९ -> 0-9`), danda punctuation, repeated Latin collapse, and Hindi/Marathi fractional/range words (`ढाई`, `अडीच`, `साडेतीन`, `तीन से चार`, `दोन ते तीन`) while preserving original text verbatim and flagging missing units.
