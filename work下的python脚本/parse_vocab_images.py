from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path

from ocr_windows import recognize


WORD_RE = re.compile(r"^[A-Za-z][A-Za-z' -]*$")
NUMBER_RE = re.compile(r"^\d{1,5}$")


def group_by_line(words: list[dict], tolerance: float) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for word in sorted(words, key=lambda item: (item["y"], item["x"])):
        center = word["y"] + word["height"] / 2
        for group in groups:
            group_center = sum(
                item["y"] + item["height"] / 2 for item in group
            ) / len(group)
            if abs(center - group_center) <= tolerance:
                group.append(word)
                break
        else:
            groups.append([word])
    return sorted(groups, key=lambda group: min(item["y"] for item in group))


def join_meaning(words: list[dict], scale: float) -> str:
    lines = group_by_line(words, max(5, 5 * scale))
    parts: list[str] = []
    for line in lines:
        line = sorted(line, key=lambda item: item["x"])
        text = ""
        previous = None
        for item in line:
            token = item["text"].strip()
            if not token:
                continue
            if previous is not None:
                gap = item["x"] - (previous["x"] + previous["width"])
                both_ascii = (
                    previous["text"][-1:].isascii()
                    and previous["text"][-1:].isalnum()
                    and token[:1].isascii()
                    and token[:1].isalnum()
                )
                if both_ascii and gap > max(3, 2 * scale):
                    text += " "
            text += token
            previous = item
        if text:
            parts.append(text)
    value = " ".join(parts)
    value = re.sub(r"\s+", " ", value)
    value = value.replace("．", ".").replace("；", "；").strip()
    return value


def detect_row_boundaries(image) -> list[int]:
    import numpy as np

    gray = np.asarray(image.convert("L"))
    width = gray.shape[1]
    ink_ratio = (gray[:, int(width * 0.027):int(width * 0.976)] < 100).mean(axis=1)
    candidates = [index for index, ratio in enumerate(ink_ratio) if ratio > 0.5]
    groups: list[list[int]] = []
    for value in candidates:
        if groups and value <= groups[-1][-1] + 1:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [round(sum(group) / len(group)) for group in groups]


def join_english(words: list[dict], scale: float) -> str:
    if not words:
        return ""
    line = sorted(words, key=lambda item: item["x"])
    text = ""
    previous = None
    for item in line:
        token = item["text"].strip()
        if not token:
            continue
        if previous is not None:
            gap = item["x"] - (previous["x"] + previous["width"])
            if gap > max(12 * scale, previous["height"] * 0.8):
                text += " "
        text += token
        previous = item
    return text.lower().strip()


def parse_page(data: dict, image, page: int) -> list[dict]:
    image_width, image_height = image.size
    all_words = [word for line in data["lines"] for word in line["words"]]
    scale = image_width / 988
    number_limit = image_width * 0.07
    word_left, word_right = image_width * 0.07, image_width * 0.215
    meaning_left = image_width * 0.42

    boundaries = detect_row_boundaries(image)
    rows: list[dict] = []
    for start, end in zip(boundaries, boundaries[1:]):
        row_words = [
            item for item in all_words
            if start < item["y"] + item["height"] / 2 < end
        ]
        numbers = [
            int(item["text"].strip()) for item in row_words
            if item["x"] < number_limit and NUMBER_RE.fullmatch(item["text"].strip())
        ]
        if not numbers:
            continue
        number = numbers[0]
        word_tokens = [
            item for item in row_words if word_left <= item["x"] < word_right
        ]
        word_lines = group_by_line(word_tokens, max(5, 5 * scale))
        english = ""
        for line in word_lines:
            candidate = join_english(line, scale)
            if any(char.isalpha() for char in candidate):
                english = candidate
                break

        meaning_tokens = [
            item for item in row_words if item["x"] >= meaning_left
        ]
        chinese = join_meaning(meaning_tokens, scale)
        if english or chinese:
            rows.append({
                "number": number,
                "english": english,
                "chinese": chinese,
                "page": page,
                "suspicious": not bool(WORD_RE.fullmatch(english)) or len(chinese) < 2,
            })
    return rows


async def parse_images(paths: list[Path]) -> list[dict]:
    from PIL import Image

    rows: list[dict] = []
    for index, path in enumerate(paths, start=1):
        with Image.open(path) as image:
            image.load()
            data = await recognize(path)
            page_match = re.search(r"(\d+)", path.stem)
            page = int(page_match.group(1)) if page_match else index
            page_rows = parse_page(data, image, page)
        rows.extend(page_rows)
        print(
            json.dumps(
                {"image": path.name, "rows": len(page_rows), "total": len(rows)},
                ensure_ascii=False,
            ),
            flush=True,
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="+")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    paths = [Path(value) for value in args.images]
    rows = asyncio.run(parse_images(paths))
    Path(args.output).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
