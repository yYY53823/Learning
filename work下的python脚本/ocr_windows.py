from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from winrt.windows.graphics.imaging import BitmapDecoder
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage import FileAccessMode, StorageFile


async def recognize(path: Path, language: str | None = None) -> dict:
    image_file = await StorageFile.get_file_from_path_async(str(path.resolve()))
    stream = await image_file.open_async(FileAccessMode.READ)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    if language:
        from winrt.windows.globalization import Language

        engine = OcrEngine.try_create_from_language(Language(language))
    else:
        engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise RuntimeError("Windows OCR engine is unavailable for the installed languages")
    result = await engine.recognize_async(bitmap)
    return {
        "text": result.text,
        "lines": [
            {
                "text": line.text,
                "words": [
                    {
                        "text": word.text,
                        "x": word.bounding_rect.x,
                        "y": word.bounding_rect.y,
                        "width": word.bounding_rect.width,
                        "height": word.bounding_rect.height,
                    }
                    for word in line.words
                ],
            }
            for line in result.lines
        ],
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: ocr_windows.py IMAGE")
    print(json.dumps(asyncio.run(recognize(Path(sys.argv[1]))), ensure_ascii=False, indent=2))
