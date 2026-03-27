#!/usr/bin/env python3
"""
generate_en_ipa.py — Build script (run once)
Converts the CMU Pronouncing Dictionary to en-ipa.json for use in cross-phonetic.html.

Output format:
{
  "strawberry": { "ipa": "strɔbɜri", "phones": ["S","T","R","AO1","B","ER0","IY0"], "syllables": 3 },
  ...
}

Usage:
    pip install pronouncing
    python generate_en_ipa.py
    # Writes en-ipa.json to the current directory
"""

import sys
import json
import re

try:
    import pronouncing
except ImportError:
    print("Installing 'pronouncing' library…")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "pronouncing", "-q"], check=True)
    import pronouncing

# Reuse the IPA mapping from english_phonetic_engine.py
ARPABET_TO_IPA = {
    "AA": "ɑ",  "AE": "æ",  "AH": "ʌ",  "AO": "ɔ",  "EH": "ɛ",
    "ER": "ɜ",  "IH": "ɪ",  "IY": "i",  "UH": "ʊ",  "UW": "u",
    "AW": "aʊ", "AY": "aɪ", "EY": "eɪ", "OW": "oʊ", "OY": "ɔɪ",
    "B":  "b",  "CH": "tʃ", "D":  "d",  "DH": "ð",  "F":  "f",
    "G":  "ɡ",  "HH": "h",  "JH": "dʒ","K":  "k",  "L":  "l",
    "M":  "m",  "N":  "n",  "NG": "ŋ",  "P":  "p",  "R":  "r",
    "S":  "s",  "SH": "ʃ",  "T":  "t",  "TH": "θ",  "V":  "v",
    "W":  "w",  "Y":  "j",  "Z":  "z",  "ZH": "ʒ",
}

VOWELS = {"AA","AE","AH","AO","AW","AY","EH","ER","EY","IH","IY","OW","OY","UH","UW"}
STRESS_MARK = {"1": "ˈ", "2": "ˌ", "0": ""}


def strip_stress(p: str) -> str:
    return p.rstrip("012")


def phones_to_ipa(phones: list[str]) -> str:
    """Convert a list of ARPAbet phones (with stress digits) to an IPA string."""
    result = []
    for p in phones:
        digit = p[-1] if p[-1] in "012" else "0"
        base = strip_stress(p)
        ipa = ARPABET_TO_IPA.get(base, "")
        if not ipa:
            continue
        if base in VOWELS and digit in ("1", "2"):
            result.append(STRESS_MARK[digit] + ipa)
        else:
            result.append(ipa)
    return "".join(result)


def count_syllables(phones: list[str]) -> int:
    return sum(1 for p in phones if strip_stress(p) in VOWELS)


def clean_phones(phones: list[str]) -> list[str]:
    """Return bare ARPAbet phones (stress digit stripped) for JSON."""
    return [strip_stress(p) for p in phones]


def main():
    print("Loading CMU Pronouncing Dictionary…")
    pronouncing.init_cmu()
    entries = pronouncing.pronunciations  # list of (word, phones_str)

    result = {}
    skipped = 0

    for word, phones_str in entries:
        # Skip variant pronunciations (word(2), word(3), etc.)
        if re.search(r'\(\d+\)$', word):
            skipped += 1
            continue

        phones = phones_str.split()
        if not phones:
            continue

        syllables = count_syllables(phones)
        if syllables == 0:
            continue

        ipa = phones_to_ipa(phones)
        bare = clean_phones(phones)

        result[word.lower()] = {
            "ipa": ipa,
            "phones": bare,
            "syllables": syllables,
        }

    out_path = "en-ipa.json"
    print(f"Writing {len(result):,} entries to {out_path}  (skipped {skipped:,} variants)…")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))

    print("Done.")


if __name__ == "__main__":
    main()
