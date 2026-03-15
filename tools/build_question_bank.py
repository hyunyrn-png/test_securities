#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path


PAGE_RE = re.compile(r"^===== PDF Page (\d+) =====$")
EXAM_RE = re.compile(r"(\d{2})회\s*시험\s*다시보기(?:\(([^)]*?)\))?")
QUESTION_SUBJECT_RE = re.compile(r"^([123])\s*[과고]목\s+(.+?)\s*\[(\d+)\s*~\s*(\d+)번\]$")
ANSWER_SUBJECT_RE = re.compile(r"^제?\s*([123])\s*[과고]목\s+(.+)$")
QUESTION_START_RE = re.compile(r"^(\d{1,3})\.\s*(.+)$")
OPTION_RE = re.compile(r"([①②③④])\s*([^①②③④]+)")
SUMMARY_PAIR_RE = re.compile(r"(\d{1,3})\s*([①②③④])")

OPTION_MAP = {"①": 1, "②": 2, "③": 3, "④": 4}
SUBJECTS = [
    {"id": 1, "label": "1과목", "name": "증권분석 및 증권시장", "rangeStart": 1, "rangeEnd": 35},
    {"id": 2, "label": "2과목", "name": "금융상품 및 직무윤리", "rangeStart": 36, "rangeEnd": 65},
    {"id": 3, "label": "3과목", "name": "법규 및 세제", "rangeStart": 66, "rangeEnd": 100},
]

OVERRIDES_PATH = Path(__file__).resolve().parents[1] / "data/question-overrides.json"

QUESTION_FOOTER_PATTERNS = [
    re.compile(r"^\d+\s+증권투자권유자문인력.*최근 시험 다시보기$"),
    re.compile(r"^\d{2}회\s*시험\s*다시보기.*\d+\s*$"),
    re.compile(r"^\d+\s*$"),
    re.compile(r"^www\.gosinet\.co\.kr.*$", re.IGNORECASE),
]

ANSWER_FOOTER_PATTERNS = [
    re.compile(r"^\d{2}회\s*시험\s*다시보기\s*정답과 해설\s*\d+\s*$"),
    re.compile(r"^\d+\s+증권투자권유자문인력.*최근 시험 다시보기$"),
    re.compile(r"^www\.gosinet\.co\.kr.*$", re.IGNORECASE),
]


def normalize_line(line):
    line = line.replace("\u00a0", " ").strip()
    line = line.replace("（", "(").replace("）", ")")
    line = line.replace("［", "[").replace("］", "]")
    line = line.replace("：", ":")
    line = line.replace("〈", "<").replace("〉", ">")
    line = line.replace("《", "<").replace("》", ">")
    line = line.replace("—", "-").replace("–", "-")
    line = re.sub(r"\s+", " ", line)
    return line.strip()


def normalize_display_line(line):
    line = line.replace("\u00a0", " ").strip()
    line = line.replace("（", "(").replace("）", ")")
    line = line.replace("［", "[").replace("］", "]")
    line = line.replace("：", ":")
    line = line.replace("〈", "<").replace("〉", ">")
    line = line.replace("《", "<").replace("》", ">")
    line = line.replace("—", "-").replace("–", "-")
    return line.strip()


def infer_subject(question_number):
    for subject in SUBJECTS:
        if subject["rangeStart"] <= question_number <= subject["rangeEnd"]:
            return dict(subject)
    return None


def parse_pages(text):
    pages = []
    current_page = None
    current_lines = []

    for raw_line in text.splitlines():
        match = PAGE_RE.match(raw_line.strip())
        if match:
            if current_page is not None:
                pages.append(
                    {
                        "page": current_page,
                        "text": "\n".join(current_lines),
                        "lines": current_lines[:],
                    }
                )
            current_page = int(match.group(1))
            current_lines = []
            continue
        if current_page is not None:
            current_lines.append(raw_line.rstrip())

    if current_page is not None:
        pages.append({"page": current_page, "text": "\n".join(current_lines), "lines": current_lines[:]})

    return pages


