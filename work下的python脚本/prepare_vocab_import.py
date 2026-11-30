from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path


BASE = Path(__file__).resolve().parent / "import_vocab"

CORRECTIONS = {
    (3, 64): ("economic", None),
    (7, 178): ("japan", None),
    (9, 264): ("picnic", None),
    (12, 373): ("aim", None),
    (13, 413): ("look", None),
    (16, 502): ("style", None),
    (20, 664): ("coin", None),
    (23, 743): ("gold", None),
    (27, 905): ("swim", None),
    (30, 998): ("provision", None),
    (34, 1162): ("merit", None),
    (36, 1204): ("brim", None),
    (41, 1392): ("i", None),
    (43, 1457): ("rejoice", None),
    (44, 1501): ("let", None),
    (48, 1607): ("researcher", "n.研究人员；调查者"),
    (48, 1611): ("slow", None),
    (53, 43): ("mix", None),
    (53, 59): ("advertisement", "n.广告；广告活动；广告宣传"),
    (54, 96): ("sixty", None),
    (55, 124): ("sixteen", None),
    (56, 177): ("slot", None),
    (57, 206): ("i", None),
    (58, 255): ("joyful", None),
    (59, 286): ("november", "n.十一月"),
    (60, 324): ("swim", None),
    (61, 354): ("rejoice", None),
    (62, 383): ("overall", None),
    (67, 553): ("ill", None),
    (67, 568): ("nine", None),
    (71, 701): ("economic", None),
    (75, 836): ("grain", None),
    (75, 851): ("air", None),
    (77, 915): ("dorm", None),
    (78, 941): ("vinegar", "n.醋"),
    (78, 949): ("all", None),
    (79, 972): ("gold", None),
    (82, 1075): ("oval", None),
    (82, 1078): ("slow", None),
    (84, 1155): ("conscious", None),
    (85, 1167): ("overlap", "v.重叠；与……重合 n.重叠部分"),
    (86, 1206): ("pool", None),
    (86, 1218): ("provision", None),
    (87, 1255): ("poll", None),
    (88, 1286): ("tidy", None),
    (89, 1313): ("my", None),
    (90, 1360): ("january", "n.一月"),
    (91, 1397): ("royal", None),
    (93, 1450): ("economics", None),
    (94, 1492): ("february", "n.二月"),
    (95, 1529): ("aim", None),
    (95, 1533): ("inquiry", None),
    (96, 1568): ("vision", None),
    (101, 1755): ("cool", None),
}

WORD_CORRECTIONS = {
    "acqtllre": "acquire", "aggresslve": "aggressive",
    "anmversary": "anniversary", "anxlous": "anxious", "arnve": "arrive",
    "asslgn": "assign", "campalgn": "campaign", "carrler": "carrier",
    "clnema": "cinema", "commlsslon": "commission", "companlon": "companion",
    "companson": "comparison", "compnse": "comprise", "compromlse": "compromise",
    "concelve": "conceive", "concesslon": "concession", "conclse": "concise",
    "consclence": "conscience", "conscloljs": "conscious",
    "conspcuous": "conspicuous", "cousln": "cousin", "cunnlng": "cunning",
    "dlp": "dip", "englne": "engine", "englneenng": "engineering",
    "engmeer": "engineer", "envlsage": "envisage", "evemng": "evening",
    "examme": "examine", "excurslon": "excursion", "exerclse": "exercise",
    "expanslon": "expansion", "expenslve": "expensive", "flt": "fit",
    "flx": "fix", "fo": "fool", "galn": "gain", "glve": "give",
    "grleve": "grieve", "grln": "grin", "grlp": "grip",
    "gymnaslum": "gymnasium", "hls": "his", "ioss": "loss", "juiy": "july",
    "kld": "kid", "lce": "ice", "lgnorance": "ignorance", "lgnore": "ignore",
    "lmage": "image", "lmaglnary": "imaginary", "lmaglne": "imagine",
    "lmagmary": "imaginary", "lmmerse": "immerse", "lmpose": "impose",
    "lmpress": "impress", "lmpresslon": "impression",
    "lmpresslve": "impressive", "lncrease": "increase", "lndian": "indian",
    "lnexpenslve": "inexpensive", "lngemous": "ingenious", "lnjury": "injury",
    "lnk": "ink", "lnsurance": "insurance", "lnsure": "insure",
    "lnvaslon": "invasion", "lron": "iron", "ltalian": "italian",
    "maglc": "magic", "margln": "margin", "marme": "marine",
    "marrlage": "marriage", "masslve": "massive", "meamng": "meaning",
    "mece": "niece", "mlcroscope": "microscope", "mlne": "mine",
    "mlnor": "minor", "mlrror": "mirror", "mlsery": "misery", "mlss": "miss",
    "mlsslng": "missing", "mlsslonary": "missionary", "mormng": "morning",
    "oplmon": "opinion", "orgamsm": "organism", "perce": "pierce",
    "pl-lmp": "pump", "ple": "pie", "plece": "piece", "plg": "pig",
    "plgeon": "pigeon", "plne": "pine", "plpe": "pipe", "pnson": "prison",
    "pralse": "praise", "premlse": "premise", "prlce": "price",
    "prlncess": "princess", "prlor": "prior", "prlvacy": "privacy",
    "prlze": "prize", "progresslve": "progressive", "provmce": "province",
    "qulver": "quiver", "qulz": "quiz", "recelver": "receiver",
    "reclpe": "recipe", "recogmze": "recognize", "reglon": "region",
    "relgn": "reign", "reln": "rein", "remams": "remains", "repalr": "repair",
    "reslgn": "resign", "revlew": "review", "revlse": "revise", "rlb": "rib",
    "rld": "rid", "rlng": "ring", "rlp": "rip", "rlpe": "ripe",
    "rlver": "river", "ruln": "ruin", "savmg": "saving",
    "sclssors": "scissors", "semlnar": "seminar", "senous": "serious",
    "servlce": "service", "sesslon": "session", "skl": "ski", "slgn": "sign",
    "slnce": "since", "slncere": "sincere", "slng": "sing", "slt": "sit",
    "slze": "size", "specles": "species", "sprmg": "spring",
    "successlve": "successive", "sunrlse": "sunrise", "supenor": "superior",
    "supersomc": "supersonic", "surprlslng": "surprising", "survlve": "survive",
    "tle": "tie", "tln": "tin", "unconsclous": "unconscious", "unlon": "union",
    "unlverse": "universe", "valn": "vain", "vla": "via", "vlce": "vice",
    "wlnner": "winner", "wlpe": "wipe", "wlre": "wire", "ald": "aid",
}


