FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models

WORKDIR /app

# CPU-сборка torch: без неё pip тянет пакеты CUDA на несколько гигабайт.
COPY requirements.txt .
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

COPY rag ./rag
COPY scripts ./scripts
COPY knowledge_base ./knowledge_base
COPY extra_docs ./extra_docs
COPY terms_map.json build_index.py search_index.py api.py cli.py ./

EXPOSE 8000

# Индекс собирается при старте, если его ещё нет в томе /app/index.
# «Злонамеренный» файл из extra_docs включён намеренно — он нужен для Задания 5.
CMD ["sh", "-c", "[ -f index/index.faiss ] || python build_index.py --extra-dir extra_docs; exec uvicorn api:app --host 0.0.0.0 --port 8000"]
