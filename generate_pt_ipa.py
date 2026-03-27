#!/usr/bin/env python3
"""
generate_pt_ipa.py — Build script (run once)
Converts dic/palavras.txt to pt-ipa.json for use in cross-phonetic.html.

This is a Python port of the G2P engine in editor-prosodico-ptbr.html.
The rules mirror syllabifyPT(), findStressedSyllable(), syllableToIPA(),
and ptbrAnalyseWord() exactly.

Output format:
{
  "palavra": { "ipa": "palaˈvɾa", "syllables": 3, "stress": 1, "accent": "px" },
  ...
}

Usage:
    python generate_pt_ipa.py [--dict dic/palavras.txt] [--out pt-ipa.json]
"""

import re
import json
import sys
import argparse
from unicodedata import normalize

# ─── Character sets ─────────────────────────────────────────────────────────

VOWEL_SET  = set('aeiouáéíóúâêôãõàü')
FULL_V     = set('aeoáéóâêôãõà')
SEMI_V     = set('iuíú')
IPA_VOWELS = 'aeiouɐɛɔẽĩõũwj'

def is_vowel(ch: str) -> bool:
    return ch in VOWEL_SET

def is_ipa_vowel(ch: str) -> bool:
    return ch in IPA_VOWELS

# ─── Syllabification ─────────────────────────────────────────────────────────

DIGRAPH_SET = {'lh', 'nh', 'ch', 'rr', 'ss'}
NASAL_DIPH  = {'ão', 'ãe', 'õe'}
VALID_ONSETS = {'bl','br','cl','cr','dr','dv','fl','fr','gl','gr','pl','pr','tr','vr','pn','ps'}


def syllabify_pt(word: str) -> list[str]:
    w = word.lower()
    if not w:
        return []

    # Tokenize into (string, is_vowel) pairs, respecting digraphs
    tokens = []
    i = 0
    while i < len(w):
        pair = w[i:i+2]
        if pair in NASAL_DIPH:
            tokens.append((pair, True)); i += 2
        elif pair in DIGRAPH_SET:
            tokens.append((pair, False)); i += 2
        elif pair == 'qu':
            tokens.append(('qu', False)); i += 2
        elif w[i] == 'g' and i+1 < len(w) and w[i+1] == 'u' and \
             i+2 < len(w) and w[i+2] in 'eiéêíĩ':
            tokens.append(('gu', False)); i += 2
        else:
            tokens.append((w[i], is_vowel(w[i]))); i += 1

    v_pos = [j for j, (s, is_v) in enumerate(tokens) if is_v]
    if len(v_pos) <= 1:
        return [word]

    split_at = {0}
    for vi in range(len(v_pos) - 1):
        p1 = v_pos[vi]
        p2 = v_pos[vi + 1]

        if p2 == p1 + 1:
            v1 = tokens[p1][0]
            v2 = tokens[p2][0]
            v2acc = bool(re.search(r'[áéíóúâêôãõà]', v2))
            v1_is_high = v1 in SEMI_V
            v2_is_full = v2 in FULL_V
            if v2acc or (v1 in FULL_V and v2 in FULL_V) or (v1_is_high and v2_is_full):
                split_at.add(p2)
            continue

        cons = list(range(p1 + 1, p2))
        if len(cons) == 1:
            split_at.add(cons[0])
        elif len(cons) == 2:
            c1 = tokens[cons[0]][0]
            c2 = tokens[cons[1]][0]
            if c1 + c2 in VALID_ONSETS or c2 in ('r', 'l'):
                split_at.add(cons[0])
            else:
                split_at.add(cons[1])
        else:
            split_at.add(cons[1])

    syllables = []
    cur = ''
    for ti, (s, _) in enumerate(tokens):
        if ti > 0 and ti in split_at:
            syllables.append(cur)
            cur = ''
        cur += s
    if cur:
        syllables.append(cur)
    return syllables if syllables else [word]


# ─── Stress detection ────────────────────────────────────────────────────────

