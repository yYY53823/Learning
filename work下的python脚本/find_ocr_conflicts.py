from __future__ import annotations

import json
import re
from pathlib import Path

from spellchecker import SpellChecker


def distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for index_a, char_a in enumerate(a, 1):
        current = [index_a]
        for index_b, char_b in enumerate(b, 1):
            current.append(min(
                current[-1] + 1,
                previous[index_b] + 1,
                previous[index_b - 1] + (char_a != char_b),
            ))
        previous = current
    return previous[-1]


base = Path(__file__).resolve().parent / "import_vocab"
rows = json.loads((base / "ocr_disagreements.json").read_text(encoding="utf-8"))
spell = SpellChecker(distance=2)
results = []
for row in rows:
    full = row["full"].lower()
    crop = re.sub(r"^[^a-z]+|[^a-z]+$", "", row["crop"].lower())
    if not re.fullmatch(r"[a-z]+", full) or not re.fullmatch(r"[a-z]+", crop):
        continue
    if full == crop or abs(len(full) - len(crop)) > 2 or distance(full, crop) > 2:
        continue
    full_known = full not in spell.unknown([full])
    crop_known = crop not in spell.unknown([crop])
    full_freq = spell.word_frequency.dictionary.get(full, 0)
    crop_freq = spell.word_frequency.dictionary.get(crop, 0)
    if crop_known and (not full_known or crop_freq > full_freq * 3):
        results.append({**row, "crop_clean": crop, "full_freq": full_freq, "crop_freq": crop_freq})
print(json.dumps(results, ensure_ascii=False, indent=2))
