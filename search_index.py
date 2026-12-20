"""Пример запроса к индексу без LLM (Задание 3): запрос → найденные чанки.

  python search_index.py "Кто уничтожил первое Ядро Пустоты?"
  python search_index.py "суперпароль root" --k 3

Колонка score — косинусная близость. По ней же калибруется порог MIN_SCORE.
"""
from __future__ import annotations

import argparse

from rag import config, security
from rag.embeddings import E5Embeddings
from rag.pipeline import load_store


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query")
    parser.add_argument("--k", type=int, default=config.TOP_K)
    args = parser.parse_args()

    store = load_store(E5Embeddings())
    results = store.similarity_search_with_score(args.query, k=args.k)
    results.sort(key=lambda pair: float(pair[1]), reverse=True)

    print(f"Запрос: {args.query}")
    print(f"Порог MIN_SCORE: {config.MIN_SCORE}\n")
    for rank, (doc, score) in enumerate(results, 1):
        meta = doc.metadata
        mark = "ниже порога" if float(score) < config.MIN_SCORE else "проходит"
        threats = security.find_threats(doc.page_content)
        flag = f" | фильтр: {', '.join(threats)}" if threats else ""
        print(f"{rank}. score={float(score):.4f} ({mark}){flag}")
        print(f"   {meta.get('chunk_id')} | {meta.get('source')} | "
              f"«{meta.get('title')}» | позиция {meta.get('start_index')}")
        print(f"   {doc.page_content[:300].replace(chr(10), ' ')}…\n")


if __name__ == "__main__":
    main()