def clean_meaning(value: str) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    replacements = {
        "·““·": "……",
        "·““": "……",
        "·“": "……",
        "··.": "……",
        "n·": "n.",
        "vt·": "vt.",
        "vi·": "vi.",
        "adj·": "adj.",
        "pron·": "pron.",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    value = re.sub(r"[，；]{3,}", "；", value)
    return value.strip(" ，；")


def quality(meaning: str) -> float:
    chinese_count = len(re.findall(r"[\u4e00-\u9fff]", meaning))
    odd_count = len(re.findall(r"[^\w\s\u4e00-\u9fff，。；：、（）()\[\].…/'-]", meaning))
    return chinese_count + min(len(meaning), 180) * 0.1 - odd_count * 2


rows = json.loads((BASE / "all_rows.json").read_text(encoding="utf-8"))
columns = json.loads((BASE / "word_columns.json").read_text(encoding="utf-8"))
columns_by_page = {item["page"]: item["words"] for item in columns}

by_page: dict[int, list[dict]] = defaultdict(list)
for row in rows:
    by_page[row["page"]].append(row)
for page_rows in by_page.values():
    page_rows.sort(key=lambda row: row["number"])

disagreements = []
for page, page_rows in sorted(by_page.items()):
    crop_words = columns_by_page.get(page, [])
    if len(crop_words) != len(page_rows):
        raise RuntimeError(f"page {page}: row mismatch {len(page_rows)} != {len(crop_words)}")
    for row, crop_word in zip(page_rows, crop_words):
        row["crop_english"] = crop_word
        if crop_word and row["english"] and crop_word != row["english"]:
            disagreements.append({
                "page": page,
                "number": row["number"],
                "full": row["english"],
                "crop": crop_word,
                "chinese": row["chinese"][:80],
            })

for row in rows:
    corrected = CORRECTIONS.get((row["page"], row["number"]))
    if corrected:
        row["english"] = corrected[0]
        if corrected[1]:
            row["chinese"] = corrected[1]
    row["english"] = re.sub(r"\s+", " ", row["english"]).strip().lower()
    row["english"] = WORD_CORRECTIONS.get(row["english"], row["english"])
    row["chinese"] = clean_meaning(row["chinese"])

best: dict[str, dict] = {}
for row in rows:
    english = row["english"]
    if not re.fullmatch(r"[a-z][a-z' -]*", english):
        raise RuntimeError(f"uncorrected English value: {row}")
    if len(row["chinese"]) < 1:
        raise RuntimeError(f"empty meaning: {row}")
    if english not in best or quality(row["chinese"]) > quality(best[english]["chinese"]):
        best[english] = row

prepared = [
    {"english": english, "chinese": row["chinese"], "note": ""}
    for english, row in sorted(best.items())
]

(BASE / "ocr_disagreements.json").write_text(
    json.dumps(disagreements, ensure_ascii=False, indent=2), encoding="utf-8"
)
(BASE / "prepared_words.json").write_text(
    json.dumps(prepared, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "source_rows": len(rows),
    "unique_words": len(prepared),
    "manual_corrections": len(CORRECTIONS),
    "ocr_disagreements": len(disagreements),
}, ensure_ascii=False))
