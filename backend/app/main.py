from contextlib import asynccontextmanager
from datetime import datetime, timezone
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import datasets, evaluations, exports, llm, metrics
from app.config import get_settings
from app.database.session import engine
from app.utils.exceptions import RAGEvaluationError
from app.utils.logger import logger

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting RAG Chatbot Evaluation Framework API")
    yield
    await engine.dispose()
    logger.info("Disposed database engine")


app = FastAPI(
    title="RAG Chatbot Evaluation Framework",
    description="Generic RAG chatbot evaluation platform using LiteLLM, RAGAS, and DeepEval.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RAGEvaluationError)
async def rag_evaluation_error_handler(request: Request, exc: RAGEvaluationError):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error_code": exc.error_code,
            "error_message": exc.message,
            "details": exc.details,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
        },
    )


@app.get("/health")
async def health_check() -> dict:
    return {"status": "ok"}


app.include_router(datasets.router, prefix="/api/v1/datasets", tags=["datasets"])
app.include_router(llm.router, prefix="/api/v1/llm", tags=["llm"])
app.include_router(metrics.router, prefix="/api/v1/metrics", tags=["metrics"])
app.include_router(evaluations.router, prefix="/api/v1/evaluations", tags=["evaluations"])
app.include_router(exports.router, prefix="/api/v1/exports", tags=["exports"])