def extract_exam_from_text(text):
    match = EXAM_RE.search(text)
    if not match:
        return None
    return {
        "id": int(match.group(1)),
        "label": "{}회".format(match.group(1)),
        "date": normalize_date(match.group(2) or ""),
    }


def normalize_date(text):
    text = text.replace("시행", "").strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*\.\s*", ". ", text)
    return text.strip(" .")


def is_common_footer(line):
    if not line:
        return True
    if "최근 시험 다시보기" in line:
        return True
    if "gosinet.co.kr" in line.lower():
        return True
    if line == "고시넷":
        return True
    if line.startswith(".증권투자권유자문"):
        return True
    if re.search(r"\d{2}회\s*시험\s*다시보기", line):
        return True
    return False


def is_question_noise(line):
    if not line:
        return True
    if is_common_footer(line):
        return True
    noise_literals = {
        "증권투자",
        "권유자문인력",
        "정답과 해설",
        "고시넷",
        "문항수",
        "시험시간",
    }
    if line in noise_literals:
        return True
    if "최근 시험 다시보기" in line and re.search(r"^\d+\s+증권투자권유자문인력", line):
        return True
    if EXAM_RE.search(line) and "정답과 해설" not in line:
        return True
    return any(pattern.match(line) for pattern in QUESTION_FOOTER_PATTERNS)


def is_answer_noise(line):
    if not line:
        return True
    if is_common_footer(line):
        return True
    noise_literals = {
        "증권투자",
        "권유자문인력",
        "정답과 해설",
        "고시넷",
        "최근 시험 다시보기",
        "개념정리",
    }
    if line in noise_literals:
        return True
    if line.startswith("권유자문인력 정답과 해설"):
        return True
    if re.fullmatch(r"[OX0x\-\.\·•]+", line):
        return True
    if EXAM_RE.search(line) and "정답과 해설" not in line and "시행" in line:
        return True
    return any(pattern.match(line) for pattern in ANSWER_FOOTER_PATTERNS)


def is_option_noise(line):
    if not line:
        return True
    if is_common_footer(line):
        return True
    return line in {"증권투자", "권유자문인력", "정답과 해설", "고시넷"}


def split_options(line):
    matches = list(OPTION_RE.finditer(line))
    if not matches:
        return None, []

    prefix = line[: matches[0].start()].strip()
    options = []
    for match in matches:
        marker = match.group(1)
        text = normalize_line(match.group(2))
        if text:
            options.append((OPTION_MAP[marker], text))
    return prefix, options


def append_unique_text(parts, value):
    display_value = normalize_display_line(value)
    normalized_value = normalize_line(display_value)
    if not normalized_value:
        return
    if parts and normalize_line(parts[-1]) == normalized_value:
        return
    parts.append(display_value)


def clean_text_block(parts, noise_filter=None):
    lines = []
    for part in parts:
        display_line = normalize_display_line(part)
        normalized_line = normalize_line(display_line)
        if not normalized_line:
            continue
        if noise_filter and noise_filter(normalized_line):
            continue
        if lines and normalize_line(lines[-1]) == normalized_line:
            continue
        lines.append(display_line)
    return "\n".join(lines).strip()


def finalize_question(question):
    question["prompt"] = clean_text_block(question.pop("prompt_parts"), is_question_noise)
    options = []
    for option_id, option_parts in sorted(question.pop("options_map").items()):
        option_text = clean_text_block(option_parts, is_option_noise)
        if option_text:
            options.append({"id": option_id, "text": option_text})
    question["options"] = options
    question["optionCount"] = len(question["options"])
    question["questionNumber"] = question["number"]
    return question


