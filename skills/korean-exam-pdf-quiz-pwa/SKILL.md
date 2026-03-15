---
name: korean-exam-pdf-quiz-pwa
description: Turn OCR'd Korean certification or exam PDFs into a phone-friendly quiz PWA with corrected question banks, wrong-answer review queues, and shuffled mock exams. Use when Codex needs to repair broken OCR text, verify question or answer data from an exam PDF, rebuild `data/question-bank.json`, or update the static mobile quiz app in this repository.
---

# Overview

Build and maintain the static exam-study PWA in this repo from OCR text and PDF source files.
Prefer targeted data repairs and deterministic rebuilds over ad hoc edits to generated JSON.

## Workflow

### 1. Inspect the current source of truth

Read only the files needed for the current task:

- `시험서_ocr.pdf`: original exam book PDF
- `시험서_ocr_p14_to_end_corrected.txt`: corrected OCR text source
- `tools/build_question_bank.py`: parser and merge logic
- `data/question-overrides.json`: stable repairs for OCR/parsing failures
- `index.html`, `app.js`, `styles.css`, `sw.js`: static PWA

If the task is data repair or new PDF ingestion, also read [references/data-contract.md](./references/data-contract.md).

### 2. Rebuild the question bank before changing app behavior

Run:

```bash
python3 tools/build_question_bank.py '시험서_ocr_p14_to_end_corrected.txt' data/question-bank.json
```

Use the rebuilt JSON as the app data source. Do not hand-edit `data/question-bank.json`.

### 3. Repair OCR failures with the narrowest safe fix

Prefer this order:

1. Improve parser logic in `tools/build_question_bank.py` when the failure pattern is general.
2. Add or update `data/question-overrides.json` when only a few questions are broken.
3. Render the exact PDF page to inspect the original layout when OCR text is ambiguous.

Useful commands:

```bash
/bin/zsh -lc "CLANG_MODULE_CACHE_PATH=/tmp/codex-clang-cache SWIFT_MODULECACHE_PATH=/tmp/codex-swift-cache swift 'tools/render_pdf_page.swift' '시험서_ocr.pdf' 55 '/tmp/page55.png'"
python3 tools/build_question_bank.py '시험서_ocr_p14_to_end_corrected.txt' data/question-bank.json
node --check app.js
```

When a question is readable in the PDF but broken in OCR, store the repaired prompt/options/answer in `data/question-overrides.json` rather than editing generated output.

### 4. Keep the mobile app behavior aligned with the learning model

Preserve these study modes unless the user asks otherwise:

- Daily practice: deterministic 10-question set for the current date
- Mock exam: shuffle subjects within a selected round
- Random practice: shuffle within selected filters
- Subject study: keep original question order
- Review mode: keep wrong answers in the queue until their review level returns to zero

Treat `statsByQuestion.reviewLevel` as the source of truth for repeated wrong-answer drilling.

### 5. Verify both data and UI-level assumptions

After changes, verify at minimum:

- `python3 tools/build_question_bank.py '시험서_ocr_p14_to_end_corrected.txt' data/question-bank.json`
- `node --check app.js`
- `python3 '/Users/hyeon-yeongmin/.codex/skills/.system/skill-creator/scripts/quick_validate.py' skills/korean-exam-pdf-quiz-pwa`

If the task changes question extraction, also confirm the rebuilt bank has the expected per-round counts.
If `quick_validate.py` cannot run because `PyYAML` is unavailable, manually verify that `SKILL.md` has valid `name` and `description` frontmatter.

## Decision Rules

- Prefer explicit overrides over brittle regex hacks for one-off OCR corruption.
- Prefer page rendering plus manual verification when OCR and PDF text disagree.
- Prefer concise explanations in the app over dumping long answer-book text verbatim.
- Preserve mobile-first layout and offline-friendly static hosting.
