/**
 * cross-phonetic-engine.js
 * Cross-lingual phonetic distance engine for English ↔ Brazilian Portuguese.
 *
 * Builds on the consonant feature system from phonetic-engine.js (guitorte/ptbr)
 * and extends it with vowel feature vectors and Dynamic Time Warping (DTW) for
 * sequence-level phonetic comparison.
 *
 * Public API:
 *   arpabetToPhones(phones)         — ARPAbet string[] → IPA phone string[]
 *   ipaStringToPhones(ipaStr)       — IPA string → IPA phone string[]
 *   phoneticDistanceCross(p1, p2)   — distance [0,1] between two IPA phones
 *   dtw(seq1, seq2)                 — normalized DTW cost between two phone sequences
 *   scoreWords(enEntry, ptCandidates) — batch scoring, returns sorted results
 */

'use strict';

// ─────────────────────────────────────────────────────────────────────────────
//  CONSONANT FEATURE WEIGHTS  (from phonetic-engine.js, guitorte/ptbr)
// ─────────────────────────────────────────────────────────────────────────────

const FEATURE_WEIGHTS = {
  voiced:      0.15,
  labial:      0.30,
  coronal:     0.20,
  dorsal:      0.30,
  glottal:     0.30,
  anterior:    0.15,
  distributed: 0.15,
  sonorant:    0.40,
  continuant:  0.35,
  nasal:       0.25,
  lateral:     0.25,
  trill:       0.30,
  tap:         0.25,
  approximant: 0.35,
  affricate:   0.30,
};

// ─────────────────────────────────────────────────────────────────────────────
//  CONSONANT FEATURE VECTORS  (from phonetic-engine.js + additions)
// ─────────────────────────────────────────────────────────────────────────────