def parse_questions(pages):
    exams = {}
    questions = []
    current_exam = None
    current_question = None
    current_option = None

    for page in pages:
        if page["page"] >= 107:
            break

        exam = extract_exam_from_text(page["text"])
        if exam:
            current_exam = exam["id"]
            existing = exams.get(exam["id"])
            if not existing:
                exams[exam["id"]] = exam
            elif not existing.get("date") and exam.get("date"):
                exams[exam["id"]] = exam

        for raw_line in page["lines"]:
            line = normalize_line(raw_line)
            if not line or is_question_noise(line):
                continue

            subject_match = QUESTION_SUBJECT_RE.match(line)
            if subject_match:
                continue

            question_match = QUESTION_START_RE.match(line)
            if question_match and current_exam:
                if current_question:
                    questions.append(finalize_question(current_question))

                question_number = int(question_match.group(1))
                subject = infer_subject(question_number)
                current_question = {
                    "id": "{}-{:03d}".format(current_exam, question_number),
                    "examId": current_exam,
                    "examLabel": "{}회".format(current_exam),
                    "examDate": exams.get(current_exam, {}).get("date", ""),
                    "subjectId": subject["id"] if subject else None,
                    "subjectLabel": subject["label"] if subject else "",
                    "subjectName": subject["name"] if subject else "",
                    "number": question_number,
                    "questionPage": page["page"],
                    "prompt_parts": [],
                    "options_map": {1: [], 2: [], 3: [], 4: []},
                }
                current_option = None

                rest = question_match.group(2)
                prefix, options = split_options(rest)
                if prefix:
                    append_unique_text(current_question["prompt_parts"], prefix)
                if options:
                    for option_id, option_text in options:
                        append_unique_text(current_question["options_map"][option_id], option_text)
                        current_option = option_id
                else:
                    append_unique_text(current_question["prompt_parts"], rest)
                continue

            if not current_question:
                continue

            prefix, options = split_options(line)
            if options:
                if prefix:
                    if current_option is None:
                        append_unique_text(current_question["prompt_parts"], prefix)
                    else:
                        append_unique_text(current_question["options_map"][current_option], prefix)
                for option_id, option_text in options:
                    append_unique_text(current_question["options_map"][option_id], option_text)
                    current_option = option_id
                continue

            if current_option is not None:
                append_unique_text(current_question["options_map"][current_option], line)
            else:
                append_unique_text(current_question["prompt_parts"], line)

    if current_question:
        questions.append(finalize_question(current_question))

    return exams, questions


def parse_summary_line(line):
    pairs = [(int(number), OPTION_MAP[token]) for number, token in SUMMARY_PAIR_RE.findall(line)]
    if len(pairs) < 2:
        return None
    return pairs


def parse_answer_line(line):
    match = re.match(r"^(\d{1,3})\s*(.*)$", line)
    if not match:
        return None

    number = int(match.group(1))
    rest = match.group(2)

    circled = re.search(r"[①②③④]", rest)
    if circled and (re.search(r"[정답담달탑종댑]", rest) or re.fullmatch(r"[:=\-\.\s]*[①②③④]", rest)):
        return number, OPTION_MAP[circled.group(0)]

    number_match = re.search(r"(?<!\d)([1-4])(?!\d)", rest)
    if number_match and re.search(r"[정답담달탑종댑]", rest):
        return number, int(number_match.group(1))

    return None


def parse_bare_answer(line):
    match = re.search(r"정[^\d①②③④]{0,6}([①②③④1234])(?:\s|$|[\)\]])", line)
    if not match:
        return None
    token = match.group(1)
    if token in OPTION_MAP:
        return OPTION_MAP[token]
    return int(token)


def should_keep_explanation_line(line):
    if is_answer_noise(line):
        return False
    if ANSWER_SUBJECT_RE.match(line):
        return False
    if re.fullmatch(r"[\[\]\(\)\-_=~,. ]+", line):
        return False
    return True


