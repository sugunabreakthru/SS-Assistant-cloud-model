"""
Pre-LLM Query Governance & Scope Resolution Service for Sakthi Sugars AI Assistant.
Derives full business capability scope from Knowledge Base, Table Registry,
Live Schema, Business Glossary, Business Rules, and Documentation.
"""

import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None

logger = logging.getLogger(__name__)

from business.knowledge import BUSINESS_DOMAINS, BUSINESS_GLOSSARY
from knowledge_base.table_registry import TABLE_REGISTRY, get_table_metadata
from knowledge_base.knowledge_retriever import knowledge_retriever
from services.data_availability import DataAvailabilityService, DataCoverage


class GovernanceConfigLoader:
    """Loads modular YAML pre-governance rules from the config directory."""

    _cached_config: dict[str, Any] | None = None

    @staticmethod
    def find_config_dir() -> Path:
        candidates = [
            Path(__file__).resolve().parent.parent / "config",
            Path.cwd() / "backend" / "config",
            Path.cwd() / "config",
            Path(__file__).resolve().parent.parent.parent / "config",
        ]
        for c in candidates:
            if c.exists() and (c / "scope_rules.yaml").exists():
                return c
        return candidates[0]

    @classmethod
    def load(cls, force_reload: bool = False) -> dict[str, Any]:
        if cls._cached_config is not None and not force_reload:
            return cls._cached_config
        cfg_dir = cls.find_config_dir()
        result: dict[str, Any] = {
            "scope_rules": {},
            "intent_patterns": {},
            "business_vocabulary": {},
            "synonyms": {},
        }
        if yaml is None:
            logger.info("PyYAML not installed; governance is using built-in capability definitions.")
            cls._cached_config = result
            return result

        for fname in ("scope_rules.yaml", "intent_patterns.yaml", "business_vocabulary.yaml", "synonyms.yaml"):
            p = cfg_dir / fname
            if p.exists():
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        result[fname.replace(".yaml", "")] = yaml.safe_load(f) or {}
                except Exception as exc:
                    logger.warning("Could not load governance config %s: %s", p, exc)
        cls._cached_config = result
        return result


_OUT_OF_SCOPE_RESPONSE = (
    "This assistant is designed to answer questions related to Sakthi Sugars "
    "business and cane-management data. The requested question is outside the "
    "supported data scope."
)
_UNSUPPORTED_BUSINESS_RESPONSE = (
    "That business topic is not available in the Sakthi Sugars data sources "
    "supported by this assistant."
)

_UNSUPPORTED_TERMS = re.compile(
    r"\b(employee salary|salary|salaries|payroll|hr attendance|attendance|customer bank "
    r"balance|bank balance|bank account|customer credit|credit card|personal employee|"
    r"employee information|legal case|private document|sakthi finance|total income|balance sheet|net profit)\b",
    re.IGNORECASE,
)

_GENERAL_GREETINGS = {
    "hi", "hello", "hey", "good morning", "good afternoon", "good evening",
    "who are you", "what can you do", "help", "how are you", "hello, how are you",
    "hello how are you", "what services does sakthi sugars ai assistant provide",
    "what services does sakthi sugars provide",
}

_ACTION_PREFIX = re.compile(
    r"^\s*(?:(?:please|can you|could you)\s+)?"
    r"(?:i\s+)?"
    r"(?:(?:give|provide|show|list|fetch|retrieve|display|tell|need|get|find|compare)"
    r"(?:\s+me)?(?:\s+the)?\s+)",
    re.IGNORECASE,
)

