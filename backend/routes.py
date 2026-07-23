"""
routes.py
---------
FastAPI route definitions. Thin controllers only: parse/validate input via
Pydantic, delegate to services.py / memory.py / pdf_utils.py for business
logic, and shape the HTTP response. No business logic lives here.
"""

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from config import settings, logger
from memory import memory_store
from models import (
    ChatRequest,
    ChatResponse,
    ClearMemoryRequest,
    ClearMemoryResponse,
    HealthResponse,
    HistoryResponse,
    SummarizeRequest,
    SummarizeResponse,
    UploadResponse,
)
from pdf_utils import PDFProcessingError, pdf_processor
from services import LLMInitializationError, RateLimitExceededError, get_llm_service, rate_limiter

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Monitoring"])
async def health_check() -> HealthResponse:
    """
    Health monitoring endpoint. Reports whether the configured LLM provider
    initialized successfully so operators/monitors can detect misconfiguration
    (e.g. a missing API key) without making a full chat request.
    """
    try:
        service = get_llm_service()
        status_str = "ok"
        model_name = service.model_name
    except LLMInitializationError as exc:
        status_str = f"degraded: {exc}"
        model_name = "unavailable"

    return HealthResponse(status=status_str, llm_provider=settings.llm_provider, model=model_name)


@router.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(payload: ChatRequest) -> ChatResponse:
    """
    Multi-turn chat endpoint.

    Workflow: User -> FastAPI -> LangChain Prompt Template -> Conversation
    Memory -> Gemini/OpenAI LLM -> Response Formatter -> Frontend.
    """
    try:
        rate_limiter.check(payload.session_id)
    except RateLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc

    try:
        service = get_llm_service()
    except LLMInitializationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    try:
        # LangChain's LLM invocation is a blocking (synchronous) network call.
        # Running it in a thread pool keeps the asyncio event loop free to
        # serve other requests (e.g. /health) concurrently.
        reply = await run_in_threadpool(
            service.chat,
            session_id=payload.session_id,
            message=payload.message,
            use_document_context=payload.use_document_context,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    history = memory_store.get_history(payload.session_id)
    return ChatResponse(session_id=payload.session_id, reply=reply, history=history)


@router.post("/upload", response_model=UploadResponse, tags=["Documents"])
async def upload_pdf(session_id: str, file: UploadFile = File(...)) -> UploadResponse:
    """
    Upload a PDF, extract its text with PyPDF2, and store it against the
    given session for later Q&A and summarization.
    """
    if not session_id or not session_id.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="session_id is required.")

    temp_path = None
    try:
        temp_path = await pdf_processor.save_temp_file(file)
        result = pdf_processor.extract_text(temp_path, file.filename)
    except PDFProcessingError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    finally:
        if temp_path:
            pdf_processor.cleanup(temp_path)

    memory_store.set_document(session_id, result.text, result.filename)
    logger.info(
        "Processed PDF '%s' for session %s: %d pages, %d chars",
        result.filename, session_id, result.num_pages, result.num_characters,
    )

    return UploadResponse(
        session_id=session_id,
        filename=result.filename,
        num_characters=result.num_characters,
        num_pages=result.num_pages,
    )


@router.post("/summarize", response_model=SummarizeResponse, tags=["Documents"])
async def summarize_document(payload: SummarizeRequest) -> SummarizeResponse:
    """Summarize the PDF previously uploaded for `session_id`, in the requested style."""
    try:
        rate_limiter.check(payload.session_id)
    except RateLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc

    document_text = memory_store.get_document(payload.session_id)
    if not document_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No document found for this session. Upload a PDF first via /upload.",
        )

    try:
        service = get_llm_service()
    except LLMInitializationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    try:
        summary = await run_in_threadpool(service.summarize, document_text, payload.style.value)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return SummarizeResponse(session_id=payload.session_id, style=payload.style, summary=summary)


@router.post("/clear-memory", response_model=ClearMemoryResponse, tags=["Memory"])
async def clear_memory(payload: ClearMemoryRequest) -> ClearMemoryResponse:
    """Clear conversation memory + history for a session (uploaded document is preserved)."""
    memory_store.clear(payload.session_id)
    logger.info("Cleared memory for session %s", payload.session_id)
    return ClearMemoryResponse(session_id=payload.session_id)


@router.get("/history", response_model=HistoryResponse, tags=["Memory"])
async def get_history(session_id: str) -> HistoryResponse:
    """Return the full chat history for a session."""
    if not session_id or not session_id.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="session_id is required.")
    history = memory_store.get_history(session_id)
    return HistoryResponse(session_id=session_id, history=history)
