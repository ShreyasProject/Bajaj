"""Loan query endpoints: /loan/chat and /loan/voice-query.

Flow: Auth identity -> Intent -> Cache -> DB -> Business Logic -> Template or
LLM fallback -> JSON response with latency, token usage and request id.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.auth.security import get_current_customer
from app.cache import CacheService, get_cache
from app.database import database
from app.intent.detector import detect_intent
from app.llm.provider import get_llm_provider
from app.llm.templates import SYSTEM_PROMPT, build_llm_context, build_user_prompt
from app.loan.responses import build_template_answer
from app.loan.service import LoanService
from app.observability.logging_setup import get_logger
from app.observability.metrics import metrics
from app.repositories import SQLiteCustomerRepository
from app.schemas.loan import ChatQuery, StandardResponse
from app.speech.transcriber import get_transcriber
from app.utils.timing import Timer

router = APIRouter(prefix="/loan", tags=["Loan"])
logger = get_logger(__name__)
_repo = SQLiteCustomerRepository(database)
_service = LoanService(_repo)
_cache: CacheService = get_cache()
_llm = get_llm_provider()
_transcriber = get_transcriber()

# Intents that are answered deterministically with zero token usage.
DETERMINISTIC_INTENTS = {
    "EMI",
    "BALANCE",
    "TENURE",
    "STATUS",
    "INTEREST",
    "LOAN_AMOUNT",
    "DISBURSEMENT",
    "DPD",
    "PAYMENT_HISTORY",
    "PROFILE",
}


def _handle_query(identity: dict, query: str, language: str = "en") -> StandardResponse:
    request_id = uuid.uuid4().hex
    timer = Timer()
    with timer:
        intent = detect_intent(query)
        customer = _service.get_customer(identity["customer_id"])
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found.")

        loan = customer.primary_loan()

        # Check cache for deterministic intents.
        if intent.value in DETERMINISTIC_INTENTS:
            hit, cached = _cache.get(customer.customer_id, intent.value)
            if hit and cached and cached.get("answer"):
                logger.info(
                    "cache_hit",
                    intent=intent.value,
                    request_id=request_id,
                    latency_ms=round(timer.elapsed_ms, 2),
                )
                cached["cache_hit"] = True
                cached["latency_ms"] = round(timer.elapsed_ms, 2)
                return StandardResponse(**cached)

            answer = build_template_answer(intent, customer, loan, _service)
            payload = {
                "answer": answer,
                "intent": intent.value,
                "latency_ms": round(timer.elapsed_ms, 2),
                "token_usage": 0,
                "request_id": request_id,
                "cache_hit": False,
                "source": "deterministic",
            }
            _cache.set(customer.customer_id, intent.value, payload)
            return StandardResponse(**payload)

        # Complex / summary intents -> template or LLM fallback.
        if intent.value == "SUMMARY":
            answer = build_template_answer(intent, customer, loan, _service)
            return StandardResponse(
                answer=answer,
                intent=intent.value,
                latency_ms=round(timer.elapsed_ms, 2),
                token_usage=0,
                request_id=request_id,
                source="deterministic",
            )

        # LLM fallback for complex explanations (repayment history, prepay, etc.).
        context = build_llm_context(customer, loan, _service)
        user_prompt = build_user_prompt(query, context, language)
        llm_timer = Timer()
        with llm_timer:
            answer, tokens = _llm.generate(SYSTEM_PROMPT, user_prompt)
        metrics.llm_call(_llm.name, tokens)
        logger.info(
            "llm_fallback",
            intent=intent.value,
            request_id=request_id,
            tokens=tokens,
            llm_time_ms=round(llm_timer.elapsed_ms, 2),
        )
        return StandardResponse(
            answer=answer,
            intent=intent.value,
            latency_ms=round(timer.elapsed_ms, 2),
            token_usage=tokens,
            request_id=request_id,
            source="llm",
        )


@router.post("/chat", response_model=StandardResponse)
async def chat(
    payload: ChatQuery,
    identity: dict = Depends(get_current_customer),
):
    return _handle_query(identity, payload.query, payload.language)


@router.post("/voice-query", response_model=StandardResponse)
async def voice_query(
    file: UploadFile = File(...),
    identity: dict = Depends(get_current_customer),
):
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file.")
    try:
        text = _transcriber.transcribe(audio_bytes)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not transcribe audio.")
    return _handle_query(identity, text)
