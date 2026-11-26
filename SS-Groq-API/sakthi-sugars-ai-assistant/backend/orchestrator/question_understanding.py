import json
import logging
import re
from typing import Any, Optional

from business.filter_service import filter_resolution_service
from business.knowledge import is_recovery_rate_question
from history.conversation_state import ConversationState
from llm.qwen_service import QwenService

logger = logging.getLogger(__name__)

def get_understanding_system_prompt() -> str:
    """
    Dynamically generates the understanding system prompt by fetching active
    weighment seasons, registration seasons, and factory units from the live database.
    Historical sugar recovery rates remain authoritative from Knowledge Base.
    """
    # 1. Fetch dynamic crushing seasons
    try:
        w_seasons = [str(s["value"]) for s in filter_resolution_service.get_seasons("cane_crushing") if isinstance(s.get("value"), int)]
        w_str = ", ".join(sorted(w_seasons))
        w_latest = max(w_seasons) if w_seasons else "2025"
    except Exception:
        w_str = "2023, 2024, 2025"
        w_latest = "2025"

    # 2. Fetch dynamic registration seasons
    try:
        r_seasons = [str(s["value"]) for s in filter_resolution_service.get_seasons("cane_registration") if isinstance(s.get("value"), int)]
        r_str = ", ".join(sorted(r_seasons))
        r_latest = max(r_seasons) if r_seasons else "2026"
    except Exception:
        r_str = "2022, 2023, 2024, 2025, 2026"
        r_latest = "2026"

    # 3. Fetch dynamic units
    try:
        units = filter_resolution_service.get_units()
        u_parts = [f"'{u['code']}' ({u['label']})" for u in units if not u.get("is_all")]
        units_str = ", ".join(u_parts)
    except Exception:
        units_str = "'SNR' (Unit 1 — Sakthinagar), 'SGA' (Unit 2 — Sivaganga), 'MOD' (Unit 4 — Modakurichi)"

    return f"""You are the Senior Question Understanding and Conversation Context component for the Sakthi Sugars AI Assistant.
Analyze the user's input in the context of previous conversation history and active state.

DATABASE METADATA & FACTS (DYNAMIC LIVE DB):
- Available Weighment Seasons (Cane Crushing & Cane Supply): {w_str}. Latest completed season: {w_latest}.
- Available Cane Registration Seasons: {r_str}. Latest season: {r_latest}.
- Annual Report Recovery Rates: 2021 (8.96%), 2022 (9.34%), 2023 (9.41%), 2024 (8.96%), 2025 (8.18%), 2026 (7.91%).
- Units: {units_str}.

BUSINESS DOMAINS:
- cane_crushing: dbo.mis_cms_weighment (cane crushing, factory supply, NetWeight, WeighmentDate, wgt_season).
- plotwise_supply: dbo.MIS_CMS_Plotwise_Supply (plot yield per acre, Extent, Crushed_Qty, Total_Qty, FarmerNo, Farmer_name).
- cane_registration: dbo.MIS_CMS_Registration (registered extent, variety, PlantRatoon, drip, loans).
- cane_balance_area: dbo.MIS_CMS_Registration (unharvested standing crop where PlotOverDate = '1900-01-01' or > GETDATE()).
- closing_area_and_farmer_stats: dbo.MIS_CMS_FARMER_COUNT_DATA1 (closing_extent, active farmers, discontinued farmers).
- farmer_history: dbo.MIS_CMS_Plotwise_Supply & dbo.mis_cms_weighment (multi-season supply, plot history, plots without supply).
- plot_disposal_loss: dbo.MIS_CMS_Plot_DisposalExtent (perished cane, cut for setts, local crushing, odextent).
- transport_logistics: dbo.mis_cms_weighment (vehicles, vehtype, diesel, cutting rate, transport rate, burnt cane).
- mechanized_harvesting: Harvester_flag = 'H', PlantSpacing >= 4.5 ft.
- rainfall_weather: dbo.MIS_Rainfall_data (DocumentDate, season).
- target_vs_achievement: dbo.MIS_CMS_Target_data.
- historical_sugar_recovery_rate: Knowledge Base only (2021-2025). is_database_query=false.
- general: Greetings, capability questions. is_database_query=false.

CLARIFICATION RULES (CRITICAL):
1. Detect whether the question lacks an essential parameter needed to produce an accurate, reliable result:
   - "Show year-wise cane crushing" -> Missing period/year range. Clarification: "Which period would you like to analyse: all available years ({w_str}), the last five years, or a specific year range?"
   - "Show cane supply" -> Missing season/comparison. Clarification: "Would you like the total cane supply for the current season ({w_latest}), a specific season ({w_str}), or a year-wise comparison?"
   - "Show farmer history" / "Plot history of farmer" -> Missing farmer identifier. Clarification: "Please provide the farmer number (Ryot No) or farmer name to view their history."
   - "Compare cane crushing across units" (without season) -> Missing season. Clarification: "Which season should I use for comparing cane crushing across units? (e.g., current season {w_latest}, or a comparison?)"
2. DO NOT ask for clarification if the user ALREADY provided the essential parameters or asked a direct query!
   - "How many farmers are registered in Unit 1?" -> Specified unit (Unit 1 / SNR). requires_clarification=false.
   - "List the divisions in Unit 1" -> Informational database query. requires_clarification=false.
   - "How many registered farmers in each division?" -> Grouped aggregation query. requires_clarification=false.
   - "Show cane crushing for 2025" -> Period is specified (2025). requires_clarification=false.
   - "Show total cane crushing in June 2025" -> Specified. requires_clarification=false.
   - "Show crushing by division for 2024" -> Specified. requires_clarification=false.
   - "Compare cane crushing between 2024 and 2025" -> Specified. requires_clarification=false.
   - "Show historical cane supply for farmer 64534" -> Specified. requires_clarification=false.
   - "Show current balance area" -> Permitted default to latest season. requires_clarification=false.
3. CONTEXT-AWARE FOLLOW-UPS:
   - If the user asks a follow-up referring to prior context (e.g., "Now show it by division", "Compare that with 2024", "Only Unit 1", "What about July?"):
     Resolve "it" or the modifier using prior entities to construct a complete, standalone `contextualized_question`.
     requires_clarification=false.
4. PENDING CLARIFICATION RESPONSE:
   - If the previous turn asked a clarification and the user is answering (e.g., "From 2023 to 2025", "2025", "Current season", "Farmer 64534"):
     Combine the original question with the user's answer into a complete standalone `contextualized_question`.
     requires_clarification=false.
5. STRICT ENTITY & UNIT RULES (NEVER ASSUME 'SNR'):
   - Units are: 'SNR' (Sakthinagar / Unit 1), 'SGA' (Sivaganga / Unit 2), 'MOD' (Modakurichi / Unit 4).
   - NEVER automatically assume or extract 'unit': 'SNR' unless the user EXPLICITLY wrote Sakthinagar, Unit 1, or SNR!
   - '3 UNITS' DISAMBIGUATION:
     * If the user says '3 units', 'all 3 units', 'across 3 units', 'for 3 units', or '- 3 units', this means ALL THREE factory units ('SNR', 'SGA', 'MOD').
     * It is an enterprise scope across all units, NOT a filter for 'Unit 4' / 'MOD'!
     * Set "dimensions": ["unit"] (and "dimensions": ["unit", "section"] if section is also requested).
     * Set "extracted_filters": {{"unit": null}} (or "unit": ["SNR", "SGA", "MOD"]).
     * DO NOT set "extracted_filters": {{"unit": "MOD"}} or {{"unit": "Unit 4"}}!
   - ONLY set 'unit': 'MOD' when the user explicitly writes 'Unit 4', 'Unit 3', 'Unit-4', or 'Modakurichi' as a single specific factory branch!
   - If the user says 'unit', 'by unit', 'across units', or mentions 'unit' as an attribute to output (e.g. 'sectionwise figures - unit'), set "dimensions": ["unit"] and KEEP "extracted_filters": {{"unit": null}}. DO NOT filter to a single unit!
   - If a new business question does NOT reference a unit, DO NOT carry forward a previous unit filter!

OUTPUT STRICTLY A VALID JSON OBJECT:
{{
  "is_database_query": true/false,
  "requires_clarification": true/false,
  "missing_parameter": "season" | "period" | "farmer_identifier" | "unit" | null,
  "clarification_question": "Concise clarification question with real DB options" | null,
  "intent": "Short intent description",
  "contextualized_question": "Fully resolved standalone question incorporating history or clarification answer",
  "business_domain": "cane_crushing" | "plotwise_supply" | "cane_registration" | "cane_balance_area" | "closing_area_and_farmer_stats" | "farmer_history" | "plot_disposal_loss" | "transport_logistics" | "mechanized_harvesting" | "target_vs_achievement" | "rainfall_weather" | "historical_sugar_recovery_rate" | "general",
  "extracted_filters": {{
    "season": int | list[int] | null,
    "unit": string | list[string] | null,
    "division": string | null,
    "farmer_no": string | null,
    "extent_min": float | null,
    "month": string | int | null
  }},
  "dimensions": ["division"] | ["month"] | ["season"] | ["unit"] | [],
  "general_response": "Response if is_database_query is false and requires_clarification is false, else null"
}}"""

