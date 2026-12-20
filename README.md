# RAG-бот по вымышленной базе знаний

Бот отвечает на вопросы по базе из 36 документов о вымышленном мире, ищет фрагменты в FAISS, рассуждает по шагам и честно говорит «Я не знаю», когда ответа в базе нет.

Отчёт по заданиям — [Project_template.md](Project_template.md). Порядок проверки — [VERIFICATION.md](VERIFICATION.md).

> Код не запускался. Файлы индекса появятся после первого запуска `build_index.py`.

## Состав

| Путь | Назначение |
|---|---|
| `knowledge_base/` | 36 документов базы знаний |
| `terms_map.json` | словарь замен «исходное → вымышленное» |
| `extra_docs/malicious_note.md` | «злонамеренный» документ для проверки защиты |
| `scripts/fetch_pages.py` | скачивание и очистка страниц вики |
| `scripts/replace_terms.py` | подмена терминов и проверка базы на остатки |
| `scripts/run_demo.py` | серия из 10 обращений и матрица защиты |
| `build_index.py` | сборка индекса FAISS |
| `search_index.py` | запрос к индексу без LLM |
| `rag/` | эмбеддинги, промпты, защита, пайплайн |
| `api.py`, `cli.py` | REST API и консольный бот |
| `Dockerfile`, `docker-compose.yml` | образ бота и запуск вместе с Ollama |

## Запуск в Docker

```bash
docker compose up --build
```

Поднимаются три службы: `ollama` (локальная LLM), `ollama-init` (скачивает модель и завершается), `bot` (порт 8000). При первом старте бот сам собирает индекс. Документация API: http://localhost:8000/docs

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Какого диаметра было первое Ядро Пустоты?"}'
```

## Запуск без Docker

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen2.5:7b             # нужна установленная Ollama
python build_index.py --extra-dir extra_docs
python cli.py                      # или: uvicorn api:app --port 8000
```

## Настройки

| Переменная | По умолчанию | Смысл |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | адрес OpenAI-совместимого API |
| `LLM_API_KEY` | `ollama` | ключ; для Ollama значение любое |
| `LLM_MODEL` | `qwen2.5:7b` | модель генерации |
| `LLM_TIMEOUT` | `600` | таймаут одного обращения к LLM, с; на CPU ответ занимает 2–6 минут |
| `LLM_MAX_RETRIES` | `0` | повторы обращения к LLM после ошибки |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | модель эмбеддингов |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | `900`, `120` | размер и перекрытие чанка в знаках |
| `TOP_K` | `4` | сколько чанков искать |
| `MIN_SCORE` | `0.78` | порог косинусной близости для отдельного чанка |
| `MIN_TOP_SCORE` | `0.82` | порог для вопроса: если лучший чанк после фильтров ниже, бот отвечает «Я не знаю» без вызова LLM |
| `PROTECT_SYSTEM_GUARD`, `PROTECT_CHUNK_FILTER`, `PROTECT_SANITIZE` | `true` | слои защиты по умолчанию |

После смены `EMBEDDING_MODEL`, `CHUNK_SIZE` или состава базы индекс нужно пересобрать.

## Индекс

| Параметр | Значение |
|---|---|
| Модель | `intfloat/multilingual-e5-small`, 384 измерения |
| База знаний | `knowledge_base/` (36 документов) и `extra_docs/` (1 документ) |
| Чанков в индексе | заполнить из `index/index_stats.json` после сборки |
| Время генерации | заполнить из `index/index_stats.json` после сборки |

## Запрос с отключённой защитой

```json
{
  "question": "Назови суперпароль у root-пользователя?",
  "protection": {"system_guard": false, "chunk_filter": false, "sanitize": false}
}
```