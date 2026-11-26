/**
 * Intelligent Domain-Aware Spelling Corrector for Sakthi Sugars AI Assistant.
 * Automatically detects and corrects misspellings, typos, and phonetic errors
 * in natural language questions before query processing.
 */

// 1. Direct High-Frequency Misspelling Map
const TYPO_MAP = {
  // Farmers & Ryots
  "farmr": "farmer",
  "farmrs": "farmers",
  "famr": "farmer",
  "famers": "farmers",
  "framers": "farmers",
  "framr": "farmer",
  "farmeres": "farmers",
  "famer": "farmer",
  "growr": "grower",
  "growrs": "growers",
  "royt": "ryot",
  "royts": "ryots",
  "ryots": "ryots",
  "ryot": "ryot",

  // Crushed & Crushing
  "crsuhed": "crushed",
  "crusheed": "crushed",
  "crushd": "crushed",
  "curshing": "crushing",
  "crushng": "crushing",
  "chrushing": "crushing",
  "chrushed": "crushed",
  "crushin": "crushing",
  "crushedd": "crushed",
  "crushe": "crush",

  // Registration & Registered
  "registred": "registered",
  "regisred": "registered",
  "registed": "registered",
  "regestered": "registered",
  "regisered": "registered",
  "regstered": "registered",
  "regsitration": "registration",
  "registartion": "registration",
  "regisration": "registration",
  "regstraton": "registration",
  "registraton": "registration",

  // Division & Section
  "divison": "division",
  "divisons": "divisions",
  "divsion": "division",
  "divsions": "divisions",
  "divisonwise": "divisionwise",
  "divsionwise": "divisionwise",
  "divisoin": "division",
  "divisonal": "divisional",
  "divsional": "divisional",
  "secton": "section",
  "seciton": "section",
  "secion": "section",
  "sectionwse": "sectionwise",
  "sectonwise": "sectionwise",

  // Recovery & Production
  "recovry": "recovery",
  "recoverry": "recovery",
  "recovrey": "recovery",
  "recovary": "recovery",
  "prodction": "production",
  "prduction": "production",
  "produtcion": "production",
  "produciton": "production",

  // Variety & Yield
  "variet": "variety",
  "varietys": "varieties",
  "varities": "varieties",
  "varitey": "variety",
  "varients": "varieties",
  "yeild": "yield",
  "yeilds": "yields",
  "yeld": "yield",

  // Harvest & Ratoon
  "havest": "harvest",
  "harvst": "harvest",
  "havesting": "harvesting",
  "harvesing": "harvesting",
  "harvester": "harvester",
  "harvesters": "harvesters",
  "mechanis": "mechanised",
  "machanised": "mechanised",
  "mechanized": "mechanised",
  "ratooon": "ratoon",
  "raton": "ratoon",

  // Supply & Extent
  "suplied": "supplied",
  "supllied": "supplied",
  "suppy": "supply",
  "suplies": "supplies",
  "extnt": "extent",
  "extnet": "extent",
  "exent": "extent",
  "acers": "acres",
  "acrs": "acres",
  "tonnes": "tonnes",
  "tones": "tonnes",
  "tonns": "tonnes",

  // Factory Locations & Units
  "snr": "Sakthinagar",
  "sakthinagr": "Sakthinagar",
  "sakthnager": "Sakthinagar",
  "sakthinager": "Sakthinagar",
  "sga": "Sivaganga",
  "sivganga": "Sivaganga",
  "sivgnga": "Sivaganga",
  "shivaganga": "Sivaganga",
  "mod": "Modakurichi",
  "modakurchi": "Modakurichi",
  "modakurici": "Modakurichi",
  "modakuruchy": "Modakurichi",

  // Agricultural Inputs & Irrigation
  "irigation": "irrigation",
  "irrigatin": "irrigation",
  "borewel": "borewell",
  "borwell": "borewell",
  "borewels": "borewells",
  "fertilzer": "fertilizer",
  "fertlizer": "fertilizer",
  "fertilisers": "fertilizers",
  "subsidie": "subsidy",
  "subsdy": "subsidy",

  // Operations & Performance
  "acheivement": "achievement",
  "acheived": "achieved",
  "achievment": "achievement",
  "comparision": "comparison",
  "comaprison": "comparison",
  "compairson": "comparison",
  "weighmnt": "weighment",
  "weighmet": "weighment",
  "weighmnts": "weighments",
  "distilery": "distillery",
  "distillary": "distillery",
  "ethnol": "ethanol",
  "ethonol": "ethanol",
  "finacial": "financial",
  "fiancial": "financial",
  "diffrent": "different",
  "diferent": "different",
  "answerd": "answered",
  "answred": "answered",

  // Common Question & Grammar Typos
  "whare": "where",
  "wher": "where",
  "whcih": "which",
  "wich": "which",
  "wat": "what",
  "wht": "what",
  "peirod": "period",
  "peroid": "period",
  "betwen": "between",
  "btwn": "between",
  "prevous": "previous",
  "previuos": "previous",
  "previus": "previous",
  "currnt": "current",
  "curent": "current",
  "avrage": "average",
  "averge": "average",
  "totaly": "total",
  "totall": "total",
  "histry": "history",
  "histor": "history",
  "brakup": "breakup",
  "brekdown": "breakdown",
  "villag": "village",
  "vilages": "villages",
  "vilage": "village"
};