def parse_answers(pages, question_lookup):
    answers = {}
    current_exam = None
    current_subject = None
    current_key = None
    current_number = None
    last_explicit_number = None
    exam_order = sorted({question["examId"] for question in question_lookup.values()})
    explanation_started = set()
    summary_mode = False

    questions_by_exam_subject = {}
    for question in question_lookup.values():
        questions_by_exam_subject.setdefault(question["examId"], {}).setdefault(question["subjectId"], []).append(question["number"])
    for exam_id in questions_by_exam_subject:
        for subject_id in questions_by_exam_subject[exam_id]:
            questions_by_exam_subject[exam_id][subject_id].sort()

    def next_exam_id(exam_id):
        if exam_id is None:
            return exam_order[0] if exam_order else None
        try:
            index = exam_order.index(exam_id)
        except ValueError:
            return exam_order[0] if exam_order else None
        if index + 1 < len(exam_order):
            return exam_order[index + 1]
        return exam_id

    def maybe_switch_exam(number):
        nonlocal current_exam
        if current_exam is None:
            current_exam = exam_order[0] if exam_order else None
            return
        key = "{}-{:03d}".format(current_exam, number)
        if number == 1 and key in answers:
            next_exam = next_exam_id(current_exam)
            if next_exam != current_exam:
                current_exam = next_exam

    def first_unexplained_in_subject():
        if current_exam is None or not current_subject:
            return None
        for number in questions_by_exam_subject.get(current_exam, {}).get(current_subject["id"], []):
            key = "{}-{:03d}".format(current_exam, number)
            if key not in explanation_started:
                return number
        return None

    def first_unanswered_after_last_explicit():
        if current_exam is None:
            return None
        for number in range(1, 101):
            if last_explicit_number is not None and number <= last_explicit_number:
                continue
            key = "{}-{:03d}".format(current_exam, number)
            if key in question_lookup and key not in answers:
                return number
        return None

    for page in pages:
        if page["page"] < 107:
            continue

        exam = extract_exam_from_text(page["text"])
        if exam:
            current_exam = exam["id"]

        for raw_line in page["lines"]:
            line = normalize_line(raw_line)
            if not line:
                continue

            subject_match = ANSWER_SUBJECT_RE.match(line)
            if subject_match:
                current_subject = {
                    "id": int(subject_match.group(1)),
                    "label": "{}과목".format(subject_match.group(1)),
                    "name": normalize_line(subject_match.group(2)),
                }
                current_key = None
                current_number = None
                summary_mode = False
                continue

            summary_pairs = parse_summary_line(line)
            if summary_pairs:
                maybe_switch_exam(summary_pairs[0][0])
                for number, answer in summary_pairs:
                    key = "{}-{:03d}".format(current_exam, number)
                    if key not in question_lookup:
                        continue
                    answers.setdefault(
                        key,
                        {
                            "answer": answer,
                            "answerPage": page["page"],
                            "subjectId": current_subject["id"] if current_subject else None,
                            "subjectName": current_subject["name"] if current_subject else "",
                            "explanation_parts": [],
                        },
                    )
                    answers[key]["answer"] = answer
                summary_mode = True
                current_key = None
                current_number = None
                continue

            explicit = parse_answer_line(line)
            if explicit:
                number, answer = explicit
                maybe_switch_exam(number)
                key = "{}-{:03d}".format(current_exam, number)
                if key in question_lookup:
                    answers.setdefault(
                        key,
                        {
                            "answer": answer,
                            "answerPage": page["page"],
                            "subjectId": current_subject["id"] if current_subject else None,
                            "subjectName": current_subject["name"] if current_subject else "",
                            "explanation_parts": [],
                        },
                    )
                    answers[key]["answer"] = answer
                    current_key = key
                    current_number = number
                    last_explicit_number = number
                    explanation_started.add(key)
                else:
                    current_key = None
                    current_number = None
                continue

            bare = parse_bare_answer(line)
            if bare is not None and current_exam:
                candidate = first_unexplained_in_subject() if summary_mode else first_unanswered_after_last_explicit()
                if candidate is not None:
                    key = "{}-{:03d}".format(current_exam, candidate)
                    answers.setdefault(
                        key,
                        {
                            "answer": bare,
                            "answerPage": page["page"],
                            "subjectId": current_subject["id"] if current_subject else None,
                            "subjectName": current_subject["name"] if current_subject else "",
                            "explanation_parts": [],
                        },
                    )
                    explanation_started.add(key)
                    current_key = key
                    current_number = candidate
                    last_explicit_number = candidate
                    continue

            if current_key and should_keep_explanation_line(line):
                answers[current_key]["explanation_parts"].append(line)

    for answer in answers.values():
        answer["explanation"] = clean_text_block(answer.pop("explanation_parts"), is_answer_noise)

    return answers


