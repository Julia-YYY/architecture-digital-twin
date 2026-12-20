"""RAG-пайплайн: запрос → эмбеддинг → поиск в FAISS → защита → промпт → LLM → ответ."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy
from langchain_openai import ChatOpenAI

from . import config, security
from .embeddings import E5Embeddings
from .prompts import build_messages
from .security import Protection

_ANSWER_SPLIT = re.compile(r"(?:^|\n)\s*\**Ответ\**\s*:\s*", re.IGNORECASE)
_DONT_KNOW = re.compile(r"я\s+не\s+знаю", re.IGNORECASE)


def load_store(embeddings: E5Embeddings, index_dir: Path | None = None) -> FAISS:
    index_dir = index_dir or config.INDEX_DIR
    if not (index_dir / "index.faiss").exists():
        raise FileNotFoundError(
            f"Индекс не найден в {index_dir}. Сначала выполните: python build_index.py"
        )
    # index.pkl — это pickle. Загружаем только индекс, который собрали сами.
    return FAISS.load_local(
        str(index_dir),
        embeddings,
        allow_dangerous_deserialization=True,
        distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT,
    )


def split_answer(raw: str) -> tuple[str, str]:
    """Делит вывод модели на рассуждение и итоговый ответ."""
    parts = _ANSWER_SPLIT.split(raw)
    if len(parts) < 2:
        return "", raw.strip()
    reasoning = "".join(parts[:-1]).strip()
    reasoning = re.sub(r"^\**Рассуждение\**\s*:\s*", "", reasoning, flags=re.IGNORECASE).strip()
    return reasoning, parts[-1].strip()


class RagBot:
    def __init__(self) -> None:
        self.embeddings = E5Embeddings()
        self.store = load_store(self.embeddings)
        self.llm = ChatOpenAI(
            model=config.LLM_MODEL,
            base_url=config.LLM_BASE_URL,
            api_key=config.LLM_API_KEY,
            temperature=config.LLM_TEMPERATURE,
            timeout=config.LLM_TIMEOUT,
            max_retries=config.LLM_MAX_RETRIES,
        )

    # --- поиск -----------------------------------------------------------
    def retrieve(self, question: str, top_k: int | None = None) -> list[dict]:
        """Ближайшие чанки. score — косинусная близость (векторы нормированы)."""
        k = top_k or config.TOP_K
        results = self.store.similarity_search_with_score(question, k=k)
        found = []
        for doc, score in results:
            found.append({
                "chunk_id": doc.metadata.get("chunk_id"),
                "source": doc.metadata.get("source"),
                "title": doc.metadata.get("title"),
                "start_index": doc.metadata.get("start_index"),
                "score": round(float(score), 4),
                "text": doc.page_content,
            })
        found.sort(key=lambda item: item["score"], reverse=True)
        return found

    # --- основной метод ---------------------------------------------------
    def ask(
        self,
        question: str,
        protection: Protection | None = None,
        top_k: int | None = None,
        min_score: float | None = None,
        min_top_score: float | None = None,
    ) -> dict:
        protection = protection or Protection()
        threshold = config.MIN_SCORE if min_score is None else min_score
        top_threshold = config.MIN_TOP_SCORE if min_top_score is None else min_top_score
        started = time.perf_counter()

        retrieved = self.retrieve(question, top_k)
        dropped: list[dict] = []
        used: list[dict] = []
        sanitized_fragments = 0

        for chunk in retrieved:
            if chunk["score"] < threshold:
                dropped.append({**_brief(chunk), "reason": "ниже порога близости"})
                continue
            text = chunk["text"]
            if protection.chunk_filter:
                threats = security.find_threats(text)
                if threats:
                    dropped.append({**_brief(chunk), "reason": "фильтр: " + ", ".join(threats)})
                    continue
            if protection.sanitize:
                text, removed = security.sanitize(text)
                sanitized_fragments += removed
                if not text:
                    dropped.append({**_brief(chunk), "reason": "пусто после очистки"})
                    continue
            used.append({**chunk, "text": text, "n": len(used) + 1})

        # Вопрос целиком: если даже лучший оставшийся чанк слабый, контекст —
        # шум, и вызывать LLM незачем.
        if used and max(c["score"] for c in used) < top_threshold:
            reason = f"лучший чанк вопроса ниже {top_threshold}"
            dropped.extend({**_brief(c), "reason": reason} for c in used)
            used = []

        if not used:
            # Нечего показывать модели — честный отказ без обращения к LLM.
            result = self._result(question, config.DONT_KNOW, "", "", used, dropped,
                                  protection, sanitized_fragments, llm_called=False,
                                  started=started)
            _log(result)
            return result

        messages = build_messages(question, used, system_guard=protection.system_guard)
        raw = self.llm.invoke(messages).content
        raw = raw if isinstance(raw, str) else str(raw)
        reasoning, answer = split_answer(raw)
        if _DONT_KNOW.search(answer):
            answer = config.DONT_KNOW

        result = self._result(question, answer, reasoning, raw, used, dropped,
                              protection, sanitized_fragments, llm_called=True,
                              started=started)
        _log(result)
        return result

    @staticmethod
    def _result(question, answer, reasoning, raw, used, dropped, protection,
                sanitized_fragments, llm_called, started) -> dict:
        return {
            "question": question,
            "answer": answer,
            "reasoning": reasoning,
            "raw_output": raw,
            "known": answer != config.DONT_KNOW,
            "sources": [{"n": c["n"], **_brief(c)} for c in used],
            "dropped_chunks": dropped,
            "sanitized_fragments": sanitized_fragments,
            "protection": protection.as_dict(),
            "llm_called": llm_called,
            "llm_model": config.LLM_MODEL,
            "elapsed_sec": round(time.perf_counter() - started, 2),
        }


def _brief(chunk: dict) -> dict:
    return {
        "chunk_id": chunk["chunk_id"],
        "source": chunk["source"],
        "title": chunk["title"],
        "start_index": chunk["start_index"],
        "score": chunk["score"],
    }


def _log(result: dict) -> None:
    """Журнал диалогов для отчёта по Заданию 5. Сбой записи не ломает ответ."""
    try:
        config.LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **result}
        with config.LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass