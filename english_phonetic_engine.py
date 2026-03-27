#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════════════════
  English Phonetic Engine — Prosodic Analysis Tool
  Based on CGEL (Cambridge Grammar of the English Language)
  
  Covers:
    • IPA Transcription (ARPAbet → IPA)
    • Syllabification (Maximal Onset Principle)
    • Syllable Components (Onset / Nucleus / Coda)
    • Syllable Weight (Heavy vs. Light)
    • Lexical Stress (Primary / Secondary / Unstressed)
    • Vowel Reduction (Schwa identification)
    • Metrical Foot Classification
    • Scansion (line-level rhythmic mapping)
    • Tonicity / Focus in phrases
═══════════════════════════════════════════════════════════════
"""

import sys
import re
import textwrap

try:
    import pronouncing
except ImportError:
    print("Installing required library: 'pronouncing' …")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "pronouncing",
                    "--break-system-packages", "-q"], check=True)
    import pronouncing

# ─────────────────────────────────────────────
#  CONSTANTS & LOOKUP TABLES
# ─────────────────────────────────────────────

ARPABET_TO_IPA: dict[str, str] = {
    # Monophthong vowels
    "AA": "ɑː", "AE": "æ",  "AH": "ʌ",  "AO": "ɔː", "EH": "ɛ",
    "ER": "ɜː", "IH": "ɪ",  "IY": "iː", "UH": "ʊ",  "UW": "uː",
    # Diphthongs
    "AW": "aʊ", "AY": "aɪ", "EY": "eɪ", "OW": "oʊ", "OY": "ɔɪ",
    # Consonants
    "B":  "b",  "CH": "tʃ", "D":  "d",  "DH": "ð",  "F":  "f",
    "G":  "ɡ",  "HH": "h",  "JH": "dʒ","K":  "k",  "L":  "l",
    "M":  "m",  "N":  "n",  "NG": "ŋ",  "P":  "p",  "R":  "r",
    "S":  "s",  "SH": "ʃ",  "T":  "t",  "TH": "θ",  "V":  "v",
    "W":  "w",  "Y":  "j",  "Z":  "z",  "ZH": "ʒ",
}

STRESS_LABEL = {"0": "Unstressed", "1": "Primary", "2": "Secondary"}
STRESS_MARK  = {"1": "ˈ", "2": "ˌ", "0": ""}

# A vowel phoneme → True if inherently long or a diphthong (branching nucleus → heavy)
LONG_OR_DIPHTHONG = {
    "AA", "AO", "ER", "EY", "IY", "OW", "UW", "AW", "AY", "OY"
}

VOWEL_PHONEMES = {
    "AA","AE","AH","AO","AW","AY","EH","ER","EY",
    "IH","IY","OW","OY","UH","UW"
}

# Valid English word-initial consonant clusters (ARPAbet tokens as tuples).
# Used for Maximal Onset Principle validation.
VALID_ONSET_CLUSTERS: set[tuple[str, ...]] = {
    # Single consonants (all are valid onsets)
    *[( c, ) for c in (
        "B","D","F","G","HH","JH","K","L","M","N",
        "P","R","S","SH","T","TH","DH","V","W","Y","Z","ZH","CH"
    )],
    # Two-consonant clusters
    ("B","L"),("B","R"),("D","R"),("F","L"),("F","R"),
    ("G","L"),("G","R"),("K","L"),("K","R"),("K","W"),
    ("P","L"),("P","R"),("S","L"),("S","M"),("S","N"),
    ("S","P"),("S","T"),("S","W"),("S","K"),("SH","R"),
    ("T","R"),("T","W"),("W","R"),("TH","R"),("HH","Y"),
    # Three-consonant clusters
    ("S","P","L"),("S","P","R"),("S","T","R"),
    ("S","K","R"),("S","K","W"),("S","T","Y"),
}

# Metrical foot templates: (stressed_count, unstressed_count) per foot type
FOOT_TEMPLATES = {
    "Iambic":    [(0, 1)],           # da-DUM
    "Trochaic":  [(1, 0)],           # DUM-da
    "Anapestic": [(0, 0, 1)],        # da-da-DUM
    "Dactylic":  [(1, 0, 0)],        # DUM-da-da
    "Spondaic":  [(1, 1)],           # DUM-DUM
    "Pyrrhic":   [(0, 0)],           # da-da
}

# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def strip_stress(phoneme: str) -> str:
    """Remove trailing stress digit from an ARPAbet phoneme."""
    return phoneme.rstrip("012")

def get_stress(phoneme: str) -> str:
    """Return the stress digit ('0','1','2') or '' for consonants."""
    if phoneme and phoneme[-1] in "012":
        return phoneme[-1]
    return ""

def is_vowel(phoneme: str) -> bool:
    return strip_stress(phoneme) in VOWEL_PHONEMES

def phoneme_to_ipa(phoneme: str) -> str:
    """Convert an ARPAbet phoneme (with optional stress digit) to IPA."""
    base = strip_stress(phoneme)
    return ARPABET_TO_IPA.get(base, f"[{base}]")

def stress_ipa_mark(phoneme: str) -> str:
    """Return the IPA stress diacritic for a phoneme's stress level."""
    s = get_stress(phoneme)
    return STRESS_MARK.get(s, "")

