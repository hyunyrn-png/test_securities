#!/usr/bin/env python3
import argparse
import difflib
import json
import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple


GOSINET_VARIANTS = {
    "고의뽀",
    "고의쏘",
    "고의幼",
    "고의妙",
    "고의쓰",
    "고의쓰/",
    "고의2/",
    "고의싸",
    "고의쯔",
    "고의빠",
    "고의층/",
    "고의쯩/",
    "고의뿌",
    "고의추/",
    "고시맛",
}

TOKEN_REPLACEMENTS = {
    "다시본기": "다시보기",
    "권유자문이력": "권유자문인력",
    "정답과해설": "정답과 해설",
    "최근시험다시보기": "최근 시험 다시보기",
    "친근 시험 다시보기": "최근 시험 다시보기",
    "다(⅔) 나온다": "다(多) 나온다",
    "빈출OX": "빈출 OX",
    "경힝콰": "경향과",
}

WEIRD_CHAR_RE = re.compile(r"[^0-9A-Za-z가-힣ㄱ-ㅎㅏ-ㅣ①-⑳\s\.,:%/\-\+\(\)\[\]<>~'\"&*#@!?=×○●■□▲△▼▽·•…]")
HEADER_NOISE_RE = re.compile(r"(?:^| )\w*osinet(?:$| )", re.IGNORECASE)
CIRCLED_MAP = {
    "①": " OPT1 ",
    "②": " OPT2 ",
    "③": " OPT3 ",
    "④": " OPT4 ",
    "⑤": " OPT5 ",
    "⑥": " OPT6 ",
    "⑦": " OPT7 ",
    "⑧": " OPT8 ",
    "⑨": " OPT9 ",
    "⑩": " OPT10 ",
    "⑪": " OPT11 ",
    "⑫": " OPT12 ",
    "⑬": " OPT13 ",
    "⑭": " OPT14 ",
    "⑮": " OPT15 ",
    "⑯": " OPT16 ",
    "⑰": " OPT17 ",
    "⑱": " OPT18 ",
    "⑲": " OPT19 ",
    "⑳": " OPT20 ",
}


def normalize(text: str) -> str:
    return text.replace("\u00a0", " ").strip()


def compare_key(text: str) -> str:
    text = normalize(text)
    for source, target in CIRCLED_MAP.items():
        text = text.replace(source, target)
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[^0-9a-z가-힣]+", "", text)
    return text


def similarity(left: str, right: str) -> float:
    left_key = compare_key(left)
    right_key = compare_key(right)
    if not left_key and not right_key:
        return 1.0
    if not left_key or not right_key:
        return 0.0
    return difflib.SequenceMatcher(None, left_key, right_key).ratio()


