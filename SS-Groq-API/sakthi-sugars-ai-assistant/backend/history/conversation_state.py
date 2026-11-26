"""
Structured Conversation State Management for Sakthi Sugars AI Assistant.
Maintains active filters, business entities, measures, dimensions, and pending clarifications.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class ConversationState:
    conversation_id: str
    active_filters: dict[str, Any] = field(default_factory=dict)
    primary_measure: Optional[str] = None
    dimensions: list[str] = field(default_factory=list)
    pending_clarification: Optional[dict[str, Any]] = None
    last_sql: Optional[str] = None
    last_question: Optional[str] = None
    last_domain: Optional[str] = None
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def get_filter(self, key: str, default: Any = None) -> Any:
        return self.active_filters.get(key, default)

    def set_filter(self, key: str, value: Any) -> None:
        self.active_filters[key] = value
        self.last_updated = datetime.now(timezone.utc)

    def remove_filter(self, key: str) -> None:
        if key in self.active_filters:
            del self.active_filters[key]
            self.last_updated = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": self.conversation_id,
            "active_filters": self.active_filters,
            "primary_measure": self.primary_measure,
            "dimensions": self.dimensions,
            "pending_clarification": self.pending_clarification,
            "last_sql": self.last_sql,
            "last_question": self.last_question,
            "last_domain": self.last_domain,
            "last_updated": self.last_updated.isoformat(),
        }


class ConversationStateManager:
    """
    In-memory thread-safe structured state manager for active conversations.
    """

    def __init__(self):
        self._states: dict[str, ConversationState] = {}

    def get_state(self, conversation_id: str) -> ConversationState:
        if conversation_id not in self._states:
            self._states[conversation_id] = ConversationState(
                conversation_id=conversation_id
            )
        return self._states[conversation_id]

    def set_pending_clarification(
        self,
        conversation_id: str,
        original_question: str,
        missing_parameter: str,
        clarification_question: str,
        options: list[Any] | None = None,
        extracted_entities: dict[str, Any] | None = None,
        clarification_metadata: dict[str, Any] | None = None,
    ) -> None:
        state = self.get_state(conversation_id)
        state.pending_clarification = {
            "original_question": original_question,
            "missing_parameter": missing_parameter,
            "clarification_question": clarification_question,
            "options": options or [],
            "extracted_entities": extracted_entities or {},
            "clarification_metadata": clarification_metadata or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        state.last_updated = datetime.now(timezone.utc)
        logger.info(
            f"Set pending clarification for conv={conversation_id}: missing={missing_parameter}"
        )

    def get_pending_clarification(
        self, conversation_id: str
    ) -> Optional[dict[str, Any]]:
        state = self.get_state(conversation_id)
        return state.pending_clarification

    def clear_pending_clarification(
        self, conversation_id: str
    ) -> Optional[dict[str, Any]]:
        state = self.get_state(conversation_id)
        clarification = state.pending_clarification
        state.pending_clarification = None
        state.last_updated = datetime.now(timezone.utc)
        return clarification

    def update_state(
        self,
        conversation_id: str,
        question: Optional[str] = None,
        domain: Optional[str] = None,
        primary_measure: Optional[str] = None,
        filters: Optional[dict[str, Any]] = None,
        dimensions: Optional[list[str]] = None,
        sql: Optional[str] = None,
    ) -> ConversationState:
        state = self.get_state(conversation_id)
        if question:
            state.last_question = question
        if domain:
            # If domain has changed significantly, reset irrelevant filters
            if state.last_domain and state.last_domain != domain:
                if self._is_major_domain_switch(state.last_domain, domain):
                    logger.info(
                        f"Domain switch detected ({state.last_domain} -> {domain}). Resetting active filters."
                    )
                    state.active_filters = {}
                    state.dimensions = []
            state.last_domain = domain
        if primary_measure:
            state.primary_measure = primary_measure
        if filters:
            state.active_filters.update(filters)
        if dimensions is not None:
            state.dimensions = dimensions
        if sql:
            state.last_sql = sql
        state.last_updated = datetime.now(timezone.utc)
        return state

    @staticmethod
    def _is_major_domain_switch(old_domain: str, new_domain: str) -> bool:
        """
        Check if moving from one domain to another warrants resetting old query filters.
        """
        related_clusters = [
            {"cane_crushing", "plotwise_supply", "transport_logistics", "mechanized_harvesting"},
            {"cane_registration", "cane_balance_area", "farmer_history"},
            {"closing_area_and_farmer_stats", "farmer_statistics"},
            {"rainfall_weather"},
            {"historical_sugar_recovery_rate"},
        ]
        for cluster in related_clusters:
            if old_domain in cluster and new_domain in cluster:
                return False
        return True


# Global singleton instance
conversation_state_manager = ConversationStateManager()
