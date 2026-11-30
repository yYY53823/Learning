from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from ocr_windows import recognize
from parse_vocab_images import detect_row_boundaries, group_by_line, join_english


async def main_async(images: list[Path], output: Path, crop_dir: Path) -> None:
    crop_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    for image_path in images:
        page_match = re.search(r"(\d+)", image_path.stem)
        page = int(page_match.group(1)) if page_match else 0
        with Image.open(image_path) as source:
            source.load()
            boundaries = detect_row_boundaries(source)
            width, height = source.size
            left, right = int(width * 0.068), int(width * 0.218)
            crop = source.crop((left, 0, right, height))
            ImageDraw.Draw(crop).rectangle(
                (0, 0, int(width * 0.007), height), fill="white"
            )
            crop_path = crop_dir / f"words-{page:03d}.png"
            crop.save(crop_path)
        data = await recognize(crop_path)
        words = [word for line in data["lines"] for word in line["words"]]
        page_words = []
        for row_index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
            if row_index == 0:
                continue
            row_words = [
                word for word in words
                if start < word["y"] + word["height"] / 2 < end
            ]
            lines = group_by_line(row_words, max(5, width / 988 * 5))
            english = ""
            for line in lines:
                candidate = join_english(line, width / 988)
                if any(character.isalpha() for character in candidate):
                    english = candidate
                    break
            page_words.append(english.lower())
        results.append({"page": page, "words": page_words})
        print(json.dumps({"page": page, "rows": len(page_words)}, ensure_ascii=False), flush=True)
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="+")
    parser.add_argument("--output", required=True)
    parser.add_argument("--crop-dir", required=True)
    args = parser.parse_args()
    asyncio.run(main_async(
        [Path(value) for value in args.images], Path(args.output), Path(args.crop_dir)
    ))


if __name__ == "__main__":
    main()
