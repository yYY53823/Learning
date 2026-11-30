from __future__ import annotations

import json
from pathlib import Path

from spellchecker import SpellChecker


base = Path(__file__).resolve().parent / "import_vocab"
words = json.loads((base / "prepared_words.json").read_text(encoding="utf-8"))
spell = SpellChecker(distance=2)
unknown = spell.unknown(item["english"] for item in words if " " not in item["english"])
rows = []
by_word = {item["english"]: item for item in words}
for word in sorted(unknown):
    suggestion = spell.correction(word)
    candidates = sorted(spell.candidates(word) or [])[:20]
    rows.append({
        "word": word,
        "suggestion": suggestion,
        "candidates": candidates,
        "chinese": by_word[word]["chinese"][:100],
    })
(base / "spellcheck_candidates.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({"words": len(words), "unknown": len(rows)}, ensure_ascii=False))