_DIMENSIONS = {
    "DIVISION": re.compile(r"\bdivision(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "SECTION": re.compile(r"\bsection(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "VARIETY": re.compile(r"\bvariet(?:y|ies)(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "MONTH": re.compile(r"\bmonths?(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "UNIT": re.compile(r"\b(?:unit|factory|plant)(?:s)?(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "SEASON": re.compile(r"\bseasons?(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "PLANT_RATOON": re.compile(r"\b(?:plant|ratoon)(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
    "AGE": re.compile(r"\bage(?:\s*[- ]?\s*wise)?\b", re.IGNORECASE),
}

_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")

# Known divisions from filter resolution service
_KNOWN_DIVISIONS = {
    "ammapet", "anthiyur", "athani", "bhavani", "chittar", "erode", "erode - u1",
    "gobi (east)", "gobi (west)", "gobi east", "gobi west", "kallipatti",
    "kanjikoil", "kasipalayam", "kavindapadi", "kavunthapadi", "kodumudi",
    "kolathur", "kurumandur", "modakkurichi", "modakurichi", "nambiyur",
    "perundurai", "sakthinagar", "sathyamangalam", "sivaganga", "t.n.palayam",
    "t.n. palayam", "tn palayam", "thalavadi", "ur - division", "ur division",
    "sirumugai", "bhavanisagar", "punjai puliampatti", "veerapandi",
}

# Project's verified active year bounds
KNOWN_PLAUSIBLE_MIN_YEAR = 2010
KNOWN_PLAUSIBLE_MAX_YEAR = 2027


@dataclass(frozen=True)
class QueryDecision:
    original_question: str
    normalized_question: str
    scope: str
    intent: str | None
    action: str | None
    metric: str | None
    dimensions: tuple[str, ...] = ()
    filters: dict[str, Any] = field(default_factory=dict)
    business_domain: str | None = None
    llm_required: bool = False
    data_availability: str = "not_checked"
    response: str | None = None
    coverage: DataCoverage | None = None
    confidence: float = 0.0
    status: str = "UNKNOWN"
    missing_context: tuple[str, ...] = ()
    required_context: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        coverage = result.pop("coverage", None)
        if coverage:
            result["data_coverage"] = {
                "available": coverage["available"],
                "min_date": coverage["min_date"].isoformat() if coverage["min_date"] else None,
                "max_date": coverage["max_date"].isoformat() if coverage["max_date"] else None,
                "calendar_years": list(coverage["calendar_years"]),
                "financial_years": list(coverage["financial_years"]),
                "seasons": list(coverage["seasons"]),
            }

        return result


class BusinessCapabilityRegistry:
    """
    Central business capability registry derived from:
    KB + Markdown Docs + Business Rules + DB Metadata + Metric Catalog +
    Dimension Catalog + Ontology + Semantic Mappings + Existing Intents.
    """

    CAPABILITIES: dict[str, dict[str, Any]] = {
        # High specificity / compound concepts first
        "historical_sugar_recovery_rate": {
            "domain": "historical_sugar_recovery_rate",
            "intent": "RECOVERY_RATE",
            "metric": "RECOVERY_RATE",
            "table_id": "historical_sugar_recovery_rate",
            "semantic_patterns": (
                r"\bsugar\s+recovery\b",
                r"\brecovery\s+rate\b",
                r"\brecovery\s*%\b",
                r"\brecovery\s+percentage\b",
                r"\bannual\s+recovery\b",
                r"\bhighest\s+recovery\b",
                r"\blowest\s+recovery\b",
            ),
        }
,
        "target_vs_achievement": {
            "domain": "target_vs_achievement",
            "intent": "TARGET_ACHIEVEMENT",
            "metric": "TARGET_ACHIEVEMENT",
            "table_id": "mis_cms_target_data",
            "semantic_patterns": (
                r"\btarget\s+vs\s+achie(?:vement|ve)\b",
                r"\bplanting\s+targets?\b",
                r"\btarget\s+extent\b",
                r"\btarget\s+to\s+date\b",
                r"\bdivisionwise\s+target\b",
                r"\btarget\s+gap\b",
                r"\btargets?\s+and\s+achievements?\b",
                r"\bachievement\b",
                r"\btargets?\b",
            ),
        }
,
        "cane_balance_area": {
            "domain": "cane_balance_area",
            "intent": "CANE_BALANCE_AREA",
            "metric": "AREA",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\bbalan[ce]+\s+area\b",
                r"\bstanding\s+crop\b",
                r"\bunharvested\s+(?:area|crop|cane)\b",
                r"\bbal_extent\b",
                r"\bbalance\s+cane\b",
                r"\bpending\s+harvest\s+balance\b",
                r"\bstanding\s+cane\b",
                r"\bbalance\s+area\s+for\s+the\s+day\b",
                r"\bmd\s+registration\s+review\b",
                r"\bmonthly\s+balance\s+area\b",
                r"\bplant\s+ratoon\s+breakup\s+for\s+(?:the\s+)?balance\s+area\b",
                r"\bclosing\s+balance\s+for\b",
            ),
        }
,
        "farmer_count": {
            "domain": "farmer_count",
            "intent": "FARMER_COUNT",
            "metric": "FARMER_COUNT",
            "table_id": "mis_cms_farmer_count",
            "semantic_patterns": (
                r"\b(?:farmer|former)\s+count\b",
                r"\bactive\s+farmers?\b",
                r"\bnet\s+farmer\s+count\b",
                r"\bclosing\s+area\b",
                r"\bclosing\s+extent\b",
                r"\bclosing\s+nos\b",
                r"\bopening\s+extent\b",
                r"\bopening\s+nos\b",
                r"\bnew\s+farmers?\b",
                r"\bdiscontinued\s+farmers?\b",
                r"\bexit\s+farmers?\b",
                r"\bexited\s+(?:from\s+)?(?:sugar\s*)?cane\b",
                r"\bstopped\s+cultivating\b",
                r"\bleft\s+sugarcane\b",
                r"\bfarmer\s+extent\s+report\b",
            ),
        }
,
        "farmer_history": {
            "domain": "farmer_history",
            "intent": "FARMER_HISTORY",
            "metric": "FARMER_HISTORY",
            "table_id": "mis_cms_plotwise_supply",
            "semantic_patterns": (
                r"\b(?:farmer|ryot|grower)\s+history\b",
                r"\bplot\s+history\b",
                r"\bpast\s+supply\b",
                r"\bhistorical\s+supply\b",
                r"\bplots?\s+of\s+farmer\b",
                r"\bplots?\s+with\s+no\s+supply\b",
                r"\bunsupplied\s+plots\b",
            ),
        }
,
        "plot_disposal_loss": {
            "domain": "plot_disposal_loss",
            "intent": "DISPOSAL_LOSS",
            "metric": "DISPOSAL_LOSS",
            "table_id": "mis_cms_plot_disposal_extent",
            "semantic_patterns": (
                r"\bdisposal\b",
                r"\bdisposed\b",
                r"\bperished(?:\s+cane|\s+crop)?\b",
                r"\bcrop\s+loss\b",
                r"\bdied\s+crop\b",
                r"\blocal\s+crushing\b",
                r"\bjaggery\b",
                r"\bcountry\s+sugar\b",
                r"\botherwise\s+disposal\b",
                r"\bod\s*extent\b",
                r"\bfield\s+loss\b",
            ),
        }
,
        "rainfall_weather": {
            "domain": "rainfall_weather",
            "intent": "RAINFALL",
            "metric": "RAINFALL",
            "table_id": "mis_rainfall_data",
            "semantic_patterns": (
                r"\brain(?:fall)?\b",
                r"\brainfallcms\b",
                r"\brain\s*days?\b",
                r"\bweather\b",
                r"\btemperature\b",
                r"\bhumidity\b",
            ),
        }
,
        "setts_supply": {
            "domain": "setts_supply",
            "intent": "SETTS_SUPPLY",
            "metric": "PLOT_SUPPLY",
            "table_id": "mis_cms_setts_supply_receipt",
            "semantic_patterns": (
                r"\bsetts?\b",
                r"\bseed\s+cane\b",
                r"\bseed\s+distribution\b",
                r"\bsetts\s+supply\b",
                r"\bsetts\s+receipt\b",
                r"\bsetts\s+tonnes\b",
                r"\bsetts\s+transport\s+subsidy\b",
            ),
        }
,
        "cane_diversion": {
            "domain": "cane_diversion",
            "intent": "CANE_DIVERSION",
            "metric": "CANE_DIVERSION",
            "table_id": "mis_cms_cane_diversion",
            "semantic_patterns": (
                r"\bdiversion\b",
                r"\bdiverted(?:\s+cane)?\b",
                r"\binter[- ]unit\s+diversion\b",
                r"\bmill\s+diversion\b",
                r"\bdiverted\s+quantity\b",
            ),
        }
,
        "mechanized_harvesting": {
            "domain": "mechanized_harvesting",
            "intent": "MECHANIZED_HARVESTING",
            "metric": "MECHANIZED_HARVESTING",
            "table_id": "mis_cms_plotwise_supply",
            "semantic_patterns": (
                r"\bmechanized\s+harvesting\b",
                r"\bmechanised\s+harvesting\b",
                r"\bmachine\s+harvesting\b",
                r"\bmachine\s+cutting\b",
                r"\bharvester\b",
                r"\bharvester_flag\b",
                r"\bharvest\s+flag\b",
                r"\bplant\s+spacing\b",
                r"\brow\s+spacing\b",
                r"\b4\.5\s*(?:ft|feet)\b",
                r"\bfacilitating\s+mechanized\b",
                r"\beligible\s+for\s+mechanized\b",
                r"\bharvest(?:ing)?\s+(?:are\s+)?done\s+by\s+machine\b",
            ),
        }
,
        "cane_age_analysis": {
            "domain": "cane_crushing",
            "intent": "CANE_AGE_ANALYSIS",
            "metric": "CANE_CRUSHING",
            "table_id": "mis_cms_weighment",
            "semantic_patterns": (
                r"\bcane\s+age\b",
                r"\bage\s+of\s+cane\b",
                r"\bcrop\s+age\b",
                r"\bage\s+of\s+crop\b",
                r"\baverage\s+age\s+of\s+cane\b",
                r"\bvarious\s+ages\b",
                r"\bage\s+slabs?\b",
                r"\bhow\s+(?:they|do\s+we)\s+calculate\s+the\s+age\b",
                r"\bplots?\s+grouped\s+by\s+age\b",
            ),
        }
,
        "farmer_holding_classification": {
            "domain": "cane_registration",
            "intent": "FARMER_HOLDING_CLASSIFICATION",
            "metric": "AREA",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\b(?:small|medium|large)\s+ryots?\b",
                r"\b(?:small|medium|large)\s+farmers?\b",
                r"\bdrip\s+facility\b",
                r"\bdrips?\s+in\s+their\s+fields\b",
                r"\bdrip\s+irrigation\b",
                r"\bholding\s+size\b",
                r"\blandholding\b",
            ),
        }
,
        "plant_ratoon_analysis": {
            "domain": "cane_registration",
            "intent": "PLANT_RATOON_ANALYSIS",
            "metric": "AREA",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\bplant\s+(?:vs|and|versus)\s+ratoon\b",
                r"\bfresh\s+planting\s+versus\s+ratoon\b",
                r"\bplant\s+ratoon\s+breakup\b",
                r"\bratoon\s+breakup\b",
                r"\bwhat\s+is\s+ratoon\b",
                r"\bwhat\s+is\s+plant\s+cane\b",
                r"\bratoon\s+1\b",
            ),
        }
,
        "plotwise_supply": {
            "domain": "plotwise_supply",
            "intent": "YIELD",
            "metric": "AVERAGE_YIELD",
            "table_id": "mis_cms_plotwise_supply",
            "semantic_patterns": (
                r"\b(?:average\s+)?yield\b",
                r"\btonnes?\s+per\s+acre\b",
                r"\bt/acre\b",
                r"\byield\s+slab\b",
                r"\bhigh\s+yield\b",
                r"\bconsistently\s+high\s+yield\b",
                r"\bplotwise\b",
                r"\bplot\s+yield\b",
                r"\bsectionwise\s+figures\b",
                r"\bcane\s+supplied[- ]extent[- ](?:avg\s+)?yield\b",
                r"\bmore\s+than\s+40t\b",
                r"\b40\s+tonnes?\s+per\s+acre\b",
                r"\bextent\s+and\s+yield\b",
            ),
        }
,
        "administrative_hierarchy": {
            "domain": "calendar_seasons_master",
            "intent": "ADMINISTRATIVE_HIERARCHY",
            "metric": None,
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\blist\s+(?:down\s+|out\s+)?(?:all\s+)?(?:the\s+)?divisions?\b",
                r"\bdivisions?\s+in\s+unit\b",
                r"\bdivisions?\s+under\b",
                r"\boperational\s+divisions?\b",
                r"\bhow\s+many\s+divisions?\b",
                r"\bdivision\s+names?\b",
                r"\blist\s+(?:down\s+|out\s+)?(?:all\s+)?(?:the\s+)?units?\b",
                r"\bhow\s+many\s+units?\b",
                r"\bunits?\s+(?:that\s+)?available\s+in\s+the\s+db\b",
                r"\bvillages?\s+in\s+unit\b",
                r"\bhow\s+many\s+villages\b",
                r"\bnon[- ]performing\s+villages\b",
                r"\blist\s+down\s+the\s+divisions\b",
            ),
        }
,
        "calendar_seasons_master": {
            "domain": "calendar_seasons_master",
            "intent": "CALENDAR_SEASONS_MASTER",
            "metric": None,
            "table_id": "trn_date_mst",
            "semantic_patterns": (
                r"\blist\s+(?:out\s+)?(?:the\s+)?seasons?\b",
                r"\bwhat\s+seasons?\s+are\s+available\b",
                r"\bseasons?\s+in\s+the\s+db\b",
                r"\bavailable\s+seasons?\b",
                r"\bcrop\s+calendar\b",
            ),
        }
,
        "parameter_master": {
            "domain": "calendar_seasons_master",
            "intent": "PARAMETER_MASTER",
            "metric": None,
            "table_id": "mis_cms_parameterm",
            "semantic_patterns": (
                r"\bparameter\s+uid\b",
                r"\bparameterm\b",
                r"\bsystem\s+parameters?\b",
            ),
        }
,
        "business_knowledge": {
            "domain": "business_knowledge",
            "intent": "BUSINESS_KNOWLEDGE",
            "metric": None,
            "table_id": None,
            "semantic_patterns": (
                r"\bfinancial\s+year\s+followed\b",
                r"\bwhat\s+is\s+(?:the\s+)?financial\s+year\b",
                r"\bwhat\s+is\s+(?:snr|sga|mod)\b",
                r"\btell\s+me\s+about\s+sakthi\s+sugars\b",
                r"\btell\s+me\s+bout\s+sakthi\s+sugars\b",
                r"\bwhat\s+is\s+sakthi\s+sugars\b",
                r"\babout\s+sakt[hi]+\s+sugars\b",
                r"^\s*sakt[hi]+\s+sugars\??\s*$",
            ),
        }
,
        "cane_crushing": {
            "domain": "cane_crushing",
            "intent": "CANE_CRUSHING",
            "metric": "CANE_CRUSHING",
            "table_id": "mis_cms_weighment",
            "semantic_patterns": (
                r"\b(?:cane\s+)?crush(?:ing|ed|es)?\b",
                r"\bweighment\b",
                r"\bweighbridge\b",
                r"\bcane\s+processed\b",
                r"\bfactory\s+crushing\b",
                r"\bcrushing\s+performance\b",
                r"\bfactory\s+perform(?:ance)?\b",
                r"\bmill\s+perform(?:ance)?\b",
                r"\bsugar\s+production\b",
                r"\bsugar\s+produced\b",
                r"\bproduction\s+in\s+\d{4}\b",
                r"\btotal\s+production\b",
                r"\bhow\s+much\s+cane\s+did\s+(?:snr|sga|mod)\s+crush\b",
            ),
        }
,
        "cane_supply": {
            "domain": "cane_supply",
            "intent": "CANE_SUPPLY",
            "metric": "CANE_SUPPLY",
            "table_id": "mis_cms_weighment",
            "semantic_patterns": (
                r"\bcane\s+suppl(?:y|ied|ies)\b",
                r"\bcane\s+receipt\b",
                r"\bcane\s+received\b",
                r"\bcane\s+deliver(?:y|ies|ed)\b",
                r"\bnet\s+weight\b",
                r"\bgross\s+weight\b",
                r"\btare\s+weight\b",
                r"\bplottype\b",
                r"\bsupply\s+channel\b",
                r"\b(?:registered|unregistered|broker|other\s+mills|oth\.mill)\s+(?:cane|supply)\b",
                r"\bsupplies\s+the\s+highest\s+quantity\b",
                r"\bwhich\s+division\s+supplies\b",
            ),
        }
,
        "cane_registration": {
            "domain": "cane_registration",
            "intent": "REGISTRATION",
            "metric": "REGISTRATION",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\bregistr(?:ation|ed)\b",
                r"\bregistered\s+farmers?\b",
                r"\bfarmers?\s+registered\b",
                r"\bhow\s+many\s+farmers?\s+are\s+registered\b",
                r"\bplanted\s+area\b",
                r"\bcultivated\s+(?:area|extent|acreage)\b",
                r"\bcane\s+(?:extent|area|acreage)\b",
                r"\bacres\s+of\s+sugar\b",
                r"\bplanting\s+agreements?\b",
                r"\bhow\s+many\s+acres\s+of\s+sugar\b",
                r"\bextent\b",
                r"\bacreage\b",
                r"\bryot\s*number\b",
                r"\bplot\s*number\b",
            ),
        }
,
        "transport_and_logistics": {
            "domain": "transport_and_logistics",
            "intent": "TRANSPORT_LOGISTICS",
            "metric": "CANE_CRUSHING",
            "table_id": "mis_cms_weighment",
            "semantic_patterns": (
                r"\btransport(?:ation)?\b",
                r"\blogistics\b",
                r"\bvehicles?\b",
                r"\bvehtype\b",
                r"\blorry\b",
                r"\btractor\b",
                r"\btipper\b",
                r"\bcart\b",
                r"\bdunlop\b",
                r"\bdiesel(?:\s+qty)?\b",
                r"\bcutting\s+rate\b",
                r"\bcutting\s+charges\b",
                r"\btransport\s+rate\b",
                r"\btransport\s+charges\b",
                r"\blead\s+distance\b",
                r"\bhaulage\b",
                r"\bburnt\s+cane\b",
            ),
        }
,
        "mechanized_harvesting": {
            "domain": "mechanized_harvesting",
            "intent": "MECHANIZED_HARVESTING",
            "metric": "MECHANIZED_HARVESTING",
            "table_id": "mis_cms_plotwise_supply",
            "semantic_patterns": (
                r"\bmechanized\s+harvesting\b",
                r"\bmechanised\s+harvesting\b",
                r"\bmachine\s+harvesting\b",
                r"\bmachine\s+cutting\b",
                r"\bharvester\b",
                r"\bharvester_flag\b",
                r"\bharvest\s+flag\b",
                r"\bplant\s+spacing\b",
                r"\brow\s+spacing\b",
                r"\b4\.5\s*(?:ft|feet)\b",
                r"\bfacilitating\s+mechanized\b",
                r"\beligible\s+for\s+mechanized\b",
                r"\bharvest(?:ing)?\s+(?:are\s+)?done\s+by\s+machine\b",
            ),
        }
,
        "historical_sugar_recovery_rate": {
            "domain": "historical_sugar_recovery_rate",
            "intent": "RECOVERY_RATE",
            "metric": "RECOVERY_RATE",
            "table_id": "historical_sugar_recovery_rate",
            "semantic_patterns": (
                r"\bsugar\s+recovery\b",
                r"\brecovery\s+rate\b",
                r"\brecovery\s*%\b",
                r"\brecovery\s+percentage\b",
                r"\bannual\s+recovery\b",
                r"\bhighest\s+recovery\b",
                r"\blowest\s+recovery\b",
            ),
        }
,
        "administrative_hierarchy": {
            "domain": "calendar_seasons_master",
            "intent": "ADMINISTRATIVE_HIERARCHY",
            "metric": None,
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\blist\s+(?:down\s+|out\s+)?(?:all\s+)?(?:the\s+)?divisions?\b",
                r"\bdivisions?\s+in\s+unit\b",
                r"\bdivisions?\s+under\b",
                r"\boperational\s+divisions?\b",
                r"\bhow\s+many\s+divisions?\b",
                r"\bdivision\s+names?\b",
                r"\blist\s+(?:down\s+|out\s+)?(?:all\s+)?(?:the\s+)?units?\b",
                r"\bhow\s+many\s+units?\b",
                r"\bunits?\s+(?:that\s+)?available\s+in\s+the\s+db\b",
                r"\bvillages?\s+in\s+unit\b",
                r"\bhow\s+many\s+villages\b",
                r"\bnon[- ]performing\s+villages\b",
                r"\blist\s+down\s+the\s+divisions\b",
            ),
        }
,
        "calendar_seasons_master": {
            "domain": "calendar_seasons_master",
            "intent": "CALENDAR_SEASONS_MASTER",
            "metric": None,
            "table_id": "trn_date_mst",
            "semantic_patterns": (
                r"\blist\s+(?:out\s+)?(?:the\s+)?seasons?\b",
                r"\bwhat\s+seasons?\s+are\s+available\b",
                r"\bseasons?\s+in\s+the\s+db\b",
                r"\bavailable\s+seasons?\b",
                r"\bcrop\s+calendar\b",
            ),
        }
,
        "parameter_master": {
            "domain": "calendar_seasons_master",
            "intent": "PARAMETER_MASTER",
            "metric": None,
            "table_id": "mis_cms_parameterm",
            "semantic_patterns": (
                r"\bparameter\s+uid\b",
                r"\bparameterm\b",
                r"\bsystem\s+parameters?\b",
            ),
        }
,
        "farmer_holding_classification": {
            "domain": "cane_registration",
            "intent": "FARMER_HOLDING_CLASSIFICATION",
            "metric": "AREA",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\b(?:small|medium|large)\s+ryots?\b",
                r"\b(?:small|medium|large)\s+farmers?\b",
                r"\bdrip\s+facility\b",
                r"\bdrips?\s+in\s+their\s+fields\b",
                r"\bdrip\s+irrigation\b",
                r"\bholding\s+size\b",
                r"\blandholding\b",
            ),
        }
,
        "cane_age_analysis": {
            "domain": "cane_crushing",
            "intent": "CANE_AGE_ANALYSIS",
            "metric": "CANE_CRUSHING",
            "table_id": "mis_cms_weighment",
            "semantic_patterns": (
                r"\bcane\s+age\b",
                r"\bage\s+of\s+cane\b",
                r"\bcrop\s+age\b",
                r"\bage\s+of\s+crop\b",
                r"\baverage\s+age\s+of\s+cane\b",
                r"\bvarious\s+ages\b",
                r"\bage\s+slabs?\b",
                r"\bhow\s+(?:they|do\s+we)\s+calculate\s+the\s+age\b",
                r"\bplots?\s+grouped\s+by\s+age\b",
            ),
        }
,
        "plant_ratoon_analysis": {
            "domain": "cane_registration",
            "intent": "PLANT_RATOON_ANALYSIS",
            "metric": "AREA",
            "table_id": "mis_cms_registration",
            "semantic_patterns": (
                r"\bplant\s+(?:vs|and|versus)\s+ratoon\b",
                r"\bfresh\s+planting\s+versus\s+ratoon\b",
                r"\bplant\s+ratoon\s+breakup\b",
                r"\bratoon\s+breakup\b",
                r"\bwhat\s+is\s+ratoon\b",
                r"\bwhat\s+is\s+plant\s+cane\b",
                r"\bratoon\s+1\b",
            ),
        }
,
        "business_knowledge": {
            "domain": "business_knowledge",
            "intent": "BUSINESS_KNOWLEDGE",
            "metric": None,
            "table_id": None,
            "semantic_patterns": (
                r"\bfinancial\s+year\s+followed\b",
                r"\bwhat\s+is\s+(?:the\s+)?financial\s+year\b",
                r"\bwhat\s+is\s+(?:snr|sga|mod)\b",
                r"\btell\s+me\s+about\s+sakthi\s+sugars\b",
                r"\btell\s+me\s+bout\s+sakthi\s+sugars\b",
                r"\bwhat\s+is\s+sakthi\s+sugars\b",
                r"\babout\s+sakt[hi]+\s+sugars\b",
                r"^\s*sakt[hi]+\s+sugars\??\s*$",
            ),
        }
,
        "follow_up_refinement": {
            "domain": "follow_up",
            "intent": "FOLLOW_UP_REFINEMENT",
            "metric": None,
            "table_id": None,
            "semantic_patterns": (
                r"^\s*(?:now\s+show\s+it\s+)?by\s+division\.?\s*$",
                r"^\s*division\s+wise\.?\s*$",
                r"^\s*give\s+it\s+in\s+division\s*wise\.?\s*$",
                r"^\s*(?:i\s+need\s+)?unit\s+[124]\s+(?:alone)?\.?\s*$",
                r"^\s*give\s+it\s+in\s+unit\s*wise\.?\s*$",
                r"^\s*provide\s+it\s+in\s+unit\s*wise\.?\s*$",
                r"^\s*unit[- ]wise\s+breakdown\.?\s*$",
                r"^\s*compare\s+(?:that\s+)?with\s+\d{4}\.?\s*$",
                r"^\s*what\s+about\s+[a-z]+\??\s*$",
                r"^\s*all\s+divisions\.?\s*$",
                r"^\s*all\s+units\.?\s*$",
                r"^\s*all\s+seasons\.?\s*$",
                r"^\s*all\s+available\s+years\.?\s*$",
                r"^\s*unit\s+[1234]\s*[-–—]\s*[a-z]+\s*$",
                r"^\s*i\s+am\s+asking\s+for\s+only\s+unit\s+[1234]\s*$",
                r"^\s*just\s+give\s+only\s+for\s+unit\s+[1234]\s*$",
                r"^\s*why\s+are\s+you\s+missing\s+the\s+unit\s*\?*\s*$",
                r"^\s*provide\s+the\s+same\s+(?:data\s+)?by\s+unit\.?\s*$",
                r"^\s*give\s+the\s+value\s+in\s+percentage\.?\s*$",
                r"^\s*(?:from\s+)?\d{4}\s+to\s+\d{4}\.?\s*$",
                r"^\s*compare\s+this\s+across\s+all\s+seasons\.?\s*$",
                r"^\s*compare\s+previous\s+season\.?\s*$",
            ),
        }
,
    }

    KNOWLEDGE_ANSWERS = {
        "financial_year": (
            "Sakthi Sugars follows the standard Indian Financial Year (FY) running from "
            "April 1 to March 31 of the subsequent calendar year. For instance, FY 2024-25 "
            "spans April 1, 2024 through March 31, 2025. This is distinct from the Sugar Seasonal "
            "Year (SY), which runs from October 1 to September 30."
        ),
        "ratoon": (
            "In sugarcane cultivation, Plant Cane ('P') is the initial crop established from seed cane setts. "
            "Ratoon Cane ('R-1', 'R-2', etc.) is the subsequent regrowth sprouting from the stool/roots "
            "remaining in the ground after the previous crop has been harvested."
        ),
        "cane_age": (
            "At Sakthi Sugars, Cane Age is measured as the duration in DAYS from the Planting or Ratoon initiation "
            "date (DateOfPlantRatoon) to the harvest or weighment date (DATEDIFF(day, DateOfPlantRatoon, WeighmentDate)), "
            "or divided by 30 for age in months. Cane age represents chronological maturity and must not be confused with "
            "Plant/Ratoon crop type."
        ),
        "factory_units": (
            "Sakthi Sugars operates three primary factory manufacturing units: "
            "Unit 1 ('SNR') at Sakthinagar (Appakudal, Erode District), "
            "Unit 2 ('SGA') at Sivaganga (Padamathur, Sivaganga District), and "
            "Unit 4 ('MOD') at Modakurichi (Erode District)."
        ),
        "about_sakthi_sugars": (
            "Sakthi Sugars Limited is a premier Indian sugar manufacturer operating factory units across "
            "Tamil Nadu (Sakthinagar, Sivaganga, and Modakurichi). The Cane Management System (CMS) manages "
            "farmer agreements, registered acreage, cane varieties, field disposal, transport logistics, "
            "and mill weighbridge crushing operations."
        ),
    }

    def __init__(self, config: dict[str, Any] | None = None):
        cfg = config or GovernanceConfigLoader.load()
        intent_cfg = cfg.get("intent_patterns", {})
        vocab_cfg = cfg.get("business_vocabulary", {})

        self.capabilities = intent_cfg.get("capabilities") or self.CAPABILITIES
        self.knowledge_answers = vocab_cfg.get("knowledge_answers") or self.KNOWLEDGE_ANSWERS
        self.ambiguity_rules = intent_cfg.get("ambiguity_rules") or {}


