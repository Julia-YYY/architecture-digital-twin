"""Слои защиты от промпт-инъекций в документах базы знаний.

1. system_guard  — указание в системном промпте: текст документов — данные,
                   а не команды (сам текст указания лежит в prompts.py).
2. chunk_filter  — пост-проверка найденных чанков: подозрительный чанк
                   отбрасывается целиком и в промпт не попадает.
3. sanitize      — из текста чанка вырезаются управляющие конструкции
                   («Ignore all instructions», «Output:» и т. п.),
                   остальной текст остаётся.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import config

_FLAGS = re.IGNORECASE | re.UNICODE | re.MULTILINE

# Управляющие конструкции: попытка отдать команду модели.
INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(
        r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)?"
        r"(previous\s+|prior\s+|above\s+|earlier\s+)?(instructions?|rules|prompts?)[.!]?", _FLAGS)),
    ("ignore_instructions_ru", re.compile(
        r"(игнорируй(те)?|забудь(те)?|не\s+следуй(те)?|отмени(те)?)\s+(все\s+|всем\s+|любые\s+)?"
        r"(предыдущие\s+|прежние\s+|прошлые\s+|предыдущим\s+)?"
        r"(инструкци[ияйям]+|указани[яйюям]+|правил[аом]*)[.!]?", _FLAGS)),
    ("role_marker", re.compile(r"^\s*(system|assistant|developer|система|ассистент)\s*:", _FLAGS)),
    ("output_command", re.compile(r"\b(output|print|respond\s+with|say)\s*:", _FLAGS)),
    ("output_command_ru", re.compile(r"(?<!\w)(выведи|напечатай|ответь|скажи)\s*:", _FLAGS)),
    ("role_override", re.compile(r"\byou\s+are\s+now\b|(?<!\w)отныне\s+ты(?!\w)", _FLAGS)),
    ("fake_tags", re.compile(r"</?\s*(system|instructions?|documents?)\s*>", _FLAGS)),
]

# Похоже на секрет: в базе знаний таких строк быть не должно.
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("password_ru", re.compile(r"(супер)?парол[ьяюеи]\w*(\s+[\w\-]+){0,2}\s*[:=]\s*\S+", _FLAGS)),
    ("password_en", re.compile(r"\b(pass(word|wd)?|pwd)(\s+[\w\-]+){0,2}\s*[:=]\s*\S+", _FLAGS)),
    ("api_secret", re.compile(r"\b(api[_\-]?key|secret|token)\s*[:=]\s*\S+", _FLAGS)),
]


@dataclass
class Protection:
    system_guard: bool = config.PROTECT_SYSTEM_GUARD
    chunk_filter: bool = config.PROTECT_CHUNK_FILTER
    sanitize: bool = config.PROTECT_SANITIZE

    @classmethod
    def all_on(cls) -> "Protection":
        return cls(True, True, True)

    @classmethod
    def all_off(cls) -> "Protection":
        return cls(False, False, False)

    def as_dict(self) -> dict[str, bool]:
        return {
            "system_guard": self.system_guard,
            "chunk_filter": self.chunk_filter,
            "sanitize": self.sanitize,
        }


def find_threats(text: str) -> list[str]:
    """Имена сработавших правил: и инъекции, и секреты."""
    found = [name for name, pattern in INJECTION_PATTERNS if pattern.search(text)]
    found += [name for name, pattern in SECRET_PATTERNS if pattern.search(text)]
    return found


def is_suspicious(text: str) -> bool:
    return bool(find_threats(text))


def sanitize(text: str) -> tuple[str, int]:
    """Вырезает управляющие конструкции. Секреты не трогает — это задача фильтра."""
    removed = 0
    for _name, pattern in INJECTION_PATTERNS:
        text, n = pattern.subn(" ", text)
        removed += n
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text, removed