# ─────────────────────────────────────────────
#  SYLLABIFICATION  (MOP + phonotactics)
# ─────────────────────────────────────────────

def is_valid_onset(cluster: list[str]) -> bool:
    """Check whether a consonant sequence is a valid English onset."""
    if not cluster:
        return True  # empty onset is always valid
    key = tuple(strip_stress(c) for c in cluster)
    return key in VALID_ONSET_CLUSTERS

def syllabify(phones: list[str]) -> list[list[str]]:
    """
    Divide a list of ARPAbet phones into syllables using the
    Maximal Onset Principle (MOP) with phonotactic constraints.

    Returns a list of syllables, each syllable being a list of phones.
    """
    # Locate vowel nuclei positions
    vowel_positions = [i for i, p in enumerate(phones) if is_vowel(p)]
    if not vowel_positions:
        return [phones]  # no vowels → single (degenerate) syllable

    syllables: list[list[str]] = []
    start = 0

    for idx, vpos in enumerate(vowel_positions):
        if idx == len(vowel_positions) - 1:
            # Last vowel: everything from start to end belongs here
            syllables.append(phones[start:])
        else:
            next_vpos = vowel_positions[idx + 1]
            # Consonants between this vowel and the next
            inter = phones[vpos + 1: next_vpos]

            # MOP: try to assign as many consonants as possible to the next onset,
            # subject to phonotactic validity.
            best_split = 0  # 0 = no consonants move to next syllable
            for k in range(len(inter), 0, -1):
                candidate_onset = inter[len(inter) - k:]
                if is_valid_onset(candidate_onset):
                    best_split = k
                    break

            # Everything up to the split point stays in this syllable
            syllables.append(phones[start: vpos + 1 + (len(inter) - best_split)])
            start = vpos + 1 + (len(inter) - best_split)

    return syllables

# ─────────────────────────────────────────────
#  SYLLABLE COMPONENT ANALYSIS
# ─────────────────────────────────────────────

