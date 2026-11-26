import re
import logging

logger = logging.getLogger(__name__)


def generate_chat_title_rules(question: str) -> str | None:
    """
    Deterministic rule-based title extraction for Sakthi Sugars operational domains.
    Returns 2-5 word clean Title Case string, or None if no specific pattern matched.
    """
    if not question or not isinstance(question, str):
        return None

    q = question.strip()
    q_lower = q.lower()

    # 1. Variety, Age, Yield
    if "age" in q_lower and "variety" in q_lower:
        return "Variety & Cane Age Analysis"
    if ("how to calculate" in q_lower or "calculate" in q_lower) and "age" in q_lower:
        return "Cane Age Calculation"
    if "variety" in q_lower and "yield" in q_lower:
        return "Variety & Yield Analysis"
    if "age" in q_lower and ("crush" in q_lower or "cane" in q_lower):
        return "Cane Age Breakdown"

    # 2. Ryots / Farmers & Drip Irrigation
    if "large ryot" in q_lower and "drip" in q_lower:
        return "Large Ryots with Drip"
    if "small ryot" in q_lower and "drip" in q_lower:
        return "Small Ryots without Drip"
    if "ryot" in q_lower and "drip" in q_lower:
        return "Ryot Drip Facility Analysis"

    # 3. Mechanised Harvesting
    if "mechanis" in q_lower or "harvester" in q_lower:
        return "Mechanised Harvesting Fields"
    if "harvest" in q_lower and ("date" in q_lower or "progress" in q_lower or "status" in q_lower):
        return "Harvest Progress Tracking"

    # 4. Farmers registered by Unit / Division
    if any(k in q_lower for k in ["farmer", "ryot", "grower"]):
        unit_match = re.search(r"unit\s*([123])", q_lower)
        if unit_match:
            return f"Unit {unit_match.group(1)} Registered Farmers"
        if "sakthinagar" in q_lower or "snr" in q_lower:
            return "Sakthinagar Farmers"
        if "sivaganga" in q_lower or "sga" in q_lower:
            return "Sivaganga Farmers"
        if "modakurichi" in q_lower or "mod" in q_lower:
            return "Modakurichi Farmers"
        if "division" in q_lower:
            return "Division-wise Farmers"
        return "Registered Farmers Directory"

    # 5. Recovery Rate
    if "recovery" in q_lower:
        year_match = re.search(r"\b(20\d{2})\b", q_lower)
        if year_match:
            return f"{year_match.group(1)} Sugar Recovery Rate"
        return "Sugar Recovery Analysis"

    # 6. Sugar Production
    if "sugar production" in q_lower or ("sugar" in q_lower and "production" in q_lower):
        year_match = re.search(r"\b(20\d{2})\b", q_lower)
        if year_match:
            return f"{year_match.group(1)} Sugar Production"
        return "Sugar Production Analysis"

    # 7. Cane Crushing
    if "crush" in q_lower:
        year_match = re.search(r"\b(20\d{2})\b", q_lower)
        unit_match = re.search(r"unit\s*([123])", q_lower)
        prefix = f"Unit {unit_match.group(1)} " if unit_match else ""
        if year_match:
            return f"{prefix}{year_match.group(1)} Cane Crushing"
        return f"{prefix}Cane Crushing Analysis".strip()

    # 8. Sectionwise / Divisionwise figures
    if "sectionwise" in q_lower or "section" in q_lower:
        fy_match = re.search(r"fy\s*(\d{2,4}[-–]\d{2,4})", q_lower)
        if fy_match:
            return f"FY {fy_match.group(1).upper()} Section Figures"
        return "Section-wise Figures"

    # 9. Ethanol / Distillery
    if "ethanol" in q_lower or "distillery" in q_lower:
        return "Ethanol & Distillery Operations"

    # 10. Power / Co-gen
    if "power" in q_lower or "cogen" in q_lower or "grid" in q_lower:
        return "Co-gen Power Export"

    # 11. Water Resources & Irrigation
    if "water" in q_lower or "irrigation" in q_lower or "borewell" in q_lower:
        return "Water Resources & Irrigation"

    # 12. Plant Spacing / Field Operations
    if "spacing" in q_lower or "plant spacing" in q_lower:
        return "Plant Spacing Analysis"

    # 13. Registration Area / Acreage
    if "balance area" in q_lower or "registered area" in q_lower or "acreage" in q_lower:
        return "Registered Cane Acreage"

    return None


def generate_chat_title(question: str, qwen_service=None) -> str:
    """
    Generate a concise, ChatGPT-style 2-5 word topic title for the conversation.
    1. Checks deterministic business domain rules (0ms).
    2. Falls back to fast Qwen LLM summarization.
    3. Strips question prefixes as final fallback.
    """
    if not question or not isinstance(question, str):
        return "Sakthi Sugars Chat"

    # 1. Domain rules first
    rule_title = generate_chat_title_rules(question)
    if rule_title:
        return rule_title

    # 2. Try fast Qwen LLM summarization if service is provided
    if qwen_service:
        try:
            prompt = (
                f"Summarize this query into a concise 2 to 4 word topic title for a chat sidebar.\n"
                f"Output ONLY the title in Title Case, without quotes, without punctuation, without 'Question about':\n\n"
                f"Query: {question.strip()}"
            )
            resp = qwen_service.chat(prompt=prompt, temperature=0.0, max_tokens=15)
            cleaned = resp.strip().strip('"').strip("'").strip(".").strip()
            # Verify length
            words = cleaned.split()
            if 1 <= len(words) <= 5 and not any(w.lower() in ["query", "question", "summary"] for w in words):
                return cleaned.title()
        except Exception as exc:
            logger.debug(f"LLM chat title generation skipped: {exc}")

    # 3. Clean fallback: strip common question starter words
    cleaned = re.sub(
        r"^(who are all the|who are the|who is|what is the|what are the|what is|what are|what|which|get me the|get me|show me the|show me|give me a|give a|give|tell me about|how to calculate|how to|how|find the|find|list all|list|can you please|can you|please)\s+",
        "",
        question.strip(),
        flags=re.IGNORECASE
    ).strip()

    # Strip trailing punctuation
    cleaned = re.sub(r"[?!.,;:\s]+$", "", cleaned).strip()

    words = cleaned.split()
    if len(words) > 4:
        cleaned = " ".join(words[:4])

    if not cleaned:
        return "Sakthi Sugars Query"

    return cleaned.title()