def merge_question_bank(exams, questions, answers):
    merged = []
    answer_counts = {}
    subject_counts = {subject["id"]: 0 for subject in SUBJECTS}

    for question in questions:
        key = question["id"]
        answer = answers.get(key)
        if not answer:
            continue
        if question["optionCount"] < 2:
            continue

        record = dict(question)
        record["answer"] = answer["answer"]
        record["answerPage"] = answer["answerPage"]
        record["explanation"] = answer["explanation"]
        merged.append(record)
        answer_counts[record["examId"]] = answer_counts.get(record["examId"], 0) + 1
        if record["subjectId"] in subject_counts:
            subject_counts[record["subjectId"]] += 1

    merged.sort(key=lambda item: (item["examId"], item["number"]))

    exam_stats = []
    for exam_id in sorted(exams):
        total_questions = sum(1 for question in questions if question["examId"] == exam_id)
        total_with_answers = answer_counts.get(exam_id, 0)
        exam_stats.append(
            {
                "examId": exam_id,
                "examLabel": exams[exam_id]["label"],
                "examDate": exams[exam_id]["date"],
                "questionCount": total_questions,
                "answerCount": total_with_answers,
            }
        )

    subject_stats = []
    for subject in SUBJECTS:
        subject_stats.append(
            {
                "subjectId": subject["id"],
                "subjectLabel": subject["label"],
                "subjectName": subject["name"],
                "questionCount": subject_counts[subject["id"]],
            }
        )

    return {
        "exams": exam_stats,
        "subjects": subject_stats,
        "questionCount": len(merged),
        "questions": merged,
    }


def load_overrides(path):
    if not path.exists():
        return {"questions": {}, "answers": {}}

    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "questions": data.get("questions", {}),
        "answers": data.get("answers", {}),
    }


def apply_question_overrides(questions, overrides):
    if not overrides:
        return

    for question in questions:
        override = overrides.get(question["id"])
        if not override:
            continue

        for key, value in override.items():
            question[key] = value

        if "options" in override:
            question["optionCount"] = len(question["options"])


def apply_answer_overrides(question_lookup, answers, overrides):
    if not overrides:
        return

    for question_id, override in overrides.items():
        question = question_lookup.get(question_id)
        if not question:
            continue

        answer = answers.get(question_id, {})
        answer.setdefault("subjectId", question.get("subjectId"))
        answer.setdefault("subjectName", question.get("subjectName", ""))
        answer.setdefault("answerPage", question.get("questionPage"))
        answer.setdefault("explanation", "")

        for key, value in override.items():
            answer[key] = value

        answers[question_id] = answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_txt", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args()

    text = args.source_txt.read_text(encoding="utf-8")
    pages = parse_pages(text)
    exams, questions = parse_questions(pages)
    overrides = load_overrides(OVERRIDES_PATH)
    apply_question_overrides(questions, overrides["questions"])
    question_lookup = {question["id"]: question for question in questions}
    answers = parse_answers(pages, question_lookup)
    apply_answer_overrides(question_lookup, answers, overrides["answers"])
    bank = merge_question_bank(exams, questions, answers)
    bank["source"] = str(args.source_txt.name)
    bank["overridesSource"] = str(OVERRIDES_PATH.name) if OVERRIDES_PATH.exists() else None

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(bank, ensure_ascii=False, indent=2), encoding="utf-8")

    print("exams:", json.dumps(bank["exams"], ensure_ascii=False))
    print("questionCount:", bank["questionCount"])


if __name__ == "__main__":
    main()