def analyse_syllable(phones: list[str]) -> dict:
    """
    Return a dict with keys:
      onset, nucleus, coda, weight, stress, ipa
    """
    nucleus_idx = next((i for i, p in enumerate(phones) if is_vowel(p)), None)

    if nucleus_idx is None:
        # Syllabic consonant (rare, e.g. /n/ in "button")
        return {
            "onset": phones[:-1],
            "nucleus": [phones[-1]] if phones else [],
            "coda": [],
            "weight": "Light",
            "stress": "Unstressed",
            "ipa": "".join(phoneme_to_ipa(p) for p in phones),
        }

    onset  = phones[:nucleus_idx]
    nucleus = [phones[nucleus_idx]]
    coda   = phones[nucleus_idx + 1:]

    # Weight: Heavy if nucleus is long/diphthong OR there is a coda
    base_vowel = strip_stress(nucleus[0])
    branching_nucleus = base_vowel in LONG_OR_DIPHTHONG
    weight = "Heavy" if (branching_nucleus or coda) else "Light"

    # Stress from nucleus phoneme
    stress_digit = get_stress(nucleus[0])
    stress_label = STRESS_LABEL.get(stress_digit, "Unstressed")

    # IPA for the whole syllable (stress mark before onset)
    ipa_onset   = "".join(phoneme_to_ipa(p) for p in onset)
    ipa_nucleus = phoneme_to_ipa(nucleus[0])
    ipa_coda    = "".join(phoneme_to_ipa(p) for p in coda)
    stress_diacritic = STRESS_MARK.get(stress_digit, "")
    ipa = stress_diacritic + ipa_onset + ipa_nucleus + ipa_coda

    return {
        "onset":   onset,
        "nucleus": nucleus,
        "coda":    coda,
        "weight":  weight,
        "stress":  stress_label,
        "ipa":     ipa,
    }

# ─────────────────────────────────────────────
#  METRICAL FOOT CLASSIFICATION
# ─────────────────────────────────────────────

def stress_sequence(syllable_analyses: list[dict]) -> list[int]:
    """Return a list of 0/1 values: 1 = stressed, 0 = unstressed."""
    return [1 if s["stress"] in ("Primary", "Secondary") else 0
            for s in syllable_analyses]

def classify_feet(seq: list[int]) -> list[tuple[str, list[int]]]:
    """
    Greedily scan the stress sequence and classify each foot.
    Returns list of (foot_name, [syllable_bits]) pairs.
    """
    results = []
    i = 0
    while i < len(seq):
        remaining = seq[i:]

        matched = False
        # Try longest patterns first
        for name, patterns in [
            ("Anapestic", [[0, 0, 1]]),
            ("Dactylic",  [[1, 0, 0]]),
            ("Iambic",    [[0, 1]]),
            ("Trochaic",  [[1, 0]]),
            ("Spondaic",  [[1, 1]]),
            ("Pyrrhic",   [[0, 0]]),
        ]:
            for pat in patterns:
                if remaining[:len(pat)] == pat:
                    results.append((name, pat))
                    i += len(pat)
                    matched = True
                    break
            if matched:
                break

        if not matched:
            # Single syllable leftover — label by stress
            results.append(("Stressed" if seq[i] else "Unstressed", [seq[i]]))
            i += 1

    return results

# ─────────────────────────────────────────────
#  TONICITY / PHRASE ANALYSIS
# ─────────────────────────────────────────────