const CONSONANTS = {
  // Bilabials
  'p': { voiced:false,labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'b': { voiced:true, labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'm': { voiced:true, labial:true, coronal:false,dorsal:false,glottal:false, sonorant:true, continuant:false,nasal:true, lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'ɸ': { voiced:false,labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'β': { voiced:true, labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  // Labiodentals
  'f': { voiced:false,labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:true },
  'v': { voiced:true, labial:true, coronal:false,dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:true },
  // Dentals/Alveolars
  't': { voiced:false,labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  'd': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  'n': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:false,nasal:true, lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  's': { voiced:false,labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  'z': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  'l': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:true, nasal:false,lateral:true, trill:false,tap:false,approximant:true, affricate:false,anterior:true, distributed:false },
  'ɾ': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:false,nasal:false,lateral:false,trill:false,tap:true, approximant:false,affricate:false,anterior:true, distributed:false },
  'r': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:false,nasal:false,lateral:false,trill:true, tap:false,approximant:false,affricate:false,anterior:true, distributed:false },
  // Postalveolars/Palatals
  'ʃ': { voiced:false,labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:true },
  'ʒ': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:true },
  'tʃ': { voiced:false,labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:true, anterior:false,distributed:true },
  'dʒ': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:true, anterior:false,distributed:true },
  'ɲ': { voiced:true, labial:false,coronal:true, dorsal:true, glottal:false, sonorant:true, continuant:false,nasal:true, lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:true },
  'ʎ': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:true, nasal:false,lateral:true, trill:false,tap:false,approximant:true, affricate:false,anterior:false,distributed:true },
  'j': { voiced:true, labial:false,coronal:false,dorsal:true, glottal:false, sonorant:true, continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:true, affricate:false,anterior:false,distributed:false },
  // Velars
  'k': { voiced:false,labial:false,coronal:false,dorsal:true, glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'g': { voiced:true, labial:false,coronal:false,dorsal:true, glottal:false, sonorant:false,continuant:false,nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'ŋ': { voiced:true, labial:false,coronal:false,dorsal:true, glottal:false, sonorant:true, continuant:false,nasal:true, lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'x': { voiced:false,labial:false,coronal:false,dorsal:true, glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'w': { voiced:true, labial:true, coronal:false,dorsal:true, glottal:false, sonorant:true, continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:true, affricate:false,anterior:false,distributed:false },
  // Uvulars
  'ʁ': { voiced:true, labial:false,coronal:false,dorsal:true, glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'χ': { voiced:false,labial:false,coronal:false,dorsal:true, glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  // Glottals
  'h': { voiced:false,labial:false,coronal:false,dorsal:false,glottal:true,  sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  'ɦ': { voiced:true, labial:false,coronal:false,dorsal:false,glottal:true,  sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:false,distributed:false },
  // English-specific
  'θ': { voiced:false,labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:true },
  'ð': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:false,continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:false,affricate:false,anterior:true, distributed:true },
  'ɹ': { voiced:true, labial:false,coronal:true, dorsal:false,glottal:false, sonorant:true, continuant:true, nasal:false,lateral:false,trill:false,tap:false,approximant:true, affricate:false,anterior:false,distributed:false },
};

// ─────────────────────────────────────────────────────────────────────────────
//  VOWEL FEATURE WEIGHTS
// ─────────────────────────────────────────────────────────────────────────────

const VOWEL_FEATURE_WEIGHTS = {
  high:    0.35,
  low:     0.35,
  front:   0.30,
  back:    0.30,
  rounded: 0.25,
  nasal:   0.40,
  tense:   0.20,
};

// ─────────────────────────────────────────────────────────────────────────────
//  VOWEL FEATURE VECTORS
//  Covers English (CMU → IPA) and Portuguese (G2P) output vowels.
// ─────────────────────────────────────────────────────────────────────────────

const VOWELS = {
  // ── English vowels ──────────────────────────────────────────
  'i':  { high:true, low:false, front:true,  back:false, rounded:false, nasal:false, tense:true  }, // IY
  'ɪ':  { high:true, low:false, front:true,  back:false, rounded:false, nasal:false, tense:false }, // IH
  'e':  { high:false,low:false, front:true,  back:false, rounded:false, nasal:false, tense:true  }, // EY first element
  'ɛ':  { high:false,low:false, front:true,  back:false, rounded:false, nasal:false, tense:false }, // EH
  'æ':  { high:false,low:true,  front:true,  back:false, rounded:false, nasal:false, tense:false }, // AE
  'ʌ':  { high:false,low:false, front:false, back:true,  rounded:false, nasal:false, tense:false }, // AH
  'ɑ':  { high:false,low:true,  front:false, back:true,  rounded:false, nasal:false, tense:false }, // AA
  'ɔ':  { high:false,low:false, front:false, back:true,  rounded:true,  nasal:false, tense:false }, // AO, OY first
  'o':  { high:false,low:false, front:false, back:true,  rounded:true,  nasal:false, tense:true  }, // OW first element
  'ʊ':  { high:true, low:false, front:false, back:true,  rounded:true,  nasal:false, tense:false }, // UH
  'u':  { high:true, low:false, front:false, back:true,  rounded:true,  nasal:false, tense:true  }, // UW
  'ɜ':  { high:false,low:false, front:true,  back:false, rounded:false, nasal:false, tense:false }, // ER
  'ə':  { high:false,low:false, front:false, back:false, rounded:false, nasal:false, tense:false }, // schwa
  'a':  { high:false,low:true,  front:false, back:false, rounded:false, nasal:false, tense:false }, // open central (AY,AW first)
  // ── Portuguese-specific ─────────────────────────────────────
  'ɐ':  { high:false,low:true,  front:false, back:false, rounded:false, nasal:false, tense:false }, // â → near-open central
  // Nasal vowels
  'ɐ̃':  { high:false,low:true,  front:false, back:false, rounded:false, nasal:true,  tense:false }, // ão nucleus
  'ẽ':  { high:false,low:false, front:true,  back:false, rounded:false, nasal:true,  tense:false }, // em
  'ĩ':  { high:true, low:false, front:true,  back:false, rounded:false, nasal:true,  tense:true  }, // im
  'õ':  { high:false,low:false, front:false, back:true,  rounded:true,  nasal:true,  tense:false }, // om
  'ũ':  { high:true, low:false, front:false, back:true,  rounded:true,  nasal:true,  tense:true  }, // um
};

// ─────────────────────────────────────────────────────────────────────────────
//  ARPAbet → IPA phone sequence
//  Diphthongs are split into two IPA phones for DTW alignment.
// ─────────────────────────────────────────────────────────────────────────────

const ARPABET_TO_IPA_PHONES = {
  // Vowels (monophthongs → single IPA phone)
  'AA': ['ɑ'], 'AE': ['æ'], 'AH': ['ʌ'], 'AO': ['ɔ'], 'EH': ['ɛ'],
  'ER': ['ɜ'], 'IH': ['ɪ'], 'IY': ['i'], 'UH': ['ʊ'], 'UW': ['u'],
  // Diphthongs → two phones
  'AW': ['a','ʊ'], 'AY': ['a','ɪ'], 'EY': ['e','ɪ'],
  'OW': ['o','ʊ'], 'OY': ['ɔ','ɪ'],
  // Consonants → single IPA phone
  'B':['b'],'CH':['tʃ'],'D':['d'],'DH':['ð'],'F':['f'],
  'G':['g'],'HH':['h'],'JH':['dʒ'],'K':['k'],'L':['l'],
  'M':['m'],'N':['n'],'NG':['ŋ'],'P':['p'],'R':['ɹ'],
  'S':['s'],'SH':['ʃ'],'T':['t'],'TH':['θ'],'V':['v'],
  'W':['w'],'Y':['j'],'Z':['z'],'ZH':['ʒ'],
};

/**
 * Convert an array of bare ARPAbet phones (no stress digits) to IPA phone array.
 * @param {string[]} phones — e.g. ['S','T','R','AO','B','ER','IY']
 * @returns {string[]} IPA phones, diphthongs split
 */
function arpabetToPhones(phones) {
  const result = [];
  for (const p of phones) {
    const mapped = ARPABET_TO_IPA_PHONES[p.toUpperCase()];
    if (mapped) result.push(...mapped);
  }
  return result;
}

// ─────────────────────────────────────────────────────────────────────────────
//  IPA string tokenizer  (for Portuguese IPA output)
// ─────────────────────────────────────────────────────────────────────────────

// Ordered longest-first so greedy matching works correctly.
// Affricates with tie bar are normalized first, then 2-char tokens.
const IPA_MULTI_TOKENS = [
  // Affricates (with or without tie bar)
  't\u0361\u0283', 'd\u0361\u0292',   // t͡ʃ d͡ʒ
  't\u035c\u0283', 'd\u035c\u0292',   // t͜ʃ d͜ʒ (under-tie variant)
  'tʃ', 'dʒ',
  // Nasal vowels (base + combining tilde U+0303)
  'ɐ\u0303',  // ɐ̃
  'w\u0303',  // w̃  → treat as ũ
  'j\u0303',  // j̃  → treat as ĩ
  // Other two-char tokens
  'ɾ', 'ɲ', 'ʎ', 'ʃ', 'ʒ', 'χ', 'ɹ',
  'ŋ', 'ɸ', 'β', 'ʁ', 'ɦ', 'θ', 'ð',
  'ɪ', 'ɛ', 'æ', 'ʌ', 'ɑ', 'ɔ', 'ʊ', 'ɜ', 'ə', 'ɐ',
  'ẽ', 'ĩ', 'õ', 'ũ',
];

// Normalise tie-bar affricates to plain digraphs for lookup
function normAffricate(s) {
  return s
    .replace(/t[\u0361\u035c]ʃ/g, 'tʃ')
    .replace(/d[\u0361\u035c]ʒ/g, 'dʒ');
}

// Normalise nasal glides to their vowel equivalents for feature lookup
function normNasalGlide(token) {
  if (token === 'w\u0303') return 'ũ';
  if (token === 'j\u0303') return 'ĩ';
  if (token === 'ɐ\u0303') return 'ɐ̃';
  return token;
}

/**
 * Segment a Portuguese IPA string into individual phone tokens.
 * Strips stress marks and splits nasal/affricate digraphs.
 * @param {string} ipaStr
 * @returns {string[]}
 */
function ipaStringToPhones(ipaStr) {
  // Normalize tie-bar affricates
  let s = normAffricate(ipaStr);
  // Strip stress/boundary marks
  s = s.replace(/[ˈˌ·\u0320\u032a]/g, '');

  const result = [];
  let i = 0;
  while (i < s.length) {
    let matched = false;

    // Try multi-char tokens (longest first)
    for (const tok of IPA_MULTI_TOKENS) {
      if (s.startsWith(tok, i)) {
        result.push(normNasalGlide(tok));
        i += tok.length;
        matched = true;
        break;
      }
    }

    if (!matched) {
      const ch = s[i];
      // Skip combining diacritics that weren't caught above
      const cp = ch.codePointAt(0);
      if (cp >= 0x0300 && cp <= 0x036f) { i++; continue; }
      result.push(ch);
      i++;
    }
  }

  // Remove empty tokens
  return result.filter(Boolean);
}

// ─────────────────────────────────────────────────────────────────────────────
//  PHONETIC DISTANCE (single phone pair)
// ─────────────────────────────────────────────────────────────────────────────

const _consMaxCost = (() => {
  return Object.values(FEATURE_WEIGHTS).reduce((a, b) => a + b, 0);
})();

const _vowMaxCost = (() => {
  return Object.values(VOWEL_FEATURE_WEIGHTS).reduce((a, b) => a + b, 0);
})();

/**
 * Phonetic distance between two IPA phone tokens.
 * Returns a value in [0, 1] where 0 = identical, 1 = maximally different.
 * Consonant×vowel pairs return 1.0 (type mismatch).
 * @param {string} p1
 * @param {string} p2
 * @returns {number}
 */
function phoneticDistanceCross(p1, p2) {
  if (p1 === p2) return 0;

  const isC1 = p1 in CONSONANTS;
  const isV1 = p1 in VOWELS;
  const isC2 = p2 in CONSONANTS;
  const isV2 = p2 in VOWELS;

  // Consonant × Consonant
  if (isC1 && isC2) {
    const c1 = CONSONANTS[p1];
    const c2 = CONSONANTS[p2];
    let raw = 0;
    for (const f of Object.keys(FEATURE_WEIGHTS)) {
      if ((c1[f] ?? false) !== (c2[f] ?? false)) raw += FEATURE_WEIGHTS[f];
    }
    return raw / _consMaxCost;
  }

  // Vowel × Vowel
  if (isV1 && isV2) {
    const v1 = VOWELS[p1];
    const v2 = VOWELS[p2];
    let raw = 0;
    for (const f of Object.keys(VOWEL_FEATURE_WEIGHTS)) {
      if ((v1[f] ?? false) !== (v2[f] ?? false)) raw += VOWEL_FEATURE_WEIGHTS[f];
    }
    return raw / _vowMaxCost;
  }

  // Type mismatch (consonant vs vowel)
  return 1.0;
}

// ─────────────────────────────────────────────────────────────────────────────
//  DYNAMIC TIME WARPING
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Compute normalized DTW distance between two IPA phone sequences.
 * Normalization: divide by (len1 + len2) to keep scale independent of length.
 * @param {string[]} seq1
 * @param {string[]} seq2
 * @returns {number} value in [0, 1]
 */
function dtw(seq1, seq2) {
  if (!seq1.length && !seq2.length) return 0;
  if (!seq1.length || !seq2.length) return 1;

  const n = seq1.length;
  const m = seq2.length;
  const INF = Infinity;

  // Use two rows to save memory
  let prev = new Float32Array(m + 1).fill(INF);
  let curr = new Float32Array(m + 1).fill(INF);
  prev[0] = 0;

  for (let i = 1; i <= n; i++) {
    curr.fill(INF);
    curr[0] = INF;
    for (let j = 1; j <= m; j++) {
      const cost = phoneticDistanceCross(seq1[i - 1], seq2[j - 1]);
      curr[j] = cost + Math.min(prev[j], curr[j - 1], prev[j - 1]);
    }
    [prev, curr] = [curr, prev];
  }

  const rawDTW = prev[m];
  return rawDTW / (n + m);
}

// ─────────────────────────────────────────────────────────────────────────────
//  BATCH SCORING
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Map a normalized DTW cost to a similarity band name.
 * @param {number} cost  — DTW cost in [0, 1]
 * @returns {string}
 */
function costToBand(cost) {
  const sim = 1 - cost;
  if (sim >= 0.90) return 'sonância';
  if (sim >= 0.80) return 'quase';
  if (sim >= 0.65) return 'eco-forte';
  if (sim >= 0.50) return 'assonância';
  if (sim >= 0.35) return 'proximidade';
  return 'ritmo';
}

/**
 * Score all Portuguese candidates against an English word entry.
 *
 * @param {{ phones: string[], syllables: number }} enEntry
 *   — English word data from en-ipa.json (phones = ARPAbet without stress digits)
 * @param {Array<{ palavra: string, ipa: string, syllables: number, stress: number, accent: string, orthSylls: string[] }>} ptCandidates
 *   — Portuguese word entries from pt-ipa.json
 * @param {{ syllableWindow?: number, maxResults?: number }} [opts]
 * @returns {Array<{ palavra: string, ipa: string, syllables: number, stress: number, accent: string, orthSylls: string[], dtw: number, similarity: number, band: string }>}
 *   Sorted by ascending DTW cost (most similar first), limited to maxResults.
 */
function scoreWords(enEntry, ptCandidates, opts = {}) {
  const { syllableWindow = 1, maxResults = 200 } = opts;
  const enPhones = arpabetToPhones(enEntry.phones);
  const enSylCount = enEntry.syllables;

  const results = [];

  for (const pt of ptCandidates) {
    // Pre-filter by syllable count
    if (Math.abs(pt.syllables - enSylCount) > syllableWindow) continue;

    const ptPhones = ipaStringToPhones(pt.ipa);
    if (!ptPhones.length) continue;

    const cost = dtw(enPhones, ptPhones);
    results.push({
      palavra:   pt.palavra,
      ipa:       pt.ipa,
      syllables: pt.syllables,
      stress:    pt.stress,
      accent:    pt.accent,
      orthSylls: pt.orthSylls,
      dtw:       parseFloat(cost.toFixed(4)),
      similarity: parseFloat((1 - cost).toFixed(4)),
      band:      costToBand(cost),
    });
  }

  results.sort((a, b) => a.dtw - b.dtw);
  return results.slice(0, maxResults);
}

// ─────────────────────────────────────────────────────────────────────────────
//  EXPORTS  (browser global + CommonJS)
// ─────────────────────────────────────────────────────────────────────────────

const CrossPhoneticEngine = {
  arpabetToPhones,
  ipaStringToPhones,
  phoneticDistanceCross,
  dtw,
  scoreWords,
  costToBand,
  CONSONANTS,
  VOWELS,
  FEATURE_WEIGHTS,
  VOWEL_FEATURE_WEIGHTS,
};

if (typeof module !== 'undefined' && module.exports) {
  module.exports = CrossPhoneticEngine;
} else if (typeof window !== 'undefined') {
  window.CrossPhoneticEngine = CrossPhoneticEngine;
}
