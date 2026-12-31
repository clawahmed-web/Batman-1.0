"""Regenerate docs/STATUS-BY-SECTION.md from docs/REQUIREMENTS-MATRIX.md.

Counts come from the matrix table, never from memory. Run from the repo root:

    python3 docs/scripts/status_by_section.py
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs" / "REQUIREMENTS-MATRIX.md"
OUT = ROOT / "docs" / "STATUS-BY-SECTION.md"

DONE, PART, NONE, GOV = "منفّذ", "جزئي", "مش بدأ", "حوكمة"
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
AR_MONTHS = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}


def ar(n: int) -> str:
    return str(n).translate(AR_DIGITS)


def short(text: str, limit: int = 60) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def main() -> int:
    section = None
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = (line[3:].strip(), [])
            sections.append(section)
            continue
        if section is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[1] not in (DONE, PART, NONE, GOV):
            continue
        section[1].append((cells[0], cells[1]))

    totals = {k: 0 for k in (DONE, PART, NONE, GOV)}
    for _, rows in sections:
        for _, status in rows:
            totals[status] += 1
    total = sum(totals.values())

    today = datetime.date.today()
    lines = [
        f"# حالة المصفوفة قسم بقسم — {ar(today.day)} {AR_MONTHS[today.month]} {ar(today.year)}",
        "",
        "الأرقام دي من `docs/REQUIREMENTS-MATRIX.md` في نفس الكوميت، محسوبة من الجدول مش من الذاكرة.",
        "",
        "**مهم:** «منفّذ» في المصفوفة معناها الكود موجود **وله مسار في التطبيق**. الوحدات اللي كودها متست بس مش موصول بالواجهة نزلت لـ«جزئي»، وقايمتها بالاسم في `docs/WIRED.md`.",
        "",
        f"**الإجمالي: {ar(total)} بند — {ar(totals[DONE])} منفّذ، {ar(totals[PART])} جزئي، "
        f"{ar(totals[NONE])} مش بدأ، {ar(totals[GOV])} حوكمة.**",
        "",
        "العمود الأخير = أول ٣ بنود لسه ناقصة في القسم (مش ترتيب أهمية، ده ترتيب الجدول).",
        "",
        "| القسم | مش بدأ | جزئي | منفّذ | أول ٣ بنود لسه ناقصة |",
        "|---|---|---|---|---|",
    ]
    for name, rows in sections:
        counts = {k: 0 for k in (DONE, PART, NONE, GOV)}
        for _, status in rows:
            counts[status] += 1
        missing = [t for t, s in rows if s != DONE and s != GOV][:3]
        cell = " ".join(f"{ar(i)}) {short(t)}" for i, t in enumerate(missing, 1))
        lines.append(f"| {name} | {ar(counts[NONE])} | {ar(counts[PART])} | {ar(counts[DONE])} | {cell} |")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {total} rows, {totals[DONE]} done, {totals[PART]} partial, "
          f"{totals[NONE]} not started, {totals[GOV]} governance")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