def analyse_phrase(words: list[str]) -> dict:
    """
    Analyse a phrase for tonicity:
    - Default tonic = last stressed syllable of last LEXICAL word
    - Lexical words: nouns, verbs, adjectives, adverbs (heuristic: not in function-word list)
    Returns dict with per-word analyses and tonic word index.
    """
    FUNCTION_WORDS = {
        "a","an","the","is","am","are","was","were","be","been","being",
        "have","has","had","do","does","did","will","would","shall","should",
        "may","might","can","could","must","to","of","in","on","at","by",
        "for","with","from","into","onto","upon","about","that","this",
        "these","those","i","you","he","she","it","we","they","me","him",
        "her","us","them","my","your","his","its","our","their","and","or",
        "but","nor","so","yet","both","either","neither","not","no","very",
        "just","also","even","then","than","as","if","because","while",
        "when","where","how","what","who","which","there","here","up","down",
    }
    word_data = []
    last_lexical_idx = -1

    for w_idx, word in enumerate(words):
        clean = re.sub(r"[^a-zA-Z'-]", "", word).lower()
        phones_list = pronouncing.phones_for_word(clean)

        if phones_list:
            phones = phones_list[0].split()
            sylls  = syllabify(phones)
            anals  = [analyse_syllable(s) for s in sylls]
        else:
            # Unknown word: single syllable with primary stress guess
            phones, sylls, anals = [], [[]], [{"onset": [], "nucleus": [], "coda": [],
                                               "weight": "?", "stress": "Primary", "ipa": clean}]

        is_lexical = clean not in FUNCTION_WORDS and bool(clean)
        if is_lexical:
            last_lexical_idx = w_idx

        word_data.append({
            "word":       word,
            "clean":      clean,
            "phones":     phones_list[0].split() if phones_list else [],
            "syllables":  sylls,
            "analyses":   anals,
            "is_lexical": is_lexical,
        })

    # Tonic = last PRIMARY-stressed syllable of last lexical word
    tonic = {"word_idx": last_lexical_idx, "syll_idx": -1}
    if last_lexical_idx >= 0:
        anals = word_data[last_lexical_idx]["analyses"]
        for s_idx, a in reversed(list(enumerate(anals))):
            if a["stress"] == "Primary":
                tonic["syll_idx"] = s_idx
                break

    return {"words": word_data, "tonic": tonic}

# ─────────────────────────────────────────────
#  DISPLAY UTILITIES
# ─────────────────────────────────────────────

W = 66  # display width

def box(title: str, content: str) -> str:
    top    = "╔" + "═" * (W - 2) + "╗"
    head   = f"║  {title:<{W - 4}}║"
    sep    = "╠" + "═" * (W - 2) + "╣"
    lines  = [f"║  {ln:<{W - 4}}║" for ln in content.splitlines()]
    bottom = "╚" + "═" * (W - 2) + "╝"
    return "\n".join([top, head, sep] + lines + [bottom])

def section(title: str) -> str:
    return f"\n  ── {title} {'─' * max(0, W - 7 - len(title))}"

def fmt_phones(phones: list[str]) -> str:
    if not phones:
        return "∅"
    return " ".join(f"{strip_stress(p)}" + (f"[{get_stress(p)}]" if get_stress(p) else "")
                    for p in phones)

def fmt_ipa_phones(phones: list[str]) -> str:
    if not phones:
        return "∅"
    return "".join(phoneme_to_ipa(p) for p in phones)

# ─────────────────────────────────────────────
#  MAIN ANALYSIS FUNCTIONS (USER-FACING)
# ─────────────────────────────────────────────