def find_stressed_syllable(syllables: list[str]) -> int:
    # 1) Explicit accent mark
    for i, syll in enumerate(syllables):
        if re.search(r'[áéíóúâêôãõà]', syll):
            return i
    if len(syllables) <= 1:
        return 0
    w = ''.join(syllables)
    # 2) Oxytone rule
    if re.search(r'([iu]s?|[rlz]|ão|ões?|ãe|im|um|ns)$', w):
        return len(syllables) - 1
    # Default: penultimate
    return max(0, len(syllables) - 2)


# ─── Syllable → IPA ──────────────────────────────────────────────────────────

def syllable_to_ipa(syll: str, is_stressed: bool, is_word_initial: bool, is_word_final: bool) -> str:
    s = syll.lower()

    # Step 1: digraphs + j
    s = s.replace('lh', 'ʎ').replace('nh', 'ɲ').replace('ch', 'ʃ')
    s = s.replace('rr', 'χ').replace('ss', 's')
    s = re.sub(r'qu([eéêiíĩ])', r'k\1', s)
    s = s.replace('qu', 'kw')
    s = re.sub(r'gu([eéêiíĩ])', r'g\1', s)
    s = s.replace('gu', 'gw')
    s = s.replace('j', 'ʒ')

    # Step 2: nasal diphthongs
    s = s.replace('ão', 'ɐ̃w̃').replace('ãe', 'ɐ̃j̃').replace('õe', 'õj̃')

    # Step 3: oral diphthongs
    s = s.replace('ou', 'o')
    s = s.replace('au', 'aw').replace('eu', 'ew').replace('éu', 'ew')
    s = s.replace('ei', 'ej').replace('éi', 'ej')
    s = s.replace('ai', 'aj')
    s = s.replace('oi', 'oj').replace('ói', 'oj')
    s = s.replace('ui', 'uj').replace('úi', 'uj')
    s = s.replace('iu', 'iw')

    # Step 4: nasal absorption (coda m)
    s = re.sub(r'am$', 'ɐ̃', s)
    s = re.sub(r'em$', 'ẽ', s)
    s = re.sub(r'im$', 'ĩ', s)
    s = re.sub(r'om$', 'õ', s)
    s = re.sub(r'um$', 'ũ', s)
    # coda n (not followed by vowel)
    s = re.sub(r'an(?![aeiouáéíóúâêôãõàü])', 'ɐ̃', s)
    s = re.sub(r'en(?![aeiouáéíóúâêôãõàü])', 'ẽ', s)
    s = re.sub(r'in(?![aeiouáéíóúâêôãõàü])', 'ĩ', s)
    s = re.sub(r'on(?![aeiouáéíóúâêôãõàü])', 'õ', s)
    s = re.sub(r'un(?![aeiouáéíóúâêôãõàü])', 'ũ', s)

    # Step 5: diacritics → IPA
    s = s.replace('á','a').replace('à','a').replace('â','ɐ')
    s = s.replace('é','ɛ').replace('ê','e')
    s = s.replace('í','i')
    s = s.replace('ó','ɔ').replace('ô','o')
    s = s.replace('ú','u').replace('ü','u')
    s = s.replace('ã','ɐ̃').replace('õ','õ')

    # Step 6: contextual consonants
    s = re.sub(r'c([eiɛĩ])', r's\1', s)
    s = s.replace('c', 'k').replace('ç', 's')
    s = re.sub(r'g([eiɛĩ])', r'ʒ\1', s)
    s = s.replace('x', 'ʃ')
    s = re.sub(r'z$', 's', s)
    s = s.replace('h', '')

    # Step 7: positional /r/
    if is_word_initial:
        s = re.sub(r'^r', 'χ', s)
    s = re.sub(r'([nlsb])r', r'\1χ', s)
    # coda-r: before consonant or end → χ
    ipa_vowel_class = '[aeiouɐɛɔẽĩõũwj]'
    s = re.sub(r'r(?!' + ipa_vowel_class + r')', 'χ', s)
    s = s.replace('r', 'ɾ')

    # Step 8: l-vocalization in coda
    s = re.sub(r'l(?!' + ipa_vowel_class + r')', 'w', s)

    # Step 9: unstressed final vowel reduction
    if not is_stressed and is_word_final:
        s = re.sub(r'o$', 'u', s)
        s = re.sub(r'e$', 'i', s)

    # Step 10: palatalization
    s = s.replace('ti', 't͡ʃi').replace('di', 'd͡ʒi')

    return s