def apply_replacements(text: str) -> str:
    text = normalize(text)
    text = text.replace("（", "(").replace("）", ")")
    text = text.replace("［", "[").replace("］", "]")
    text = text.replace("：", ":")
    text = text.replace("►", "•")
    text = re.sub(r"^I (?=[가-힣])", "", text)
    text = text.replace("권유자문인력 I ", "권유자문인력 ")
    text = re.sub(r"^、\s*", "", text)
    for bad, good in TOKEN_REPLACEMENTS.items():
        text = text.replace(bad, good)
    for variant in GOSINET_VARIANTS:
        text = re.sub(rf"(?<![0-9A-Za-z가-힣]){re.escape(variant)}(?![0-9A-Za-z가-힣])", "고시넷", text)
    text = re.sub(r"^(\d+)(증권투자권유자문인력)", r"\1 \2", text)
    text = re.sub(r"^(\d+)(최근 시험 다시보기)", r"\1 \2", text)
    text = re.sub(r"(www\.gosinet\.co\.kr)\s+\w*osinet\b", r"\1", text, flags=re.IGNORECASE)
    text = text.replace("www.gosinet.co.kr net", "www.gosinet.co.kr")
    for noise in ["|o|〉〈|", "|o|x|", "| o|〉〈 |", "|ob〈|", "R7]", "1 # l s s"]:
        text = text.replace(noise, "")

    hangul_only = re.sub(r"[^가-힣]", "", text)
    if hangul_only in {"개뎌정구", "개념정리", "두개념정리", "개념정그", "개념정구"} or "개념정" in hangul_only or "개뎌정" in hangul_only or "념정리" in hangul_only:
        text = "개념정리"
    elif hangul_only.endswith("증권분석개요"):
        text = "증권분석개요"
    elif hangul_only.endswith("듀레이션") and len(text) <= 20:
        text = "듀레이션"
    elif hangul_only.endswith("자산유동화증권") and len(text) <= 30:
        text = "자산유동화증권(ABS)"
    elif hangul_only.endswith("개요") and len(text) <= 20:
        text = "개요:"
    elif "기초자산의종류" in hangul_only and len(text) <= 30:
        text = "기초자산의 종류:"
    elif hangul_only.endswith("도입의의") and len(text) <= 20:
        text = "도입의의"

    text = re.sub(r"^[nB]\s+(?=[가-힣A-Za-z].{0,14}:)", "", text)
    text = re.sub(r"^2\s+(?=[가-힣A-Za-z].{0,20}:)", "", text)
    text = re.sub(r"^0\s+(?=[가-힣A-Za-z].{0,20}$)", "", text)
    text = re.sub(r"\s+", " ", text)
    text = text.replace("<보기》", "<보기>")
    text = text.replace(" <보기)", " <보기>")
    text = text.replace("<보기)", "<보기>")
    text = text.replace("0/X", "OX")
    return text.strip()


def line_quality(line: str) -> float:
    line = apply_replacements(line)
    if not line:
        return -10.0

    hangul = len(re.findall(r"[가-힣]", line))
    digits = len(re.findall(r"\d", line))
    latin = len(re.findall(r"[A-Za-z]", line))
    weird = len(WEIRD_CHAR_RE.findall(line))

    score = hangul * 0.08 + digits * 0.03 + latin * 0.015
    score -= weird * 0.8

    if "www.gosinet.co.kr" in line.lower():
        score += 2.0
    if re.search(r"www\.gosinet\.co\.kr\s+\w*osinet", line, re.IGNORECASE):
        score -= 3.0
    if HEADER_NOISE_RE.search(line) and "www.gosinet.co.kr" not in line.lower():
        score -= 1.5
    if re.fullmatch(r"[0-9①-⑳]+", line):
        score -= 0.6
    if any(variant in line for variant in GOSINET_VARIANTS):
        score -= 3.0
    if "친근 시험 다시보기" in line or "다시본기" in line or "경힝콰" in line:
        score -= 3.0
    if line.count("(") != line.count(")") or line.count("[") != line.count("]"):
        score -= 0.4
    return score


def is_substantive(line: str) -> bool:
    key = compare_key(line)
    if len(key) >= 3:
        return True
    if re.search(r"[①-⑳]", line):
        return True
    return False


def better_line(base_line: str, vision_line: str) -> str:
    base_line = apply_replacements(base_line)
    vision_line = apply_replacements(vision_line)
    if not base_line:
        return vision_line
    if not vision_line:
        return base_line

    sim = similarity(base_line, vision_line)
    base_quality = line_quality(base_line)
    vision_quality = line_quality(vision_line)
    base_len = len(compare_key(base_line))
    vision_len = len(compare_key(vision_line))

    if sim >= 0.92:
        if base_len and vision_len and abs(base_len - vision_len) >= 4:
            return base_line if base_quality >= vision_quality else vision_line
        return vision_line if vision_quality >= base_quality else base_line
    if sim >= 0.60:
        if vision_quality > base_quality + 0.6 and vision_len >= max(3, int(base_len * 0.75)):
            return vision_line
        if base_quality > vision_quality + 0.6 and base_len >= max(3, int(vision_len * 0.75)):
            return base_line
        if vision_len > base_len and vision_quality >= base_quality - 0.2:
            return vision_line
        return base_line
    if vision_quality > base_quality + 1.5 and vision_len >= max(3, int(base_len * 0.60)):
        return vision_line
    return base_line