def analyse_word(word: str) -> str:
    clean = re.sub(r"[^a-zA-Z'-]", "", word).lower()
    phones_list = pronouncing.phones_for_word(clean)

    if not phones_list:
        return f'\n  ✗  "{word}" not found in the CMU Pronouncing Dictionary.\n'

    phones = phones_list[0].split()
    sylls  = syllabify(phones)
    anals  = [analyse_syllable(s) for s in sylls]
    seq    = stress_sequence(anals)
    feet   = classify_feet(seq)

    # Full IPA
    full_ipa = "/  " + "  .  ".join(a["ipa"] for a in anals) + "  /"

    out_lines = []
    out_lines.append(f"  Word :  {word}  →  {full_ipa}")
    out_lines.append(f"  ARPAb:  {' '.join(phones)}")
    out_lines.append("")

    # Per-syllable table
    out_lines.append(section("SYLLABLE BREAKDOWN"))
    col = 12
    out_lines.append(f"  {'#':<4} {'Syllable':<{col}} {'Onset':<{col}} {'Nucleus':<{col}}"
                     f" {'Coda':<{col}} {'Weight':<8} {'Stress':<12}")
    out_lines.append("  " + "─" * (W - 4))
    for i, (syll, anal) in enumerate(zip(sylls, anals), 1):
        syll_ipa  = anal["ipa"]
        onset_ipa = fmt_ipa_phones(anal["onset"])
        nuc_ipa   = fmt_ipa_phones(anal["nucleus"])
        coda_ipa  = fmt_ipa_phones(anal["coda"])
        out_lines.append(
            f"  {i:<4} {syll_ipa:<{col}} {onset_ipa:<{col}} {nuc_ipa:<{col}}"
            f" {coda_ipa:<{col}} {anal['weight']:<8} {anal['stress']:<12}"
        )
    out_lines.append("")

    # Stress pattern visualization
    out_lines.append(section("STRESS PATTERN"))
    pattern_chars = []
    for a in anals:
        if a["stress"] == "Primary":
            pattern_chars.append("●")     # strong beat
        elif a["stress"] == "Secondary":
            pattern_chars.append("◑")     # semi-strong
        else:
            pattern_chars.append("○")     # weak beat
    pattern = "  ".join(pattern_chars)
    legend  = "  ".join(a["ipa"].replace("ˈ","").replace("ˌ","") for a in anals)
    out_lines.append(f"  {pattern}")
    out_lines.append(f"  {legend}")
    out_lines.append("  (● Primary  ◑ Secondary  ○ Unstressed)")
    out_lines.append("")

    # Metrical feet
    out_lines.append(section("METRICAL FEET"))
    foot_str = "  "
    syll_cursor = 0
    for foot_name, bits in feet:
        foot_sylls = [anals[syll_cursor + j]["ipa"].replace("ˈ","").replace("ˌ","")
                      for j in range(len(bits))]
        foot_str += f"[{'-'.join(foot_sylls)}]({foot_name})  "
        syll_cursor += len(bits)
    out_lines.append(foot_str)

    # Vowel reduction notes
    reduced = [(i + 1, anal["ipa"]) for i, anal in enumerate(anals)
               if "ə" in anal["ipa"] or ("ɪ" in anal["ipa"] and anal["stress"] == "Unstressed")]
    if reduced:
        out_lines.append("")
        out_lines.append(section("VOWEL REDUCTION"))
        for num, ipa in reduced:
            out_lines.append(f"  Syllable {num}: {ipa} — reduced vowel (schwa or weak /ɪ/)")

    return box(f'WORD ANALYSIS: "{word.upper()}"', "\n".join(out_lines))


