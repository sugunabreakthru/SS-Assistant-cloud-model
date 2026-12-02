"""
Sakthi Sugars AI Assistant - Knowledge Base Package
Modular, table-specific knowledge base architecture.
"""

from .table_registry import TABLE_REGISTRY, get_table_metadata, list_all_tables
from .knowledge_retriever import KnowledgeRetriever, knowledge_retriever
from .analytics_kb import (
    ANALYTICS_KNOWLEDGE_BASE,
    get_analytics_knowledge_context,
)
from .dashboard_knowledge_base import (
    DASHBOARD_KNOWLEDGE_BASE,
    get_dashboard_knowledge_context,
)
from .cane_harvest_report_kb import (
    CANE_HARVEST_REPORT_KNOWLEDGE_BASE,
    get_cane_harvest_report_knowledge_context,
)

__all__ = [
    "TABLE_REGISTRY",
    "get_table_metadata",
    "list_all_tables",
    "KnowledgeRetriever",
    "knowledge_retriever",
    "ANALYTICS_KNOWLEDGE_BASE",
    "get_analytics_knowledge_context",
    "DASHBOARD_KNOWLEDGE_BASE",
    "get_dashboard_knowledge_context",
    "CANE_HARVEST_REPORT_KNOWLEDGE_BASE",
    "get_cane_harvest_report_knowledge_context",
]

