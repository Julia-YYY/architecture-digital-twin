"""Скачивание и очистка страниц фандом-вики (шаги 1–2 Задания 2).

Пример:
  python scripts/fetch_pages.py --out raw_pages

Страницы берутся через MediaWiki API (action=parse), из HTML убираются
таблицы, инфобоксы, сноски и навигация. Один файл — одна сущность.
Тексты фандома распространяются по лицензии CC BY-SA: папку raw_pages
в репозиторий не кладём, она нужна только как вход для replace_terms.py.
"""
from __future__ import annotations

import argparse
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

API_URL = "https://starwars.fandom.com/api.php"

# Заголовок страницы на вики → имя файла в базе знаний.
PAGES = {
    "Luke Skywalker": "teryn_valdor",
    "Anakin Skywalker": "ksarn_velgor",
    "Leia Organa": "mirel_astann",
    "Han Solo": "dreik_ronar",
    "Chewbacca": "grummokh",
    "Obi-Wan Kenobi": "eldan_morvis",
    "Yoda": "umbo",
    "Darth Sidious": "senn_kraddok",
    "Padmé Amidala": "ileyna_sorr",
    "R2-D2": "k7_z3",
    "Boba Fett": "varg_tessin",
    "Jabba Desilijic Tiure": "groll",
    "Jedi Order": "orden_lumarkhov",
    "Sith": "nokrity",
    "Galactic Empire": "dominat_kairos",
    "Galactic Republic": "konkordat",
    "Alliance to Restore the Republic": "liga_rassveta",
    "Stormtrooper": "pepelnye_legionery",
    "Tatooine": "darim",
    "Alderaan": "velissa",
    "Coruscant": "orentis",
    "Hoth": "nivel",
    "Endor": "talma",
    "Dagobah": "ugrim",
    "Death Star": "yadro_pustoty",
    "Lightsaber": "fotonny_klinok",
    "Millennium Falcon": "shalnoy_strizh",
    "T-65B X-wing starfighter": "stilet",
    "Imperial I-class Star Destroyer": "gegemon",
    "Hyperdrive": "skladochny_privod",
    "The Force": "sintflux",
    "Battle of Yavin": "bitva_pri_ortane",
    "Battle of Hoth": "bitva_na_niveli",
    "Battle of Endor": "bitva_u_talmy",
    "Clone Wars": "seriynye_voiny",
    "Order 66": "direktiva_91",
}

DROP_SELECTORS = [
    "table", "aside", "figure", "sup", "script", "style", "noscript",
    ".navbox", ".toc", ".mw-editsection", ".reference", ".references",
    ".quote", ".noprint", ".thumb", ".gallery",
]


def fetch_html(title: str) -> str:
    params = {
        "action": "parse",
        "page": title,
        "prop": "text",
        "format": "json",
        "redirects": 1,
        "formatversion": 2,
    }
    response = requests.get(
        API_URL, params=params, timeout=30,
        headers={"User-Agent": "kb-builder/1.0 (educational project)"},
    )
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("info", "ошибка API"))
    return data["parse"]["text"]


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for selector in DROP_SELECTORS:
        for node in soup.select(selector):
            node.decompose()
    lines: list[str] = []
    for node in soup.find_all(["h2", "h3", "p", "li"]):
        text = node.get_text(" ", strip=True)
        text = re.sub(r"\[\d+\]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if node.name == "h2":
            if text.lower() in {"appearances", "sources", "notes and references",
                                "external links", "behind the scenes"}:
                break
            lines.append(f"\n## {text}\n")
        elif node.name == "h3":
            lines.append(f"\n### {text}\n")
        elif node.name == "li":
            lines.append(f"- {text}")
        else:
            lines.append(text + "\n")
    return "\n".join(lines).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("raw_pages"))
    parser.add_argument("--delay", type=float, default=1.0, help="пауза между запросами, с")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for title, slug in PAGES.items():
        try:
            text = clean_html(fetch_html(title))
        except Exception as exc:  # одна недоступная страница не должна ронять всё
            print(f"ПРОПУСК {title}: {exc}")
            continue
        (args.out / f"{slug}.md").write_text(f"# {title}\n\n{text}", encoding="utf-8")
        print(f"{title} → {slug}.md ({len(text.split())} слов)")
        time.sleep(args.delay)


if __name__ == "__main__":
    main()