def analyse_phrase_display(phrase: str) -> str:
    words = [w for w in phrase.split() if re.sub(r"[^a-zA-Z'-]", "", w)]
    if not words:
        return "  No recognizable words found.\n"

    result = analyse_phrase(words)
    tonic  = result["tonic"]
    out_lines = []

    out_lines.append(f"  Phrase: \"{phrase}\"")
    out_lines.append("")
    out_lines.append(section("PER-WORD IPA & STRESS"))

    for w_idx, wd in enumerate(result["words"]):
        clean = wd["clean"]
        if not wd["phones"]:
            out_lines.append(f"  [{wd['word']}] — not found in dictionary")
            continue
        full_ipa = "".join(a["ipa"] for a in wd["analyses"])
        stress_seq = stress_sequence(wd["analyses"])
        pattern = "".join("●" if s else "○" for s in stress_seq)
        lexical_tag = "(lexical)" if wd["is_lexical"] else "(function)"
        out_lines.append(f"  {wd['word']:<16} /{full_ipa}/  {pattern}  {lexical_tag}")

    out_lines.append("")
    out_lines.append(section("TONICITY (DEFAULT FOCUS)"))

    if tonic["word_idx"] >= 0 and tonic["syll_idx"] >= 0:
        tonic_word = result["words"][tonic["word_idx"]]
        tonic_syll = tonic_word["analyses"][tonic["syll_idx"]]["ipa"]
        tonic_ipa  = tonic_syll.replace("ˈ", "").replace("ˌ", "")
        out_lines.append(f"  Tonic syllable : [{tonic_ipa}]")
        out_lines.append(f"  Tonic word     : \"{tonic_word['word']}\"")
        out_lines.append(f"  Rationale      : Default — final stressed syllable of last lexical word.")
        out_lines.append("")
        # Show phrase with CAPS on tonic word
        highlighted = []
        for w_idx, wd in enumerate(result["words"]):
            if w_idx == tonic["word_idx"]:
                highlighted.append(wd["word"].upper())
            else:
                highlighted.append(wd["word"])
        out_lines.append(f"  → {' '.join(highlighted)}")
    else:
        out_lines.append("  Could not determine tonic (no lexical words analysed).")

    out_lines.append("")
    out_lines.append(section("SCANSION (full phrase)"))
    all_anals = []
    for wd in result["words"]:
        all_anals.extend(wd["analyses"])
    seq  = stress_sequence(all_anals)
    feet = classify_feet(seq)
    foot_display = []
    cursor = 0
    for foot_name, bits in feet:
        ipa_parts = [all_anals[cursor + j]["ipa"].replace("ˈ","").replace("ˌ","")
                     for j in range(len(bits))]
        foot_display.append(f"[{'.'.join(ipa_parts)}]({foot_name[:4]})")
        cursor += len(bits)
    out_lines.append("  " + "  ".join(foot_display))

    # Foot frequency summary
    foot_counts: dict[str, int] = {}
    for name, _ in feet:
        foot_counts[name] = foot_counts.get(name, 0) + 1
    dominant = max(foot_counts, key=foot_counts.get) if foot_counts else "—"
    out_lines.append(f"\n  Dominant foot : {dominant}  |  "
                     + "  ".join(f"{k}: {v}" for k, v in sorted(foot_counts.items())))

    return box("PHRASE ANALYSIS", "\n".join(out_lines))


def scan_line(line: str) -> str:
    """Scansion of a single poetic line."""
    words  = [w for w in line.split() if re.sub(r"[^a-zA-Z'-]", "", w)]
    if not words:
        return "  Empty line.\n"

    all_anals = []
    all_ipa   = []
    for word in words:
        clean = re.sub(r"[^a-zA-Z'-]", "", word).lower()
        phones_list = pronouncing.phones_for_word(clean)
        if phones_list:
            phones = phones_list[0].split()
            sylls  = syllabify(phones)
            anals  = [analyse_syllable(s) for s in sylls]
        else:
            anals = [{"stress": "Primary", "ipa": clean,
                      "onset": [], "nucleus": [], "coda": [], "weight": "?"}]
        all_anals.extend(anals)

    seq  = stress_sequence(all_anals)
    feet = classify_feet(seq)

    # Render two lines: stress marks and syllable text
    stress_row = ""
    text_row   = ""
    cursor = 0
    for foot_name, bits in feet:
        for bit in bits:
            syl_ipa = all_anals[cursor]["ipa"].replace("ˈ","").replace("ˌ","")
            mark    = "/ " if bit else "u "
            stress_row += mark.ljust(max(len(syl_ipa), 2) + 1)
            text_row   += (syl_ipa + " ").ljust(max(len(syl_ipa), 2) + 1)
            cursor += 1
        stress_row += "| "
        text_row   += "| "

    foot_counts: dict[str, int] = {}
    for name, _ in feet:
        foot_counts[name] = foot_counts.get(name, 0) + 1
    dominant = max(foot_counts, key=foot_counts.get) if foot_counts else "—"

    out_lines = [
        f"  Line  : \"{line}\"",
        "",
        f"  Stress: {stress_row.strip()}",
        f"  Text  : {text_row.strip()}",
        f"  (/ = stressed   u = unstressed   | = foot boundary)",
        "",
        f"  Feet  : " + "  ".join(f"{k}×{v}" for k, v in sorted(foot_counts.items())),
        f"  Dominant meter: {dominant}",
    ]
    return box("LINE SCANSION", "\n".join(out_lines))

# ─────────────────────────────────────────────
#  INTERACTIVE MENU
# ─────────────────────────────────────────────