# Global fallback for static import compatibility
UNDERSTANDING_SYSTEM_PROMPT = get_understanding_system_prompt()

class QuestionUnderstandingService:
    """
    Understands user intent, handles conversational follow-ups,
    detects missing essential parameters for automatic clarification,
    and extracts business entities.
    """

    def __init__(self, qwen_service: QwenService):
        self.qwen_service = qwen_service

    def understand(
        self,
        question: str,
        conversation_context: list[dict[str, Any]] | None = None,
        conversation_state: Optional[ConversationState] = None,
        query_object: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Analyze the question, resolve context if follow-up, or trigger clarification if ambiguous.
        """
        q_clean = question.strip()
        if not q_clean:
            return {
                "is_database_query": False,
                "requires_clarification": False,
                "missing_parameter": None,
                "clarification_question": None,
                "intent": "Empty Input",
                "contextualized_question": "",
                "business_domain": "general",
                "extracted_filters": {},
                "dimensions": [],
                "general_response": "Please enter a question or request related to Sakthi Sugars business data.",
            }

        # Check for simple short greetings
        greetings = {
            "hi", "hello", "hey", "good morning", "good afternoon", "good evening",
            "who are you", "what can you do", "help", "hello, how are you", "hello how are you", "how are you"
        }
        q_norm = q_clean.lower().rstrip("!?.")

        if q_norm in greetings:
            return {
                "is_database_query": False,
                "requires_clarification": False,
                "missing_parameter": None,
                "clarification_question": None,
                "intent": "Greeting / Capability Query",
                "contextualized_question": q_clean,
                "business_domain": "general",
                "extracted_filters": {},
                "dimensions": [],
                "general_response": (
                    "Hello! I am the Sakthi Sugars AI Assistant. "
                    "I can help you analyze Sakthi Sugars business data including "
                    "cane crushing, weighment records, plotwise cane supply, farmer history, "
                    "standing crop balance area, active farmer counts, and seasonal reports. "
                    "How can I assist you today?"
                ),
            }

        # 1. Evaluate with Dynamic Business Filter Resolution Service
        active_filters = conversation_state.active_filters if conversation_state else {}
        state_dimensions = conversation_state.dimensions if conversation_state else []
        pending = conversation_state.pending_clarification if conversation_state else None
        last_q = conversation_state.last_question if conversation_state else None
        last_dom = conversation_state.last_domain if conversation_state else None

        filter_eval = filter_resolution_service.evaluate_question(
            question=q_clean,
            active_filters=active_filters,
            dimensions=state_dimensions,
            pending_clarification=pending,
            last_question=last_q,
            last_domain=last_dom,
        )

        if filter_eval.get("requires_clarification"):
            filter_eval["is_database_query"] = True
            filter_eval["business_domain"] = last_dom or "cane_crushing"
            return filter_eval

        # If user was answering a pending clarification or it resolved a direct follow-up:
        if pending or (filter_eval.get("intent") in [
            "Resolved Division Selection", "Resolved Season Selection", 
            "Resolved Financial Year Selection", "Resolved Month Selection", 
            "Resolved Farmer Identifier", "Resolved Clarification",
            "Division Breakdown Follow-Up", "Division Filter Follow-Up", 
            "Season Switch Follow-Up", "All Divisions Follow-Up"
        ]):
            filter_eval["is_database_query"] = True
            filter_eval["business_domain"] = last_dom or "cane_crushing"
            return filter_eval

        # If it's a comprehensive request (like "Show cane crushing for all divisions"):
        if filter_eval.get("intent") == "Comprehensive Aggregation Query":
            filter_eval["is_database_query"] = True
            filter_eval["business_domain"] = last_dom or "cane_crushing"
            return filter_eval

        # Fast-path for Direct Business Queries (bypasses 1.5s LLM roundtrip, 0 tokens)
        if filter_eval.get("intent") == "Direct Business Query" and not filter_eval.get("requires_clarification"):
            q_lower = q_clean.lower()
            if is_recovery_rate_question(q_clean):
                filter_eval["is_database_query"] = False
                filter_eval["business_domain"] = "historical_sugar_recovery_rate"
                return filter_eval

            dom = "cane_crushing"
            if any(k in q_lower for k in ["yield", "crushed_qty", "plotwise"]):
                dom = "plotwise_supply"
            elif any(k in q_lower for k in ["balance area", "bal_extent", "standing crop", "unharvested"]):
                dom = "cane_balance_area"
            elif any(k in q_lower for k in ["closing area", "closing extent", "farmer count"]):
                dom = "closing_area_and_farmer_stats"
            elif any(k in q_lower for k in ["registered", "registration", "acreage", "planted", "acres of sugar"]):
                dom = "cane_registration"
            elif any(k in q_lower for k in ["farmer", "ryot", "grower"]):
                dom = "farmer_history"
            elif any(k in q_lower for k in ["rain", "weather", "rainfall"]):
                dom = "rainfall_weather"
            elif any(k in q_lower for k in ["disposal", "perished", "crop loss"]):
                dom = "plot_disposal_loss"

            filter_eval["is_database_query"] = True
            filter_eval["business_domain"] = dom
            return filter_eval

        # Prepare context prompt (compact turns without heavy tabular markdown)
        context_str = "None"
        if conversation_context:
            context_turns = []
            for turn in conversation_context[-4:]:
                role = turn.get('role', 'user').upper()
                content = turn.get('content', '')
                if role == "ASSISTANT" and len(content) > 250:
                    content = content[:250] + "..."
                context_turns.append(f"{role}: {content}")
            context_str = "\n".join(context_turns)

        state_str = "None"
        pending_clarification = None
        if conversation_state:
            state_dict = conversation_state.to_dict()
            pending_clarification = conversation_state.pending_clarification
            state_str = json.dumps(
                {
                    "active_filters": state_dict.get("active_filters"),
                    "primary_measure": state_dict.get("primary_measure"),
                    "dimensions": state_dict.get("dimensions"),
                    "last_question": state_dict.get("last_question"),
                    "last_domain": state_dict.get("last_domain"),
                    "pending_clarification": pending_clarification,
                },
                indent=2,
            )

        prompt = f"""
ACTIVE CONVERSATION STATE:
{state_str}

DETERMINISTIC QUERY OBJECT:
{json.dumps(query_object, ensure_ascii=False) if query_object else "None"}

RECENT CONVERSATION HISTORY:
{context_str}

CURRENT USER MESSAGE:
"{q_clean}"

Use the deterministic query object as authoritative for scope, metric, filters, and dimensions. Resolve conversational context without changing those facts. Analyze the user message according to clarification rules and context resolution rules. Output strictly a JSON object:
"""

        try:
            response = self.qwen_service.chat(
                prompt=prompt,
                system_prompt=get_understanding_system_prompt(),
                temperature=0.0,
                max_tokens=300,
            )

            clean_resp = response.strip()
            if clean_resp.startswith("```json"):
                clean_resp = clean_resp[len("```json"):].strip()
            elif clean_resp.startswith("```"):
                clean_resp = clean_resp[len("```"):].strip()
            if clean_resp.endswith("```"):
                clean_resp = clean_resp[:-3].strip()

            first_brace = clean_resp.find("{")
            last_brace = clean_resp.rfind("}")
            if first_brace != -1 and last_brace != -1:
                clean_resp = clean_resp[first_brace:last_brace + 1]

            data = json.loads(clean_resp)

            # Ensure essential keys exist
            if "contextualized_question" not in data or not data["contextualized_question"]:
                data["contextualized_question"] = q_clean
            if "requires_clarification" not in data:
                data["requires_clarification"] = False

            # If filter_resolution_service evaluated that NO clarification is needed (e.g. division/season already specified, or comprehensive query), enforce it!
            if filter_eval and not filter_eval.get("requires_clarification"):
                data["requires_clarification"] = False

            # Merge any pre-extracted filters from filter_resolution_service
            if filter_eval and filter_eval.get("extracted_filters"):
                existing_filters = data.get("extracted_filters") or {}
                data["extracted_filters"] = {**existing_filters, **filter_eval["extracted_filters"]}

            # Rule check: If user answered pending clarification, ensure requires_clarification is False
            if pending_clarification and data.get("requires_clarification"):
                orig_q = pending_clarification.get("original_question", "")
                data["requires_clarification"] = False
                data["contextualized_question"] = f"{orig_q} ({q_clean})"


            return data

        except Exception as exc:
            logger.warning(f"LLM Question understanding fallback due to: {exc}")
            return self._heuristic_fallback(q_clean, conversation_state)

    def _heuristic_fallback(
        self,
        q_clean: str,
        state: Optional[ConversationState] = None,
    ) -> dict[str, Any]:
        """
        Deterministic rule-based fallback when LLM JSON output fails.
        """
        q_lower = q_clean.lower()
        is_rec = is_recovery_rate_question(q_clean)

        # Delegate first to FilterResolutionService
        filter_eval = filter_resolution_service.evaluate_question(
            question=q_clean,
            active_filters=state.active_filters if state else {},
            dimensions=state.dimensions if state else [],
            pending_clarification=state.pending_clarification if state else None,
            last_question=state.last_question if state else None,
            last_domain=state.last_domain if state else None,
        )
        if filter_eval.get("requires_clarification") or (filter_eval.get("intent") and filter_eval.get("intent") != "Direct Business Query"):
            filter_eval["is_database_query"] = not is_rec
            filter_eval["business_domain"] = (state.last_domain if state else None) or ("historical_sugar_recovery_rate" if is_rec else "cane_crushing")
            return filter_eval

        # Check for ambiguous questions requiring clarification
        if "year-wise" in q_lower and ("crush" in q_lower or "cane" in q_lower) and not any(y in q_lower for y in ["2020", "2021", "2022", "2023", "2024", "2025", "2026", "all years", "all available", "last 5"]):
            return {
                "is_database_query": True,
                "requires_clarification": True,
                "missing_parameter": "period",
                "clarification_question": "Which period would you like to analyse: all available years (2023–2025), the last five years, or a specific year range?",
                "intent": "Year-wise Cane Crushing Clarification",
                "contextualized_question": q_clean,
                "business_domain": "cane_crushing",
                "extracted_filters": {},
                "dimensions": ["season"],
                "general_response": None,
            }

        if q_lower in ["show cane supply", "cane supply", "cane supply report", "what is the cane supply"] and not any(y in q_lower for y in ["2023", "2024", "2025", "current", "latest", "season"]):
            return {
                "is_database_query": True,
                "requires_clarification": True,
                "missing_parameter": "season",
                "clarification_question": "Would you like the total cane supply for the current season (2025), a specific season (2023–2025), or a year-wise comparison?",
                "intent": "Cane Supply Clarification",
                "contextualized_question": q_clean,
                "business_domain": "cane_crushing",
                "extracted_filters": {},
                "dimensions": [],
                "general_response": None,
            }

        if any(w in q_lower for w in ["crushing by division", "crush by division", "division-wise crushing", "division crushing"]) and not any(y in q_lower for y in ["2023", "2024", "2025", "current", "latest", "season"]):
            return {
                "is_database_query": True,
                "requires_clarification": True,
                "missing_parameter": "season",
                "clarification_question": "Which season should I use for the division-wise crushing report? (Available seasons: 2023, 2024, 2025)",
                "intent": "Division Crushing Clarification",
                "contextualized_question": q_clean,
                "business_domain": "cane_crushing",
                "extracted_filters": {},
                "dimensions": ["division"],
                "general_response": None,
            }

        if ("farmer history" in q_lower or "plot history" in q_lower) and not re.search(r"\b\d{4,6}\b", q_clean):
            return {
                "is_database_query": True,
                "requires_clarification": True,
                "missing_parameter": "farmer_identifier",
                "clarification_question": "Please provide the farmer number (Ryot No) or farmer name to view their history.",
                "intent": "Farmer History Identifier Clarification",
                "contextualized_question": q_clean,
                "business_domain": "farmer_history",
                "extracted_filters": {},
                "dimensions": [],
                "general_response": None,
            }

        # Follow-up resolution
        if state and state.last_question:
            if "by division" in q_lower:
                prev_season = state.active_filters.get("season", 2025)
                return {
                    "is_database_query": True,
                    "requires_clarification": False,
                    "missing_parameter": None,
                    "clarification_question": None,
                    "intent": "Division Breakdown Follow-Up",
                    "contextualized_question": f"Show cane crushing for {prev_season} by division.",
                    "business_domain": "cane_crushing",
                    "extracted_filters": {"season": prev_season},
                    "dimensions": ["division"],
                    "general_response": None,
                }
            if "only unit 1" in q_lower:
                return {
                    "is_database_query": True,
                    "requires_clarification": False,
                    "missing_parameter": None,
                    "clarification_question": None,
                    "intent": "Unit Filter Follow-Up",
                    "contextualized_question": f"{state.last_question} for Unit 1 (Sakthinagar).",
                    "business_domain": state.last_domain or "cane_registration",
                    "extracted_filters": {**state.active_filters, "unit": "SNR"},
                    "dimensions": state.dimensions,
                    "general_response": None,
                }

        return {
            "is_database_query": not is_rec,
            "requires_clarification": False,
            "missing_parameter": None,
            "clarification_question": None,
            "intent": "Historical Sugar Recovery Rate" if is_rec else "Business Query",
            "contextualized_question": q_clean,
            "business_domain": "historical_sugar_recovery_rate" if is_rec else "cane_crushing",
            "extracted_filters": {},
            "dimensions": [],
            "general_response": None,
        }
