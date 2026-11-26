"""
Domain-Aware Spelling Corrector for Sakthi Sugars AI Assistant.
Automatically fixes typos and misspellings in sugarcane, factory, and agricultural queries.
"""

import re
from typing import Tuple, List, Dict

TYPO_MAP: Dict[str, str] = {
    # Farmers & Ryots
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

    # Crushed & Crushing
    "crsuhed": "crushed",
    "crusheed": "crushed",
    "crushd": "crushed",
    "curshing": "crushing",
    "crushng": "crushing",
    "chrushing": "crushing",
    "chrushed": "crushed",
    "crushin": "crushing",
    "crushedd": "crushed",

    # Registration & Registered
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

    # Division & Section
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

    # Recovery & Production
    "recovry": "recovery",
    "recoverry": "recovery",
    "recovrey": "recovery",
    "recovary": "recovery",
    "prodction": "production",
    "prduction": "production",
    "produtcion": "production",
    "produciton": "production",

    # Variety & Yield
    "variet": "variety",
    "varietys": "varieties",
    "varities": "varieties",
    "varitey": "variety",
    "varients": "varieties",
    "yeild": "yield",
    "yeilds": "yields",
    "yeld": "yield",

    # Harvest & Ratoon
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

    # Supply & Extent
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

    # Units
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

    # Agriculture Inputs
    "irigation": "irrigation",
    "irrigatin": "irrigation",
    "borewel": "borewell",
    "borwell": "borewell",
    "fertilzer": "fertilizer",
    "fertlizer": "fertilizer",
    "subsdy": "subsidy",

    # General Business & Analytics
    "acheivement": "achievement",
    "acheived": "achieved",
    "achievment": "achievement",
    "comparision": "comparison",
    "comaprison": "comparison",
    "weighmnt": "weighment",
    "weighmet": "weighment",
    "distilery": "distillery",
    "ethnol": "ethanol",
    "finacial": "financial",
    "diffrent": "different",
    "answerd": "answered",
    "peirod": "period",
    "peroid": "period",
    "betwen": "between",
    "prevous": "previous",
    "previuos": "previous",
    "currnt": "current",
    "avrage": "average",
    "villag": "village",
    "vilages": "villages",
}

DOMAIN_VOCABULARY = [
    "farmer", "farmers", "registered", "registration", "crushed", "crushing",
    "division", "divisions", "divisionwise", "section", "sections", "sectionwise",
    "recovery", "production", "variety", "varieties", "extent", "yield",
    "harvest", "harvesting", "mechanised", "ratoon", "supply", "supplied",
    "tonnes", "acres", "weighment", "season", "seasons", "Sakthinagar",
    "Sivaganga", "Modakurichi", "distillery", "ethanol", "fertilizer",
    "irrigation", "borewell", "subsidy", "achievement", "comparison",
    "average", "current", "previous", "villages"
]


def _levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def correct_query_spelling(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    Corrects spelling mistakes in a question.
    Returns (corrected_text, list_of_corrections)
    """
    if not text or not isinstance(text, str):
        return text, []

    corrections = []

    def replace_word(m: re.Match) -> str:
        word = m.group(1)
        lower = word.lower()

        # Preserve numbers and variety codes like 86032
        if lower.isdigit():
            return word

        # Unit formats like unit1 -> Unit 1
        unit_m = re.match(r"^unit([123])$", lower)
        if unit_m:
            fixed = f"Unit {unit_m.group(1)}"
            corrections.append({"original": word, "corrected": fixed})
            return fixed

        # 1. Direct typo map
        if lower in TYPO_MAP:
            fixed = TYPO_MAP[lower]
            if fixed.lower() != lower:
                corrections.append({"original": word, "corrected": fixed})
                return fixed

        # 2. Fuzzy match against vocabulary
        if len(lower) >= 4:
            max_dist = 2 if len(lower) >= 7 else 1
            best_match = None
            min_dist = 999
            for v in DOMAIN_VOCABULARY:
                d = _levenshtein(lower, v.lower())
                if d <= max_dist and d < min_dist:
                    min_dist = d
                    best_match = v

            if best_match and best_match.lower() != lower:
                corrections.append({"original": word, "corrected": best_match})
                return best_match

        return word

    corrected = re.sub(r"\b([a-zA-Z0-9_\-]+)\b", replace_word, text)
    return corrected, corrections

