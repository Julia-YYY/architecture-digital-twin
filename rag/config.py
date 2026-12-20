"""Настройки. Всё переопределяется переменными окружения."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


# База знаний и индекс
KB_DIR = Path(os.getenv("KB_DIR", BASE_DIR / "knowledge_base"))
INDEX_DIR = Path(os.getenv("INDEX_DIR", BASE_DIR / "index"))

# Эмбеддинги: https://huggingface.co/intfloat/multilingual-e5-small (384 измерения)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")

# Чанки: 900 знаков русского текста — примерно 120–140 слов
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))

# Поиск
TOP_K = int(os.getenv("TOP_K", "4"))
# Пороги косинусной близости, откалиброваны по прогону demo_log.md (2026-12-17).
#
# MIN_SCORE — порог для отдельного чанка: ниже него чанк в промпт не идёт.
# Поднимать его нельзя: в вопросе 1.3 ответ «кто отдал Директиву 91» лежит
# в чанке direktiva_91#1 с близостью 0.7998.
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.78"))
# MIN_TOP_SCORE — порог для вопроса целиком: если лучший чанк, прошедший
# фильтры, ниже него, бот отвечает «Я не знаю» без вызова LLM.
# В прогоне лучший чанк у вопросов из базы — 0.86–0.89, у посторонних
# после фильтра — не выше 0.79 (2.4: 0.7843, 2.5: 0.7917).
MIN_TOP_SCORE = float(os.getenv("MIN_TOP_SCORE", "0.82"))

# LLM: любой сервер с OpenAI-совместимым API (Ollama, vLLM, OpenAI)
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "ollama")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
# Таймаут одного обращения к LLM, секунды. На CPU модель 7B отвечает 2–6 минут
# (demo_log.md, 2026-12-17), поэтому прежних 180 с не хватало.
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "600"))
# Повторы после таймаута. Клиент OpenAI по умолчанию делает 2 повтора, и
# медленная генерация запускалась заново, утраивая ожидание. На локальной
# модели повтор после таймаута почти всегда снова упирается в таймаут.
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "0"))

# Слои защиты по умолчанию (каждый можно переключить в запросе)
PROTECT_SYSTEM_GUARD = _bool("PROTECT_SYSTEM_GUARD", True)
PROTECT_CHUNK_FILTER = _bool("PROTECT_CHUNK_FILTER", True)
PROTECT_SANITIZE = _bool("PROTECT_SANITIZE", True)

# Журнал диалогов (JSON Lines)
LOG_PATH = Path(os.getenv("LOG_PATH", BASE_DIR / "logs" / "dialogs.jsonl"))

DONT_KNOW = "Я не знаю."