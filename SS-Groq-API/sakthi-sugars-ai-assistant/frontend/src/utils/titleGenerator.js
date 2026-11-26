/**
 * Smart ChatGPT-style Conversation Title Generator for Sakthi Sugars AI Assistant.
 * Transforms natural language questions into concise, meaningful 2-4 word topic titles.
 */

export function generateChatTitle(question) {
  if (!question || typeof question !== "string") {
    return "New Chat";
  }

  const q = question.trim();
  const qLower = q.toLowerCase();

  // 1. Variety, Age, Yield Slabs
  if (qLower.includes("age") && qLower.includes("variety")) {
    return "Variety & Cane Age Analysis";
  }
  if ((qLower.includes("how to calculate") || qLower.includes("calculate")) && qLower.includes("age")) {
    return "Cane Age Calculation";
  }
  if (qLower.includes("variety") && qLower.includes("yield")) {
    return "Variety & Yield Analysis";
  }
  if (qLower.includes("age") && (qLower.includes("crush") || qLower.includes("cane"))) {
    return "Cane Age Breakdown";
  }

  // 2. Ryots / Farmers & Drip Irrigation
  if (qLower.includes("large ryot") && qLower.includes("drip")) {
    return "Large Ryots with Drip";
  }
  if (qLower.includes("small ryot") && qLower.includes("drip")) {
    return "Small Ryots without Drip";
  }
  if (qLower.includes("ryot") && qLower.includes("drip")) {
    return "Ryot Drip Facility Analysis";
  }

  // 3. Mechanised Harvesting
  if (qLower.includes("mechanis") || qLower.includes("harvester")) {
    return "Mechanised Harvesting Fields";
  }
  if (qLower.includes("harvest") && (qLower.includes("progress") || qLower.includes("status"))) {
    return "Harvest Progress Tracking";
  }

  // 4. Farmers registered by Unit / Division
  if (qLower.includes("farmer") || qLower.includes("ryot") || qLower.includes("grower")) {
    const unitMatch = qLower.match(/unit\s*([123])/i);
    if (unitMatch) {
      return `Unit ${unitMatch[1]} Registered Farmers`;
    }
    if (qLower.includes("sakthinagar") || qLower.includes("snr")) {
      return "Sakthinagar Farmers";
    }
    if (qLower.includes("sivaganga") || qLower.includes("sga")) {
      return "Sivaganga Farmers";
    }
    if (qLower.includes("modakurichi") || qLower.includes("mod")) {
      return "Modakurichi Farmers";
    }
    if (qLower.includes("division")) {
      return "Division-wise Farmers";
    }
    return "Registered Farmers Directory";
  }

  // 5. Sugar Recovery Rate
  if (qLower.includes("recovery")) {
    const yearMatch = qLower.match(/\b(20\d{2})\b/);
    if (yearMatch) {
      return `${yearMatch[1]} Sugar Recovery Rate`;
    }
    return "Sugar Recovery Analysis";
  }

  // 6. Sugar Production
  if (qLower.includes("sugar production") || (qLower.includes("sugar") && qLower.includes("production"))) {
    const yearMatch = qLower.match(/\b(20\d{2})\b/);
    if (yearMatch) {
      return `${yearMatch[1]} Sugar Production`;
    }
    return "Sugar Production Analysis";
  }

  // 7. Cane Crushing
  if (qLower.includes("crush")) {
    const yearMatch = qLower.match(/\b(20\d{2})\b/);
    const unitMatch = qLower.match(/unit\s*([123])/i);
    const prefix = unitMatch ? `Unit ${unitMatch[1]} ` : "";
    if (yearMatch) {
      return `${prefix}${yearMatch[1]} Cane Crushing`;
    }
    return `${prefix}Cane Crushing Analysis`.trim();
  }

  // 8. Sectionwise / Divisionwise figures
  if (qLower.includes("sectionwise") || qLower.includes("section")) {
    const fyMatch = qLower.match(/fy\s*(\d{2,4}[-–]\d{2,4})/i);
    if (fyMatch) {
      return `FY ${fyMatch[1].toUpperCase()} Section Figures`;
    }
    return "Section-wise Figures";
  }

  // 9. Ethanol / Distillery
  if (qLower.includes("ethanol") || qLower.includes("distillery")) {
    return "Ethanol & Distillery Operations";
  }

  // 10. Power / Co-gen
  if (qLower.includes("power") || qLower.includes("cogen") || qLower.includes("grid")) {
    return "Co-gen Power Export";
  }

  // 11. Water Resources & Irrigation
  if (qLower.includes("water") || qLower.includes("irrigation") || qLower.includes("borewell")) {
    return "Water Resources & Irrigation";
  }

  // 12. Plant Spacing / Field Operations
  if (qLower.includes("spacing")) {
    return "Plant Spacing Analysis";
  }

  // 13. Registration Area / Acreage
  if (qLower.includes("balance area") || qLower.includes("registered area") || qLower.includes("acreage")) {
    return "Registered Cane Acreage";
  }

  // 14. Strip leading question phrases (who, what, how, get me, show me, etc.)
  let cleaned = q.replace(
    /^(who are all the|who are the|who is|what is the|what are the|what is|what are|what|which|get me the|get me|show me the|show me|give me a|give a|give|tell me about|how to calculate|how to|how|find the|find|list all|list|can you please|can you|please)\s+/i,
    ""
  ).trim();

  // Strip trailing punctuation
  cleaned = cleaned.replace(/[?!.,;:\s]+$/, "").trim();

  const words = cleaned.split(/\s+/).filter(Boolean);
  if (words.length > 4) {
    cleaned = words.slice(0, 4).join(" ");
  }

  if (!cleaned) {
    return "Sakthi Sugars Query";
  }

  // Title Case words
  return cleaned
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}
