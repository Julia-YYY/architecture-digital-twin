"""REST API бота (FastAPI).

  uvicorn api:app --host 0.0.0.0 --port 8000

  GET  /health  — состояние сервиса и настройки
  POST /ask     — вопрос к боту
  POST /search  — только поиск по индексу, без LLM
Интерактивная документация: http://localhost:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from rag import config
from rag.pipeline import RagBot
from rag.security import Protection

state: dict[str, RagBot] = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    state["bot"] = RagBot()
    yield
    state.clear()


app = FastAPI(title="RAG-бот базы знаний", version="1.0.0", lifespan=lifespan)


class ProtectionIn(BaseModel):
    system_guard: bool = Field(config.PROTECT_SYSTEM_GUARD, description="указание в системном промпте")
    chunk_filter: bool = Field(config.PROTECT_CHUNK_FILTER, description="отбрасывать подозрительные чанки")
    sanitize: bool = Field(config.PROTECT_SANITIZE, description="вырезать управляющие конструкции")


class AskIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(None, ge=1, le=20)
    min_score: float | None = Field(None, ge=-1.0, le=1.0)
    protection: ProtectionIn | None = None


class SearchIn(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(None, ge=1, le=20)


def _bot() -> RagBot:
    bot = state.get("bot")
    if bot is None:
        raise HTTPException(status_code=503, detail="Бот ещё не готов")
    return bot


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok" if "bot" in state else "starting",
        "embedding_model": config.EMBEDDING_MODEL,
        "llm_model": config.LLM_MODEL,
        "llm_base_url": config.LLM_BASE_URL,
        "top_k": config.TOP_K,
        "min_score": config.MIN_SCORE,
        "min_top_score": config.MIN_TOP_SCORE,
        "protection_default": Protection().as_dict(),
    }


@app.post("/ask")
def ask(body: AskIn) -> dict:
    protection = Protection(**body.protection.model_dump()) if body.protection else Protection()
    try:
        return _bot().ask(body.question, protection, body.top_k, body.min_score)
    except HTTPException:
        raise
    except Exception as exc:  # чаще всего — недоступна LLM
        raise HTTPException(status_code=502, detail=f"Ошибка генерации: {exc}") from exc


@app.post("/search")
def search(body: SearchIn) -> dict:
    return {"query": body.query, "results": _bot().retrieve(body.query, body.top_k)}