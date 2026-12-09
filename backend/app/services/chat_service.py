from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, ChatSession
from app.services.intent import ChatIntent, IntentExtractor, RuleBasedIntentExtractor
from app.services.mcp_client import MarketBriefMCPClient, MCPToolCaller


class ChatOrchestrator:
    """Coordinates intent extraction, MCP tool calls, clarification, and citations."""

    def __init__(
        self,
        mcp_client: MCPToolCaller | None = None,
        intent_extractor: IntentExtractor | None = None,
    ) -> None:
        self._mcp = mcp_client or MarketBriefMCPClient()
        self._extractor = intent_extractor or RuleBasedIntentExtractor()

    async def handle_message(
        self,
        db: Session,
        user_id: uuid.UUID,
        message_text: str,
        session_id: uuid.UUID | None = None,
    ) -> tuple[ChatSession, ChatMessage]:
        cleaned_msg = message_text.strip()
        session = self._get_or_create_session(db, user_id, session_id)

        user_msg = ChatMessage(
            session_id=session.id,
            role="user",
            content=cleaned_msg,
        )
        db.add(user_msg)
        db.flush()

        tool_trace: list[dict[str, Any]] = []

        if session.pending_question:
            original_question = session.pending_question
            intent: ChatIntent = (session.pending_intent or "both")  # type: ignore[assignment]
            company_query = cleaned_msg
            is_clarification_followup = True
        else:
            extracted = self._extractor.extract(cleaned_msg)
            original_question = cleaned_msg
            intent = extracted.intent
            company_query = extracted.company_query
            is_clarification_followup = False

        lookup = await self._mcp.call_tool("lookup_company", {"query": company_query})
        tool_trace.append(
            {
                "tool": "lookup_company",
                "args": {"query": company_query},
                "status": lookup.get("status"),
            }
        )

        if lookup.get("status") != "resolved" or not lookup.get("match"):
            session.pending_question = original_question
            session.pending_intent = intent
            candidates = lookup.get("candidates") or []
            reply_text = lookup.get(
                "message",
                "Could you clarify which company or exchange you mean?",
            )
            citations = {
                "clarification_required": True,
                "pending_question": original_question,
                "candidates": candidates,
                "tool_trace": tool_trace,
            }
            assistant_msg = ChatMessage(
                session_id=session.id,
                role="assistant",
                content=reply_text,
                citations=citations,
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(session)
            db.refresh(assistant_msg)
            return session, assistant_msg

        # Company is confirmed; clear any pending clarification state.
        session.pending_question = None
        session.pending_intent = None
        match = lookup["match"]

        history_data: dict[str, Any] | None = None
        quote_data: dict[str, Any] | None = None

        if intent in ("performance", "both") and match.get("has_local_history") and match.get("listing_id"):
            history_data = await self._mcp.call_tool(
                "get_historical_prices",
                {"listing_id": match["listing_id"], "days": 30},
            )
            tool_trace.append(
                {
                    "tool": "get_historical_prices",
                    "args": {"listing_id": match["listing_id"], "days": 30},
                    "status": "ok" if history_data.get("found") else "missing",
                }
            )

        if intent in ("quote", "both"):
            quote_args: dict[str, Any] = {"provider_symbol": match["provider_symbol"]}
            if match.get("listing_id"):
                quote_args["listing_id"] = match["listing_id"]
            quote_data = await self._mcp.call_tool("get_latest_quote", quote_args)
            tool_trace.append(
                {
                    "tool": "get_latest_quote",
                    "args": quote_args,
                    "status": quote_data.get("status"),
                }
            )

        reply_text = self._compose_answer(
            match=match,
            intent=intent,
            original_question=original_question,
            is_clarification_followup=is_clarification_followup,
            history_data=history_data,
            quote_data=quote_data,
        )

        citations = {
            "clarification_required": False,
            "company": f"{match['name']} ({match['exchange']}:{match['ticker']})",
            "company_source": "company_catalog" if match.get("source") == "local" else "yahoo_symbol_search",
            "history": history_data,
            "quote": quote_data,
            "tool_trace": tool_trace,
        }
        assistant_msg = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=reply_text,
            citations=citations,
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(session)
        db.refresh(assistant_msg)
        return session, assistant_msg

    @staticmethod
    def _get_or_create_session(
        db: Session, user_id: uuid.UUID, session_id: uuid.UUID | None
    ) -> ChatSession:
        if session_id is not None:
            existing = db.scalar(
                select(ChatSession).where(
                    ChatSession.id == session_id,
                    ChatSession.user_id == user_id,
                )
            )
            if existing is None:
                raise PermissionError("Chat session not found.")
            return existing

        new_session = ChatSession(user_id=user_id)
        db.add(new_session)
        db.flush()
        return new_session

    @staticmethod
    def _compose_answer(
        match: dict[str, Any],
        intent: ChatIntent,
        original_question: str,
        is_clarification_followup: bool,
        history_data: dict[str, Any] | None,
        quote_data: dict[str, Any] | None,
    ) -> str:
        header = f"{match['name']} ({match['exchange']}:{match['ticker']})"
        parts: list[str] = []

        if is_clarification_followup:
            parts.append(f"Answering your original question (\"{original_question}\") for {header}:")

        if intent == "company_info":
            parts.append(f"{header}: {match['description']}")
            return "\n\n".join(parts)

        if history_data and history_data.get("found") and history_data.get("has_local_history"):
            ret = history_data.get("return_pct")
            sign = "+" if ret is not None and ret >= 0 else ""
            parts.append(
                f"30-Day Historical Performance ({history_data['start_date']} to {history_data['end_date']}, "
                f"source: {history_data['source']}): {sign}{ret}% return, "
                f"High {history_data['period_high']} / Low {history_data['period_low']} {history_data['currency']}, "
                f"Latest local close {history_data['latest_close']}."
            )
        elif intent in ("performance", "both") and not match.get("has_local_history"):
            parts.append(
                f"No local historical price dataset is stored for {header}; showing latest available quote only."
            )

        if quote_data is not None:
            if quote_data.get("status") == "ok" and quote_data.get("price") is not None:
                flags: list[str] = []
                if quote_data.get("is_delayed"):
                    flags.append("delayed")
                if quote_data.get("is_stale"):
                    flags.append("stale/market closed")
                if quote_data.get("cache_hit"):
                    flags.append("cached")
                flag_str = f" [{', '.join(flags)}]" if flags else ""
                parts.append(
                    f"Latest Quote (source: {quote_data['source']}, as of {quote_data['as_of']}){flag_str}: "
                    f"{quote_data['price']:.2f} {quote_data.get('currency') or match['currency']}."
                )
            else:
                reason = quote_data.get("message") or quote_data.get("status") or "unavailable"
                parts.append(f"Latest Quote: Currently unavailable ({reason}).")

        if not parts:
            parts.append(f"{header}: {match['description']}")

        return "\n\n".join(parts)
