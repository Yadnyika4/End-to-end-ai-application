"""
main.py
-------
FastAPI application entrypoint.

Responsibilities:
    - Create and configure the FastAPI app (CORS, metadata).
    - Register routes from routes.py.
    - Implement centralized exception handling so every error, expected or
      not, returns a structured JSON body (see models.ErrorResponse).
    - Log every request with timing, for basic observability.

Run with:
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import time

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from config import logger, settings
from routes import router

app = FastAPI(
    title="AI Application API",
    description=(
        "Production-style backend combining FastAPI, LangChain, and Gemini/OpenAI. "
        "Supports multi-turn chat, PDF upload & Q&A, and configurable-style "
        "document summarization."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# CORS - allow the Streamlit frontend (and any local dev origin) to call the API
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Request logging middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log method, path, status code, and duration for every request."""
    start_time = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000
    logger.info(
        "%s %s -> %d (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# ---------------------------------------------------------------------------
# Centralized exception handlers
# ---------------------------------------------------------------------------
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Ensure every HTTPException raised anywhere returns a structured JSON body."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "HTTPException", "detail": exc.detail, "status_code": exc.status_code},
    )


@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Catch Pydantic validation errors that escape route-level validation."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "ValidationError",
            "detail": str(exc),
            "status_code": status.HTTP_422_UNPROCESSABLE_ENTITY,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler so unexpected errors never leak a raw stack trace to clients."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "detail": "An unexpected error occurred. Please try again later.",
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
        },
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
app.include_router(router)


@app.get("/", tags=["Root"])
async def root():
    """Simple root endpoint pointing to interactive docs."""
    return {
        "message": "AI Application backend is running.",
        "docs": "/docs",
        "health": "/health",
        "llm_provider": settings.llm_provider,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