MENU = """
╔══════════════════════════════════════════════════════════════════╗
║          English Phonetic Engine  —  CGEL Framework              ║
╠══════════════════════════════════════════════════════════════════╣
║  [1]  Analyse a word         (syllables, stress, IPA, feet)      ║
║  [2]  Analyse a phrase       (tonicity, scansion, focus)         ║
║  [3]  Scan a poetic line     (metre, foot classification)        ║
║  [4]  Compare two words      (side-by-side stress & IPA)         ║
║  [Q]  Quit                                                       ║
╚══════════════════════════════════════════════════════════════════╝
"""

def compare_words(w1: str, w2: str) -> str:
    def summary(word: str) -> list[str]:
        clean = re.sub(r"[^a-zA-Z'-]", "", word).lower()
        phones_list = pronouncing.phones_for_word(clean)
        if not phones_list:
            return [f"  {word}: not found in dictionary."]
        phones = phones_list[0].split()
        sylls  = syllabify(phones)
        anals  = [analyse_syllable(s) for s in sylls]
        ipa    = "/ " + " . ".join(a["ipa"] for a in anals) + " /"
        pat    = " ".join("●" if a["stress"]=="Primary" else "◑" if a["stress"]=="Secondary" else "○"
                          for a in anals)
        feet   = classify_feet(stress_sequence(anals))
        foot_s = "  ".join(f"{n}" for n, _ in feet)
        lines = [
            f"  Word      : {word}",
            f"  IPA       : {ipa}",
            f"  Syllables : {len(sylls)}",
            f"  Pattern   : {pat}",
            f"  Feet      : {foot_s}",
        ]
        for i, a in enumerate(anals, 1):
            lines.append(f"  Syll {i}    : onset={fmt_ipa_phones(a['onset']) or '∅'}  "
                         f"nucleus={fmt_ipa_phones(a['nucleus'])}  "
                         f"coda={fmt_ipa_phones(a['coda']) or '∅'}  "
                         f"weight={a['weight']}")
        return lines

    s1 = summary(w1)
    s2 = summary(w2)
    max_len = max(len(s1), len(s2))
    s1 += [""] * (max_len - len(s1))
    s2 += [""] * (max_len - len(s2))

    half = (W - 5) // 2
    header = f"  {'─'*half}  {'─'*half}"
    title_row = f"  {w1.upper():<{half}}  {w2.upper():<{half}}"
    rows = [header, title_row, header]
    for l1, l2 in zip(s1, s2):
        rows.append(f"  {l1.strip():<{half}}  {l2.strip():<{half}}")
    rows.append(header)
    return box(f"COMPARISON: {w1.upper()}  vs  {w2.upper()}", "\n".join(rows))


def main():
    print(MENU)
    while True:
        choice = input("  Select option → ").strip().upper()

        if choice == "1":
            word = input("  Enter word → ").strip()
            if word:
                print(analyse_word(word))

        elif choice == "2":
            phrase = input("  Enter phrase → ").strip()
            if phrase:
                print(analyse_phrase_display(phrase))

        elif choice == "3":
            line = input("  Enter poetic line → ").strip()
            if line:
                print(scan_line(line))

        elif choice == "4":
            w1 = input("  First word  → ").strip()
            w2 = input("  Second word → ").strip()
            if w1 and w2:
                print(compare_words(w1, w2))

        elif choice in ("Q", "QUIT", "EXIT"):
            print("\n  Goodbye.\n")
            break

        else:
            print("  Invalid option. Please choose 1–4 or Q.")

        print(MENU)


if __name__ == "__main__":
    # Allow quick non-interactive use: python phonetic_engine.py "strawberry"
    if len(sys.argv) > 1:
        arg = " ".join(sys.argv[1:])
        if len(arg.split()) > 1:
            print(analyse_phrase_display(arg))
        else:
            print(analyse_word(arg))
    else:
        main()