class QueryGovernanceService:
    """Intelligent scope, intent, normalization, capability resolution, and data-coverage gate."""

    def __init__(
        self,
        availability_service: DataAvailabilityService | None = None,
        config: dict[str, Any] | None = None,
    ):
        self.availability = availability_service or DataAvailabilityService()
        self.config = config or GovernanceConfigLoader.load()
        self.registry = BusinessCapabilityRegistry(self.config)
        self._scope_cfg = self.config.get("scope_rules", {})
        self._synonym_cfg = self.config.get("synonyms", {})
        self._vocab_cfg = self.config.get("business_vocabulary", {})

    def evaluate(self, question: str) -> QueryDecision:
        original = question or ""
        normalized = self.normalize(original)
        if not original.strip():
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="INVALID",
                intent=None,
                action=None,
                metric=None,
                response="Question cannot be empty. Please ask a question about Sakthi Sugars business data.",
            )

        text = original.strip()
        lower = text.casefold()

        # 1. Greetings & general assistant capability questions
        if (
            lower.rstrip("!?.") in _GENERAL_GREETINGS
            or (
                re.search(r"\b(?:what\s+services|what\s+can\s+you\s+do|how\s+can\s+you\s+help)\b", lower)
                and "sakthi" in lower
            )
            or (
                re.search(r"^\s*(?:hi|hello|hey)\b", lower)
                and len(lower.split()) <= 4
                and not any(k in lower for k in ["crush", "cane", "farmer", "yield", "season", "unit", "division", "tonnes"])
            )
        ):
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="GENERAL",
                intent="GREETING_OR_CAPABILITY",
                action=None,
                metric=None,
                business_domain="general",
                response=(
                    "Hello! I am the Sakthi Sugars AI Assistant. I can help analyze "
                    "Sakthi Sugars business data including cane crushing, weighment "
                    "records, plotwise cane supply, farmer history, standing crop "
                    "balance area, active farmer counts, and seasonal reports. "
                    "How can I assist you today?"
                ),
            )

        # 2. Unsupported business domains (salary, HR, banking, credit, etc.)
        if _UNSUPPORTED_TERMS.search(text):
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="UNSUPPORTED_BUSINESS",
                intent="UNSUPPORTED_BUSINESS",
                action=None,
                metric=None,
                response=_UNSUPPORTED_BUSINESS_RESPONSE,
                confidence=0.99,
                status="OUT_OF_SCOPE",
            )

        # 3. Clearly out of scope (general knowledge, coding, sports, politics, etc.)
        if self._is_clearly_out_of_scope(text):
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="OUT_OF_SCOPE",
                intent="OUT_OF_DOMAIN",
                action=None,
                metric=None,
                response=_OUT_OF_SCOPE_RESPONSE,
                confidence=0.99,
                status="OUT_OF_SCOPE",
            )

        # 4. Resolve business capability via the Registry
        capability = self.resolve_business_capability(text)
        domain = capability.get("domain")
        intent = capability.get("intent")
        confidence = capability.get("confidence", 0.0)
        status = capability.get("status", "UNKNOWN")
        metric = capability.get("metric") or self._identify_metric(text)[0]

        dimensions = tuple(
            name for name, pattern in _DIMENSIONS.items() if pattern.search(text)
        )
        years = self._extract_years(text)
        period_type = self._period_type(text, years)
        filters: dict[str, Any] = {}
        if years:
            if period_type == "financial_year":
                filters["financial_year"] = years[0] if len(years) == 1 else list(years)
            elif period_type == "season":
                filters["season"] = years[0] if len(years) == 1 else list(years)
            else:
                filters["calendar_year"] = years[0] if len(years) == 1 else list(years)
        if period_type:
            filters["period_type"] = period_type

        # 5. Handle Ambiguous Requests (Clarification Required)
        missing_context = tuple(capability.get("missing_context", ()))
        required_context = tuple(capability.get("required_context", ()))
        if capability.get("action") == "CLARIFY" or missing_context:
            clarification_msg = capability.get("clarification") or "Could you please specify the period or parameters for this request?"
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="SUPPORTED_BUT_AMBIGUOUS",
                intent=intent or "CLARIFICATION_NEEDED",
                action="CLARIFY",
                metric=metric,
                dimensions=dimensions,
                filters=filters,
                business_domain=domain or "general",
                response=clarification_msg,
                confidence=confidence,
                status="SUPPORTED_BUT_AMBIGUOUS",
                missing_context=missing_context,
                required_context=required_context,
                llm_required=False,
            )

        # 6. Historical Sugar Recovery Rate (Annual Report Knowledge Base)
        if domain == "historical_sugar_recovery_rate" or metric == "RECOVERY_RATE":
            if years and any(year < 2021 or year > 2026 for year in years):
                requested = ", ".join(str(year) for year in years)
                return QueryDecision(
                    original_question=original,
                    normalized_question=normalized,
                    scope="SUPPORTED_BUT_NO_DATA",
                    intent=intent or "RECOVERY_RATE",
                    action="RETRIEVE",
                    metric="RECOVERY_RATE",
                    dimensions=dimensions,
                    filters=filters,
                    business_domain="historical_sugar_recovery_rate",
                    data_availability="unavailable",
                    response=(
                        f"Verified sugar recovery data for {requested} is not available. "
                        "The verified knowledge base covers 2021 through 2026."
                    ),
                    confidence=confidence,
                    status="SUPPORTED_BUT_NO_DATA",
                    llm_required=False,
                )
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="IN_SCOPE",
                intent=intent or "RECOVERY_RATE",
                action="RETRIEVE",
                metric="RECOVERY_RATE",
                dimensions=dimensions,
                filters=filters,
                business_domain="historical_sugar_recovery_rate",
                llm_required=True,
                data_availability="verified_knowledge_base",
                confidence=max(confidence, 0.95),
                status="IN_SCOPE",
            )

        # 7. Check Data Availability for database domains when specific years are requested
        _DOMAIN_TABLES = {
            "cane_crushing": ("dbo.mis_cms_weighment", "WeighmentDate", "wgt_season"),
            "cane_supply": ("dbo.mis_cms_weighment", "WeighmentDate", "wgt_season"),
            "plotwise_supply": ("dbo.MIS_CMS_Plotwise_Supply", "DateOfPlantRatoon", "season"),
            "cane_registration": ("dbo.MIS_CMS_Registration", "DateOfPlantRatoon", "season"),
            "farmer_count": ("dbo.MIS_CMS_FARMER_COUNT_DATA1", "rep_date", None),
            "rainfall_weather": ("dbo.MIS_Rainfall_data", "DocumentDate", "season"),
        }

        availability = "not_requested"
        coverage = None
        if years and domain in _DOMAIN_TABLES:
            availability, coverage = self.availability.check_period(
                domain, period_type, years
            )
            if availability == "unavailable":
                requested = ", ".join(str(year) for year in years)
                response = self._unavailable_response(
                    metric or intent or "DATA", requested, period_type, coverage
                )
                return QueryDecision(
                    original_question=original,
                    normalized_question=normalized,
                    scope="SUPPORTED_BUT_NO_DATA",
                    intent=intent,
                    action="RETRIEVE",
                    metric=metric,
                    dimensions=dimensions,
                    filters=filters,
                    business_domain=domain,
                    data_availability=availability,
                    response=response,
                    coverage=coverage,
                    confidence=confidence,
                    status="SUPPORTED_BUT_NO_DATA",
                    llm_required=False,
                )
            if availability == "unknown":
                # If year is clearly outside plausible known years, reject as unknown / no data
                if any(year < KNOWN_PLAUSIBLE_MIN_YEAR or year > KNOWN_PLAUSIBLE_MAX_YEAR for year in years):
                    requested = ", ".join(str(year) for year in years)
                    return QueryDecision(
                        original_question=original,
                        normalized_question=normalized,
                        scope="DATA_AVAILABILITY_UNKNOWN",
                        intent=intent,
                        action="RETRIEVE",
                        metric=metric,
                        dimensions=dimensions,
                        filters=filters,
                        business_domain=domain,
                        data_availability=availability,
                        response=(
                            f"I could not verify whether data for {requested} is available "
                            "in the current database, so no database query was sent. "
                            "Please try again when the data source is reachable."
                        ),
                        coverage=coverage,
                        confidence=confidence,
                        status="UNCERTAIN",
                        llm_required=False,
                    )
                # If year IS within verified active project seasons (e.g. 2020-2027), allow pipeline execution
                availability = "plausible_unverified"

        # 8. Supported Business Capability -> IN_SCOPE
        if status == "IN_SCOPE":
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="IN_SCOPE",
                intent=intent,
                action="RETRIEVE",
                metric=metric,
                dimensions=dimensions,
                filters=filters,
                business_domain=domain,
                llm_required=True,
                data_availability=availability,
                coverage=coverage,
                confidence=confidence,
                status="IN_SCOPE",
                response=capability.get("answer"),
            )

        # 9. Uncertain State -> Route to Semantic Router & downstream LLM
        if status == "UNCERTAIN":
            return QueryDecision(
                original_question=original,
                normalized_question=normalized,
                scope="UNCERTAIN",
                intent=intent or "SEMANTIC_BUSINESS_ROUTING",
                action="SEMANTIC_ROUTE",
                metric=metric,
                dimensions=dimensions,
                filters=filters,
                business_domain=domain,
                llm_required=True,
                confidence=confidence,
                status="UNCERTAIN",
                missing_context=missing_context,
                required_context=required_context,
            )

        # 10. Default fallback: out of scope
        return QueryDecision(
            original_question=original,
            normalized_question=normalized,
            scope="OUT_OF_SCOPE",
            intent="OUT_OF_DOMAIN",
            action=None,
            metric=None,
            response=_OUT_OF_SCOPE_RESPONSE,
            confidence=0.99,
            status="OUT_OF_SCOPE",
            llm_required=False,
        )

    def resolve_business_capability(self, question: str) -> dict[str, Any]:
        """
        Derive supported business capability from:
        KB + Markdown Docs + Business Rules + DB Metadata + Metric Catalog +
        Dimension Catalog + Ontology + Semantic Mappings + Existing Intents.
        """
        lower = question.casefold().strip()

        # Check Ambiguity First for Core Sakthi Concepts
        # A. Plain yield query without period or breakdown
        if re.search(r"\b(?:average\s+)?yield\b", lower):
            has_period = bool(self._extract_years(question) or re.search(r"\b(?:202\d|season|fy|financial|latest|current)\b", lower))
            has_dim = any(p.search(lower) for p in _DIMENSIONS.values()) or any(k in lower for k in ["farmer", "plot", "variety", "unit", "division", "section"])
            if not has_period and not has_dim and len(lower.split()) <= 8:
                return {
                    "status": "UNCERTAIN",
                    "domain": "plotwise_supply",
                    "intent": "AVERAGE_YIELD",
                    "metric": "AVERAGE_YIELD",
                    "confidence": 0.88,
                    "action": "CLARIFY",
                    "missing_context": ["period"],
                    "required_context": ["period"],
                    "clarification": "Which period or breakdown would you like to use for the yield analysis?",
                }


        # B. Plain farmer history without identifier
        if re.search(r"\b(?:farmer|ryot|grower)\s+history\b|\bplot\s+history\b", lower):
            has_id = bool(re.search(r"\b\d{4,}\b", lower) or re.search(r"\b(?:no|number|id|named|name)\s+[a-z0-9]+\b", lower))
            if not has_id:
                return {
                    "status": "UNCERTAIN",
                    "domain": "farmer_history",
                    "intent": "FARMER_HISTORY",
                    "metric": "FARMER_HISTORY",
                    "confidence": 0.93,
                    "action": "CLARIFY",
                    "missing_context": ["farmer_identifier"],
                    "required_context": ["farmer_identifier"],
                    "clarification": "Please provide the farmer number (Ryot No) or farmer name to view the history.",
                }


        # Match against Business Capability Registry
        for cap_id, cap_meta in self.registry.capabilities.items():
            for pat in cap_meta.get("semantic_patterns", ()):
                if re.search(pat, lower):
                    ans = None
                    if cap_id == "business_knowledge":
                        if "financial year" in lower or "fy" in lower:
                            ans = self.registry.knowledge_answers.get("financial_year")
                        elif "snr" in lower or "sga" in lower or "mod" in lower or "units" in lower:
                            ans = self.registry.knowledge_answers.get("factory_units")
                        elif "age" in lower:
                            ans = self.registry.knowledge_answers.get("cane_age")
                        else:
                            ans = self.registry.knowledge_answers.get("about_sakthi_sugars")
                    elif cap_id == "plant_ratoon_analysis" and "what is" in lower:
                        ans = self.registry.knowledge_answers.get("ratoon")
                    elif cap_id == "cane_age_analysis" and ("how" in lower and "calculate" in lower):
                        ans = self.registry.knowledge_answers.get("cane_age")

                    return {
                        "status": "IN_SCOPE",
                        "domain": cap_meta["domain"],
                        "intent": cap_meta["intent"],
                        "metric": cap_meta.get("metric"),
                        "confidence": 0.95,
                        "required_context": [],
                        "missing_context": [],
                        "clarification": None,
                        "answer": ans,
                    }


        # Check for standalone division names or known unit selections
        clean_strip = lower.strip(" .?!\"'")
        if clean_strip in _KNOWN_DIVISIONS or (
            re.match(r"^(?:only\s+)?[a-z\s\(\)\.-]+$", clean_strip)
            and clean_strip.replace("only ", "").strip() in _KNOWN_DIVISIONS
        ):
            return {
                "status": "IN_SCOPE",
                "domain": "follow_up",
                "intent": "FOLLOW_UP_REFINEMENT",
                "metric": None,
                "confidence": 0.92,
                "missing_context": [],
                "required_context": [],
                "clarification": None,
            }


        # Knowledge Retriever Match
        retrieval = knowledge_retriever.retrieve_for_question(question)
        if retrieval.get("matched") and retrieval.get("primary_table"):
            table_id = retrieval["primary_table"]["table_id"]
            table_domain_map = {
                "mis_cms_weighment": "cane_crushing",
                "mis_cms_plotwise_supply": "plotwise_supply",
                "mis_cms_registration": "cane_registration",
                "mis_cms_farmer_count": "farmer_count",
                "mis_rainfall_data": "rainfall_weather",
                "mis_cms_target_data": "target_vs_achievement",
                "mis_cms_setts_supply_receipt": "setts_supply",
                "mis_cms_cane_diversion": "cane_diversion",
                "mis_cms_plot_disposal_extent": "plot_disposal_loss",
                "mis_cms_md_registration_review": "cane_balance_area",
                "historical_sugar_recovery_rate": "historical_sugar_recovery_rate",
                "trn_date_mst": "calendar_seasons_master",
                "mis_cms_parameterm": "calendar_seasons_master",
            }

            domain = table_domain_map.get(table_id, "cane_crushing")
            return {
                "status": "IN_SCOPE",
                "domain": domain,
                "intent": domain.upper(),
                "metric": self._identify_metric(question)[0],
                "confidence": 0.90,
                "missing_context": [],
                "required_context": [],
                "clarification": None,
            }


        # Check Business Domains Keywords & Titles
        best_domain = None
        best_score = 0
        for domain, meta in BUSINESS_DOMAINS.items():
            score = 0
            keywords = [str(v).casefold() for v in meta.get("keywords", [])]
            title = str(meta.get("title", "")).casefold()
            for keyword in keywords:
                if keyword and re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", lower):
                    score += 3
            if title and re.search(rf"(?<!\w){re.escape(title)}(?!\w)", lower):
                score += 5
            if score > best_score:
                best_domain = domain
                best_score = score

        if best_domain and best_score >= 3:
            return {
                "status": "IN_SCOPE",
                "domain": best_domain,
                "intent": best_domain.upper(),
                "metric": self._identify_metric(question)[0],
                "confidence": min(0.95, 0.70 + (best_score * 0.03)),
                "missing_context": [],
                "required_context": [],
                "clarification": None,
            }


        # Check glossary concepts & terms
        for concept, meta in BUSINESS_GLOSSARY.items():
            c_name = meta.get("concept", "").casefold()
            if c_name and c_name in lower:
                dom = meta.get("primary_table", "").replace("dbo.", "").lower()
                dom = "cane_crushing" if "weighment" in dom else ("cane_registration" if "registration" in dom else "plotwise_supply")
                return {
                    "status": "IN_SCOPE",
                    "domain": dom,
                    "intent": concept.upper(),
                    "metric": self._identify_metric(question)[0],
                    "confidence": 0.85,
                    "missing_context": [],
                    "required_context": [],
                    "clarification": None,
                }


        # Check if question has any Sakthi / sugar cane business signals
        business_signals = (
            r"\b(?:cane|sugar|crush|weighment|season|harvest|acre|acres|farmer|farmers|ryot|ryots|grower)\b",
            r"\b(?:division|section|village|taluk|factory|mill|plant|snr|sga|mod|sakthinagar|sivaganga|modakurichi)\b",
            r"\b(?:yield|tonnes|mt|ton|drip|irrigation|spacing|ratoon|sett|setts|perished|loss|target)\b",
            r"\b(?:co[- ]?\d{3,5}|variety|varieties|planting|cutting|transport|vehicle|diesel)\b",
        )
        if any(re.search(pat, lower) for pat in business_signals):
            return {
                "status": "UNCERTAIN",
                "domain": None,
                "intent": "SEMANTIC_BUSINESS_ROUTING",
                "metric": None,
                "confidence": 0.50,
                "missing_context": [],
                "required_context": [],
                "clarification": None,
            }


        # Clearly unsupported
        return {
            "status": "OUT_OF_SCOPE",
            "domain": None,
            "intent": "OUT_OF_DOMAIN",
            "metric": None,
            "confidence": 0.99,
            "reason": "Clearly unrelated to Sakthi Sugars business domain",
            "missing_context": [],
            "required_context": [],
            "clarification": None,
        }


    @staticmethod
    def _is_clearly_out_of_scope(question: str) -> bool:
        lower = question.casefold()
        patterns = (
            r"\bprime\s+minister\b",
            r"\bchief\s+minister\b",
            r"\b(?:who\s+is|tell\s+me\s+who\s+is)\s+(?:the\s+)?(?:cm|chief\s+minister)\b",
            r"\bcapital\s+of\b",
            r"\bwhat\s+is\s+(?:python|javascript|java|c\+\+|html|css)\b",
            r"\btell\s+me\s+a\s+joke\b",
            r"\bwrite\s+(?:me\s+)?(?:a\s+)?(?:python|javascript|sql|code|program|script)\b",
            r"\bweather\s+(?:in|at|for)\s+(?:chennai|delhi|mumbai|bangalore|london|new\s*york)\b",
            r"\b(?:cricket|football|politics|election|sports|movie|song|actor|actress)\b",
            r"\bcolor\s+of\s+sky\b",
            r"\borange\s+color\b",
            r"\bqwerty\b",
            r"\bwhen\s+did\s+ganthi\s+born\b",
            r"\bwho\s+is\s+dr\.sk\b",
            r"\bdo\s+you\s+want\s+to\s+die\b",
        )
        return any(re.search(pattern, lower) for pattern in patterns)

    @staticmethod
    def normalize(question: str) -> str:
        normalized = re.sub(r"\s+", " ", (question or "").strip())
        normalized = _ACTION_PREFIX.sub("", normalized)
        normalized = re.sub(
            r"\bdivision\s*[- ]?\s*wise\b", "by division", normalized, flags=re.IGNORECASE
        )
        normalized = re.sub(
            r"\bsection\s*[- ]?\s*wise\b", "by section", normalized, flags=re.IGNORECASE
        )
        normalized = re.sub(
            r"\bvariet(?:y|ies)\s*[- ]?\s*wise\b", "by variety", normalized, flags=re.IGNORECASE
        )
        normalized = re.sub(r"\s+", " ", normalized).strip(" .?!")
        if normalized and not re.match(r"^(?:show|compare|give|list|what|how|which|who)\b", normalized, re.I):
            normalized = f"Show {normalized[0].lower()}{normalized[1:]}"
        return normalized

    @staticmethod
    def _identify_metric(question: str) -> tuple[str | None, str | None]:
        _METRICS = (
            ("CANE_CRUSHING", "CANE_CRUSHING", r"\b(?:cane\s+)?crush(?:ing|ed|es)?\b|\bweighment\b|\bcane\s+processed\b"),
            ("CANE_SUPPLY", "CANE_SUPPLY", r"\bcane\s+suppl(?:y|ied|ies)\b|\bnet\s+weight\b|\bcane\s+received\b"),
            ("AVERAGE_YIELD", "YIELD", r"\b(?:average\s+)?yield\b|\btonnes?\s+per\s+acre\b"),
            ("FARMER_COUNT", "FARMER_COUNT", r"\b(?:farmer|farmers|ryot|ryots|grower|growers)\b"),
            ("RAINFALL", "RAINFALL", r"\brain(?:fall)?\b"),
            ("REGISTRATION", "REGISTRATION", r"\bregistr(?:ation|ed)\b"),
            ("AREA", "AREA", r"\b(?:extent|acreage|balance\s+area|closing\s+area)\b"),
            ("PLOT_SUPPLY", "PLOT_SUPPLY", r"\bplot(?:wise)?\b|\bsetts?\b|\bdiverted\b"),
            ("RECOVERY_RATE", "RECOVERY_RATE", r"\brecovery(?:\s+rate|\s+percentage)?\b|\bsugar\s+recovery\b"),
            ("MECHANIZED_HARVESTING", "MECHANIZED_HARVESTING", r"\b(?:mechanized|mechanised|harvester|harvest\s+eligib(?:ility|le)|plant\s+spacing)\b"),
            ("TARGET_ACHIEVEMENT", "TARGET_ACHIEVEMENT", r"\b(?:target|targets|achievement|target\s+vs\s+achievement)\b"),
            ("DISPOSAL_LOSS", "DISPOSAL_LOSS", r"\b(?:disposal|perished|crop\s+loss|jaggery|otherwise\s+disposal)\b"),
            ("CANE_DIVERSION", "CANE_DIVERSION", r"\b(?:diversion|diverted\s+cane|mill\s+diversion)\b"),
        )
        for metric, intent, pattern in _METRICS:
            if re.search(pattern, question, re.IGNORECASE):
                return metric, intent
        return None, None

    @staticmethod
    def _period_type(question: str, years: tuple[int, ...]) -> str | None:
        if re.search(r"\b(?:financial\s+year|f\.?\s*y\.?)\b", question, re.IGNORECASE):
            return "financial_year"
        if re.search(r"\bseason(?:s|al)?\b", question, re.IGNORECASE):
            return "season"
        if re.search(r"\b(?:19|20)\d{2}-\d{2}\b", question):
            return "financial_year"
        return "calendar_year" if years else None

    @staticmethod
    def _extract_years(question: str) -> tuple[int, ...]:
        long_range = re.search(
            r"\b((?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{2})\b",
            question,
        )
        if long_range:
            return (int(long_range.group(1)),)

        short_range = re.search(
            r"\b(?:financial\s+year|f\.?\s*y\.?|season(?:al)?)\s*"
            r"((?:19|20)\d{2})\s*[-–]\s*\d{2}\b",
            question,
            re.IGNORECASE,
        )
        if short_range:
            return (int(short_range.group(1)),)
        return tuple(int(year) for year in _YEAR_RE.findall(question))

    @staticmethod
    def _unavailable_response(
        metric: str,
        requested: str,
        period_type: str | None,
        coverage: DataCoverage | None,
    ) -> str:
        label = {
            "CANE_CRUSHING": "Cane crushing",
            "CANE_SUPPLY": "Cane supply",
            "AVERAGE_YIELD": "Yield",
            "FARMER_COUNT": "Farmer count",
            "RAINFALL": "Rainfall",
            "REGISTRATION": "Registration",
            "AREA": "Area",
            "PLOT_SUPPLY": "Plot supply",
        }.get(metric, "Requested")
        period_label = {
            "financial_year": "FY ",
            "season": "Season ",
        }.get(period_type, "")
        message = f"{label} data for {period_label}{requested} is not available in the current database."
        if coverage and coverage.available:
            if period_type == "financial_year" and coverage.financial_years:
                message += (
                    f" Available financial years span FY {min(coverage.financial_years)}"
                    f" through FY {max(coverage.financial_years)}."
                )
            elif period_type == "season" and coverage.seasons:
                message += (
                    f" Available seasons are {', '.join(map(str, coverage.seasons))}."
                )
            elif coverage.calendar_years:
                message += (
                    f" Available data currently covers {min(coverage.calendar_years)}"
                    f" through {max(coverage.calendar_years)}."
                )
            elif coverage.seasons:
                message += (
                    f" Available seasons are {', '.join(map(str, coverage.seasons))}."
                )
        return message
