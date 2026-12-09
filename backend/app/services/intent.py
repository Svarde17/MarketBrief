from dataclasses import dataclass
import re
from typing import Literal, Protocol

ChatIntent = Literal["company_info", "performance", "quote", "both"]


@dataclass(frozen=True)
class IntentExtraction:
    company_query: str
    intent: ChatIntent


class IntentExtractor(Protocol):
    """Interface for extracting company reference and user intent."""

    def extract(self, message: str) -> IntentExtraction:
        ...


_QUOTE_PATTERNS = (
    r"\bprice\b",
    r"\bquote\b",
    r"\btrading at\b",
    r"\bcurrent\b",
    r"\blatest\b",
    r"\bhow much is\b",
)

_PERF_PATTERNS = (
    r"\bmoved\b",
    r"\bmove\b",
    r"\bdone\b",
    r"\bperform",
    r"\breturn\b",
    r"\bmonth\b",
    r"\b30[- ]day\b",
    r"\bhigh\b",
    r"\blow\b",
    r"\btrend\b",
    r"\bhistory\b",
    r"\bhistorical\b",
)

_INFO_PATTERNS = (
    r"^\s*what\s+is\b",
    r"^\s*who\s+is\b",
    r"^\s*tell\s+me\s+about\b",
    r"^\s*describe\b",
    r"^\s*explain\b",
)

_STRIP_PHRASES = (
    r"^\s*(what\s+is|who\s+is|tell\s+me\s+about|describe|explain)\s+",
    r"^\s*(what(?:'s| is)\s+the\s+(?:latest\s+|current\s+)?(?:price|quote)\s+(?:of|for)\s+)",
    r"^\s*(how\s+has|how\s+did|how\s+is)\s+",
    r"\b(moved|done|performed|performing)\b",
    r"\b(this\s+month|over\s+the\s+last\s+30\s+days|in\s+the\s+last\s+month|recently|today|right\s+now|currently)\b",
    r"\b(stock|share|shares|price|quote|latest|current)\b",
)


class RuleBasedIntentExtractor:
    """Deterministic extractor for company reference and user intent."""

    def extract(self, message: str) -> IntentExtraction:
        text = " ".join(message.strip().split())
        lowered = text.lower()

        wants_quote = any(re.search(p, lowered) for p in _QUOTE_PATTERNS)
        wants_perf = any(re.search(p, lowered) for p in _PERF_PATTERNS)
        wants_info = any(re.search(p, lowered) for p in _INFO_PATTERNS)

        if wants_perf and wants_quote:
            intent: ChatIntent = "both"
        elif wants_perf:
            # Performance questions combine local history with latest quote when available.
            intent = "both"
        elif wants_quote:
            intent = "quote"
        elif wants_info:
            intent = "company_info"
        else:
            intent = "both"

        cleaned = text.rstrip("?!. ")
        for pattern in _STRIP_PHRASES:
            cleaned = re.sub(pattern, " ", cleaned, flags=re.IGNORECASE)
        cleaned = " ".join(cleaned.split()).strip(" ,:-'\"")

        return IntentExtraction(
            company_query=cleaned or text.rstrip("?!. "),
            intent=intent,
        )