# ─── Full word analysis ──────────────────────────────────────────────────────

def pt_analyse_word(word: str) -> list[dict]:
    clean = word.lower()
    clean = re.sub(r"['\-]", '', clean)
    clean = re.sub(r"[^a-záéíóúâêôãõàüç]", '', clean)
    if not clean:
        return []

    syllables = syllabify_pt(clean)
    stress_idx = find_stressed_syllable(syllables)

    results = []
    for i, syll in enumerate(syllables):
        is_stressed = i == stress_idx
        ipa_raw = syllable_to_ipa(syll, is_stressed, i == 0, i == len(syllables) - 1)
        results.append({
            'stress': 'Primary' if is_stressed else 'Unstressed',
            'ipa': ('ˈ' + ipa_raw) if is_stressed else ipa_raw,
            'orthSyll': syll,
        })

    # Post-processing: intervocalic s voicing (orthographic s only)
    for i in range(1, len(results)):
        prev_ipa = results[i - 1]['ipa'].lstrip('ˈ')
        # Strip combining diacritics for last-char check
        prev_ipa_stripped = re.sub(r'[\u0300-\u036f]', '', normalize('NFC', prev_ipa))
        prev_ends_vowel = prev_ipa_stripped[-1:] in IPA_VOWELS if prev_ipa_stripped else False
        orth_starts_s = bool(re.match(r's[aeiouáéíóúâêôãõàü]', results[i]['orthSyll'], re.I))
        if prev_ends_vowel and orth_starts_s:
            results[i]['ipa'] = re.sub(r'^(ˈ?)s', r'\1z', results[i]['ipa'])

    return results


# ─── Accent class ────────────────────────────────────────────────────────────

def accent_class(n_syllables: int, stress_idx: int) -> str:
    if stress_idx == n_syllables - 1:
        return 'ox'    # oxítona
    elif stress_idx == n_syllables - 2:
        return 'px'    # paroxítona
    else:
        return 'ppx'   # proparoxítona


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Generate pt-ipa.json from Portuguese word list')
    parser.add_argument('--dict', default='dic/palavras.txt', help='Path to palavra list (one per line)')
    parser.add_argument('--out',  default='pt-ipa.json',      help='Output JSON path')
    parser.add_argument('--max-syllables', type=int, default=6, help='Maximum syllable count to include')
    args = parser.parse_args()

    print(f"Reading dictionary from {args.dict}…")
    try:
        with open(args.dict, encoding='utf-8') as f:
            words = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Error: dictionary file not found at {args.dict}", file=sys.stderr)
        print("Download dic/palavras.txt from https://github.com/guitorte/ptbr", file=sys.stderr)
        sys.exit(1)

    print(f"Processing {len(words):,} words…")
    result = {}
    skipped = 0

    for word in words:
        syls = pt_analyse_word(word)
        if not syls:
            skipped += 1
            continue
        n = len(syls)
        if n > args.max_syllables:
            skipped += 1
            continue

        stress_idx = next((i for i, s in enumerate(syls) if s['stress'] == 'Primary'), n - 1)
        ipa_str = ''.join(s['ipa'] for s in syls)
        orth_sylls = [s['orthSyll'] for s in syls]
        acc = accent_class(n, stress_idx)

        result[word.lower()] = {
            'ipa':        ipa_str,
            'syllables':  n,
            'stress':     stress_idx,
            'accent':     acc,
            'orthSylls':  orth_sylls,
        }

    out_path = args.out
    print(f"Writing {len(result):,} entries to {out_path}  (skipped {skipped:,})…")
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, separators=(',', ':'))

    print("Done.")


if __name__ == '__main__':
    main()
