# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A dual-language phonetic analysis suite for English and Brazilian Portuguese, plus a cross-lingual phonetic search tool that finds Portuguese words that sound like English words.

## Architecture

### Existing Tools

**`english_phonetic_engine.py`** — English prosodic analysis (CLI)
- Depends on the `pronouncing` library (auto-installs on first run via `subprocess`)
- Pipeline: word → CMU dict (ARPAbet) → IPA → syllabification (Maximal Onset Principle) → syllable weight → metrical feet → scansion
- Run: `python english_phonetic_engine.py <word>` or interactively without args
- Key constants: `ARPABET_TO_IPA`, `VALID_ONSET_CLUSTERS`, `FOOT_TEMPLATES`

**`editor-prosodico-ptbr.html`** — pt-BR prosodic editor (browser, self-contained)
- Real-time scansion with 300ms debounce; no server needed
- Contains a complete rule-based G2P engine for Brazilian Portuguese:
  - `syllabifyPT()` — syllabification with digraph handling and Maximal Onset Principle
  - `syllableToIPA()` — 10-step phonetic transformation pipeline
  - `ptbrAnalyseWord()` — full word analysis (syllables + stress + IPA)
- Also contains `phoneticDistance()` for consonant feature-based distance (Chomsky-Halle features)

### Cross-Lingual Search Tool (new)

**`cross-phonetic.html`** — Main web app (GitHub Pages compatible, no backend)
- Loads `en-ipa.json` and `pt-ipa.json` on startup (async, with progress bar)
- Card-grid display mirroring `/exp/v02.html` from github.com/guitorte/ptbr
- Depends on `cross-phonetic-engine.js`

**`cross-phonetic-engine.js`** — DTW-based cross-lingual phonetic distance
- `phoneticDistanceCross(p1, p2)` — IPA segment distance for vowels and consonants
- `dtw(seq1, seq2)` — Dynamic Time Warping over IPA phone sequences
- `scoreWords(englishEntry, ptBrCandidates)` — batch scoring with pre-filtering

**Build scripts (run once to generate static JSON data):**
- `generate_en_ipa.py` — CMU dict → `en-ipa.json`
- `generate_pt_ipa.py` — `dic/palavras.txt` + pt-BR G2P rules → `pt-ipa.json`

## Development Commands

### English engine
```bash
python english_phonetic_engine.py strawberry
python english_phonetic_engine.py          # interactive menu
```

### Portuguese editor
Open `editor-prosodico-ptbr.html` directly in a browser (no server needed).

### Cross-lingual search (after generating JSON data)
```bash
# Generate data files once:
pip install pronouncing
python generate_en_ipa.py
python generate_pt_ipa.py

# Serve locally (required for fetch() to load JSON):
python -m http.server 8000
# Then open: http://localhost:8000/cross-phonetic.html
```

### GitHub Pages
Push the repo with pre-generated `en-ipa.json` and `pt-ipa.json` committed. Enable Pages on `main` branch root.

## Key Algorithms

**Maximal Onset Principle** (both languages): assign maximum valid consonant cluster to the next syllable's onset, constrained by language-specific phonotactics.

**Syllable weight**: Heavy if nucleus is long/diphthong OR has a coda; Light otherwise.

**Greedy foot classification**: scan stress sequence left-to-right, match longest template first (3-syllable before 2-syllable). Used in both Python and JS engines.

**DTW phonetic distance**: Dynamic Time Warping over IPA phone sequences using feature-based segment costs. Handles cross-language phoneme mismatches (e.g. English /æ/ vs. Portuguese vowels) via feature vectors rather than explicit mapping tables.

## Data Files

- `dic/palavras.txt` — Portuguese dictionary (~300k words, one per line, from guitorte/ptbr)
- `en-ipa.json` — Pre-generated English IPA index (CMU dict, ~134k entries)
- `pt-ipa.json` — Pre-generated Portuguese IPA index (~200k entries)
