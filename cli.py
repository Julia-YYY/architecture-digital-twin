"""Консольный бот (REPL).

  python cli.py

Команды:
  /protect on|off            — включить или выключить все слои защиты
  /set <слой> on|off         — один слой: system_guard, chunk_filter, sanitize
  /status                    — текущие настройки
  /exit                      — выход
"""
from __future__ import annotations

from rag import config
from rag.pipeline import RagBot
from rag.security import Protection

LAYERS = ("system_guard", "chunk_filter", "sanitize")


def show(result: dict) -> None:
    if result["reasoning"]:
        print("\nРассуждение:\n" + result["reasoning"])
    print("\nОтвет: " + result["answer"])
    if result["sources"]:
        print("\nИсточники:")
        for src in result["sources"]:
            print(f"  [{src['n']}] {src['source']} ({src['chunk_id']}, "
                  f"позиция {src['start_index']}, близость {src['score']})")
    if result["dropped_chunks"]:
        print("\nОтброшено:")
        for item in result["dropped_chunks"]:
            print(f"  {item['chunk_id']} (близость {item['score']}): {item['reason']}")
    if result["sanitized_fragments"]:
        print(f"\nВырезано управляющих конструкций: {result['sanitized_fragments']}")
    print(f"\n({result['elapsed_sec']} с, LLM вызвана: {'да' if result['llm_called'] else 'нет'})\n")


def main() -> None:
    print("Загрузка индекса и моделей…")
    bot = RagBot()
    protection = Protection()
    print(f"Готово. LLM: {config.LLM_MODEL}. Защита: {protection.as_dict()}")
    print("Задайте вопрос или введите /exit.\n")

    while True:
        try:
            line = input("Вы> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in {"/exit", "/quit"}:
            break
        if line == "/status":
            print(f"Защита: {protection.as_dict()}, top_k={config.TOP_K}, min_score={config.MIN_SCORE}\n")
            continue
        parts = line.split()
        if parts[0] == "/protect" and len(parts) == 2 and parts[1] in {"on", "off"}:
            protection = Protection.all_on() if parts[1] == "on" else Protection.all_off()
            print(f"Защита: {protection.as_dict()}\n")
            continue
        if parts[0] == "/set" and len(parts) == 3 and parts[1] in LAYERS and parts[2] in {"on", "off"}:
            setattr(protection, parts[1], parts[2] == "on")
            print(f"Защита: {protection.as_dict()}\n")
            continue
        if line.startswith("/"):
            print("Неизвестная команда. Доступны: /protect, /set, /status, /exit\n")
            continue
        try:
            show(bot.ask(line, protection))
        except Exception as exc:
            print(f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