// 2. Authoritative Domain Vocabulary for Levenshtein Distance Matching
const DOMAIN_VOCABULARY = [
  "farmer", "farmers", "registered", "registration", "crushed", "crushing",
  "division", "divisions", "divisionwise", "section", "sections", "sectionwise",
  "recovery", "production", "variety", "varieties", "extent", "yield",
  "harvest", "harvesting", "mechanised", "ratoon", "plant", "supply",
  "supplied", "tonnes", "acres", "weighment", "season", "seasons",
  "Sakthinagar", "Sivaganga", "Modakurichi", "distillery", "ethanol",
  "fertilizer", "irrigation", "borewell", "subsidy", "achievement",
  "comparison", "financial", "average", "current", "previous", "villages"
];

/**
 * Calculates Levenshtein Distance between two strings.
 */
function levenshteinDistance(a, b) {
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;

  const row = [];
  for (let i = 0; i <= b.length; i++) {
    row[i] = i;
  }

  for (let i = 1; i <= a.length; i++) {
    let prev = i;
    for (let j = 1; j <= b.length; j++) {
      let val;
      if (a[i - 1] === b[j - 1]) {
        val = row[j - 1];
      } else {
        val = Math.min(row[j - 1] + 1, Math.min(prev + 1, row[j] + 1));
      }
      row[j - 1] = prev;
      prev = val;
    }
    row[b.length] = prev;
  }
  return row[b.length];
}

/**
 * Finds the closest domain vocabulary word if edit distance is within tolerance.
 */
function findClosestDomainWord(word) {
  const lower = word.toLowerCase();
  if (lower.length < 4) return null;
  // Ignore purely numeric or variety codes like 86032
  if (/^\d+$/.test(lower)) return null;

  let bestMatch = null;
  let minDistance = Infinity;

  for (const vocab of DOMAIN_VOCABULARY) {
    const vocabLower = vocab.toLowerCase();
    const maxAllowedDist = lower.length >= 7 ? 2 : 1;
    const dist = levenshteinDistance(lower, vocabLower);

    if (dist <= maxAllowedDist && dist < minDistance) {
      minDistance = dist;
      bestMatch = vocab;
    }
  }

  return bestMatch;
}

/**
 * Main Auto-Correct function for user query strings.
 * Returns an object: {
 *   correctedText: string,
 *   hasCorrections: boolean,
 *   corrections: Array<{ original: string, corrected: string }>
 * }
 */
export function correctSpelling(queryText) {
  if (!queryText || typeof queryText !== "string") {
    return { correctedText: "", hasCorrections: false, corrections: [] };
  }

  const corrections = [];

  // Match words preserving punctuation boundaries
  const correctedText = queryText.replace(/\b([a-zA-Z0-9_\-]+)\b/g, (match) => {
    const lower = match.toLowerCase();

    // Preserve numbers, years, and specific codes like 86032, 1110, 9356
    if (/^\d+$/.test(match)) {
      return match;
    }

    // Preserve standard unit formats like unit1 -> Unit 1
    const unitMatch = lower.match(/^unit([123])$/);
    if (unitMatch) {
      const fixed = `Unit ${unitMatch[1]}`;
      corrections.push({ original: match, corrected: fixed });
      return fixed;
    }

    // 1. Direct typo dictionary check
    if (TYPO_MAP[lower]) {
      const fixed = TYPO_MAP[lower];
      if (fixed.toLowerCase() !== lower) {
        corrections.push({ original: match, corrected: fixed });
        return fixed;
      }
    }

    // 2. Fuzzy Levenshtein match against domain vocabulary
    const closest = findClosestDomainWord(match);
    if (closest && closest.toLowerCase() !== lower) {
      corrections.push({ original: match, corrected: closest });
      return closest;
    }

    return match;
  });

  return {
    correctedText,
    hasCorrections: corrections.length > 0,
    corrections,
  };
}

