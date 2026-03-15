# Data Contract

## Core files

- `시험서_ocr_p14_to_end_corrected.txt`: editable OCR source text
- `tools/build_question_bank.py`: question and answer parser
- `data/question-overrides.json`: manual repair layer
- `data/question-bank.json`: generated output consumed by the app

## Override shape

Use this structure:

```json
{
  "questions": {
    "31-041": {
      "prompt": "Corrected prompt",
      "options": [
        { "id": 1, "text": "..." }
      ]
    }
  },
  "answers": {
    "30-039": {
      "answer": 3,
      "answerPage": 124,
      "explanation": "Short verified explanation"
    }
  }
}
```

## Repair checklist

1. Confirm the broken question id from the generated bank or parser output.
2. Render the exact PDF page when OCR text is ambiguous.
3. Add only the missing or corrupted fields to `data/question-overrides.json`.
4. Rebuild `data/question-bank.json`.
5. Check total counts by exam and confirm the repaired ids now have valid options and answers.

## App assumptions

- Every shipped question must have:
  - `id`
  - `examId`
  - `subjectId`
  - `prompt`
  - at least 2 options
  - `answer`
- The app expects 100 verified questions per round for the current dataset.
- Review mode uses `statsByQuestion.reviewLevel > 0` to decide what remains in the wrong-answer queue.
