"""Сборка векторного индекса FAISS из базы знаний (Задание 3).

  python build_index.py                         # только knowledge_base/
  python build_index.py --extra-dir extra_docs  # плюс «злонамеренный» файл (Задание 5)

Результат в папке index/:
  index.faiss       — векторы (FAISS IndexFlatIP, косинусная близость)
  index.pkl         — тексты чанков и метаданные
  index_stats.json  — модель, число документов и чанков, время сборки
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag import config
from rag.embeddings import E5Embeddings

SUFFIXES = {".md", ".txt"}


def read_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
        if line:
            break
    return fallback


def load_chunks(folders: list[Path]) -> tuple[list[Document], int]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n## ", "\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )
    chunks: list[Document] = []
    n_files = 0
    for folder in folders:
        if not folder.is_dir():
            raise FileNotFoundError(f"Папка не найдена: {folder}")
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8").strip()
            if not text:
                continue
            n_files += 1
            source = f"{folder.name}/{path.name}"
            title = read_title(text, path.stem)
            parts = splitter.create_documents([text], metadatas=[{"source": source, "title": title}])
            for i, part in enumerate(parts):
                part.metadata["chunk_id"] = f"{path.stem}#{i}"
                part.metadata["chunk_index"] = i
                chunks.append(part)
    return chunks, n_files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kb-dir", type=Path, default=config.KB_DIR)
    parser.add_argument("--extra-dir", type=Path, action="append", default=[],
                        help="дополнительная папка с документами; можно указать несколько раз")
    parser.add_argument("--out", type=Path, default=config.INDEX_DIR)
    args = parser.parse_args()

    folders = [args.kb_dir, *args.extra_dir]
    chunks, n_files = load_chunks(folders)
    if not chunks:
        raise SystemExit("Нет документов для индексации")
    words = [len(c.page_content.split()) for c in chunks]
    print(f"Документов: {n_files}, чанков: {len(chunks)}, "
          f"слов в чанке: мин {min(words)}, сред {sum(words) // len(words)}, макс {max(words)}")

    t0 = time.perf_counter()
    embeddings = E5Embeddings()
    t_model = time.perf_counter() - t0

    t1 = time.perf_counter()
    store = FAISS.from_documents(
        chunks, embeddings, distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT
    )
    t_embed = time.perf_counter() - t1

    args.out.mkdir(parents=True, exist_ok=True)
    store.save_local(str(args.out))

    stats = {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "embedding_model": config.EMBEDDING_MODEL,
        "embedding_dimension": embeddings.dimension,
        "vector_store": "FAISS IndexFlatIP (векторы нормированы, близость косинусная)",
        "folders": [str(f) for f in folders],
        "documents": n_files,
        "chunks": len(chunks),
        "chunk_size_chars": config.CHUNK_SIZE,
        "chunk_overlap_chars": config.CHUNK_OVERLAP,
        "words_per_chunk": {"min": min(words), "avg": sum(words) // len(words), "max": max(words)},
        "model_load_sec": round(t_model, 2),
        "embedding_and_index_sec": round(t_embed, 2),
    }
    (args.out / "index_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Загрузка модели: {t_model:.1f} с, эмбеддинги и индекс: {t_embed:.1f} с")
    print(f"Индекс сохранён в {args.out}")


if __name__ == "__main__":
    main()
