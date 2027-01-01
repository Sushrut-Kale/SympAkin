# Developer Guide

Use Python 3.13 for the core. Install the pinned core requirements in a local environment. In `frontend`, run `npm ci`, `npm test`, `npm run lint` and `npm run build`. Run `python scripts/build_candidate.py` from the checkout to assemble the Windows core. The builder copies an explicit runtime selection and rereads every payload checksum. For a source-only checkout, restore the approved runtime inputs at the paths listed in that script. Neural NLP and voice tests use their respective isolated environments.
