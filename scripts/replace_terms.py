"""Подмена терминов исходной вселенной на вымышленные по словарю terms_map.json.

Два режима:

  Замена:    python scripts/replace_terms.py --src raw_pages --dst knowledge_base
  Проверка:  python scripts/replace_terms.py --check knowledge_base

Замена идёт от длинных терминов к коротким, чтобы «Darth Vader» заменился раньше,
чем «Vader». Для русских терминов учитываются падежные окончания: слово
сопоставляется по основе («Вейдер», «Вейдера», «Вейдеру»). Подставляется
всегда словарная (начальная) форма, поэтому после автозамены русский текст
нужно вычитать и согласовать падежи вручную.

Режим проверки ничего не меняет: он ищет в готовой базе остатки исходных
терминов и завершается с кодом 1, если что-то нашёл.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MAP = ROOT / "terms_map.json"

CYRILLIC = re.compile(r"[А-Яа-яЁё]")
VOWEL_ENDINGS = "аеёиоуыэюяйь"

# Исходные термины, совпадающие с обычными русскими словами. Автозамена их
# трогает, а проверка только предупреждает: совпадение надо смотреть глазами.
AMBIGUOUS = {"Сила", "Хот", "Тид", "Палач", "Сенат", "сенатор", "Империя",
             "Император", "Республика", "клон", "Внешнее Кольцо"}


def load_map(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def word_pattern(word: str) -> str:
    """Шаблон для одного слова термина."""
    if not CYRILLIC.search(word):
        return re.escape(word)
    stem = word
    if len(word) >= 5 and word[-1].lower() in VOWEL_ENDINGS:
        stem = word[:-1]
    return re.escape(stem) + r"[а-яё]{0,3}"


def term_pattern(term: str) -> re.Pattern[str]:
    words = term.split()
    body = r"[\s\-]+".join(word_pattern(w) for w in words)
    flags = re.UNICODE
    # Латиница и термины со строчной буквы — без учёта регистра.
    # Русские имена собственные — с учётом, иначе «Сила» поймает «сила».
    if not CYRILLIC.search(term) or term[0].islower():
        flags |= re.IGNORECASE
    return re.compile(rf"(?<![\w]){body}(?![\w])", flags)


def compile_map(terms: dict[str, str]) -> list[tuple[str, str, re.Pattern[str]]]:
    ordered = sorted(terms.items(), key=lambda kv: len(kv[0]), reverse=True)
    return [(src, dst, term_pattern(src)) for src, dst in ordered if src != dst]


def replace_text(text: str, compiled) -> tuple[str, int]:
    total = 0
    for _src, dst, pattern in compiled:
        text, n = pattern.subn(dst, text)
        total += n
    return text, total


def run_replace(src: Path, dst: Path, compiled) -> int:
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src.iterdir() if p.suffix in {".txt", ".md"})
    if not files:
        print(f"В {src} нет файлов .txt/.md")
        return 1
    for path in files:
        text = path.read_text(encoding="utf-8")
        new_text, n = replace_text(text, compiled)
        (dst / path.name).write_text(new_text, encoding="utf-8")
        print(f"{path.name}: замен {n}")
    print(f"Готово: {len(files)} файлов → {dst}. Русские тексты вычитать вручную.")
    return 0


def run_check(folder: Path, compiled) -> int:
    hard, soft = [], []
    for path in sorted(folder.rglob("*")):
        if path.suffix not in {".txt", ".md"}:
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for src, _dst, pattern in compiled:
                for match in pattern.finditer(line):
                    item = (path.name, lineno, src, match.group(0))
                    (soft if src in AMBIGUOUS else hard).append(item)
    for name, lineno, src, found in soft:
        print(f"ПРОВЕРИТЬ ГЛАЗАМИ  {name}:{lineno}  «{found}» (похоже на «{src}»)")
    for name, lineno, src, found in hard:
        print(f"ОСТАТОК            {name}:{lineno}  «{found}» (термин «{src}»)")
    print(f"Остатков: {len(hard)}, на ручную проверку: {len(soft)}")
    return 1 if hard else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP)
    parser.add_argument("--src", type=Path, help="папка с исходными текстами")
    parser.add_argument("--dst", type=Path, help="папка для текстов после замены")
    parser.add_argument("--check", type=Path, help="папка готовой базы для проверки")
    args = parser.parse_args()

    compiled = compile_map(load_map(args.map))
    if args.check:
        return run_check(args.check, compiled)
    if args.src and args.dst:
        return run_replace(args.src, args.dst, compiled)
    parser.error("нужно указать либо --check, либо пару --src и --dst")
    return 2


if __name__ == "__main__":
    sys.exit(main())