def align_lines(base_lines: List[str], vision_lines: List[str]) -> List[Tuple[str, Optional[int], Optional[int]]]:
    n = len(base_lines)
    m = len(vision_lines)
    gap_cost = 0.45

    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = dp[i - 1][0] + gap_cost
        back[i][0] = ("base", i - 1, None)
    for j in range(1, m + 1):
        dp[0][j] = dp[0][j - 1] + gap_cost
        back[0][j] = ("vision", None, j - 1)

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            match_cost = dp[i - 1][j - 1] + (1.0 - similarity(base_lines[i - 1], vision_lines[j - 1]))
            base_cost = dp[i - 1][j] + gap_cost
            vision_cost = dp[i][j - 1] + gap_cost

            best_cost = match_cost
            best_step = ("both", i - 1, j - 1)
            if base_cost < best_cost:
                best_cost = base_cost
                best_step = ("base", i - 1, None)
            if vision_cost < best_cost:
                best_cost = vision_cost
                best_step = ("vision", None, j - 1)

            dp[i][j] = best_cost
            back[i][j] = best_step

    alignment: List[Tuple[str, Optional[int], Optional[int]]] = []
    i = n
    j = m
    while i > 0 or j > 0:
        step = back[i][j]
        if step is None:
            break
        alignment.append(step)
        if step[0] == "both":
            i -= 1
            j -= 1
        elif step[0] == "base":
            i -= 1
        else:
            j -= 1

    alignment.reverse()
    return alignment


def merge_page(base_text: str, vision_text: str, page_number: int) -> str:
    base_lines = [line for line in normalize(base_text).splitlines() if line.strip()]
    vision_lines = [line for line in normalize(vision_text).splitlines() if line.strip()]

    if not vision_lines:
        lines = [apply_replacements(line) for line in base_lines]
    elif not base_lines:
        lines = [apply_replacements(line) for line in vision_lines]
    else:
        alignment = align_lines(base_lines, vision_lines)
        lines = []

        for mode, base_idx, vision_idx in alignment:
            if mode == "both":
                merged = better_line(base_lines[base_idx], vision_lines[vision_idx])
                if merged:
                    lines.append(merged)
            elif mode == "base":
                line = apply_replacements(base_lines[base_idx])
                if is_substantive(line):
                    lines.append(line)
            else:
                line = apply_replacements(vision_lines[vision_idx])
                if is_substantive(line) and line_quality(line) > -0.4:
                    lines.append(line)

    deduped: List[str] = []
    cleaned_lines = [apply_replacements(line) for line in lines if apply_replacements(line)]

    for index, line in enumerate(cleaned_lines):
        line = apply_replacements(line)
        if not line:
            continue
        if len(compare_key(line)) < 3 and not re.search(r"[①-⑳]", line):
            continue
        if re.fullmatch(r"[XO0x·•]+", line):
            continue
        if line_quality(line) < -1.2 and len(compare_key(line)) < 12:
            continue
        current_key = compare_key(line)
        next_key = compare_key(cleaned_lines[index + 1]) if index + 1 < len(cleaned_lines) else ""
        if next_key and current_key and current_key in next_key and len(current_key) < len(next_key):
            continue
        if deduped and compare_key(deduped[-1]) == compare_key(line):
            continue
        if deduped and compare_key(line) in compare_key(deduped[-1]):
            continue
        if deduped and compare_key(deduped[-1]) in compare_key(line) and len(compare_key(deduped[-1])) < len(compare_key(line)):
            deduped[-1] = line
            continue
        deduped.append(line)

    body = "\n".join(deduped).strip()
    return f"===== PDF Page {page_number} =====\n{body}"


def load_pages(path: Path) -> list[dict]:
    pages = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            pages.append(json.loads(line))
    return pages


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_jsonl", type=Path)
    parser.add_argument("output_txt", type=Path)
    args = parser.parse_args()

    pages = load_pages(args.input_jsonl)
    merged_pages = [merge_page(page["base"], page["vision"], page["page"]) for page in pages]
    output = "\n\n".join(merged_pages).strip() + "\n"
    args.output_txt.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
