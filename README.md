# 투자권유자문 Drill

증권투자권유자문인력 30~32회 문제를 휴대폰에서 풀 수 있는 정적 PWA입니다.
오늘의 문제, 회차 혼합 모의고사, 과목별 학습, 랜덤 연습, 오답 반복 복습을 지원합니다.

## Local Run

```bash
python3 -m http.server 4173
```

브라우저에서 `http://127.0.0.1:4173/` 로 접속합니다.

## Data Refresh

```bash
python3 tools/build_question_bank.py '시험서_ocr_p14_to_end_corrected.txt' data/question-bank.json
```

OCR 예외 문항은 `data/question-overrides.json` 에서 보정합니다.

## GitHub Pages Deploy

`main` 브랜치에 push하면 `.github/workflows/deploy-pages.yml` 이 정적 파일만 묶어서 GitHub Pages에 배포합니다.

## Notes

- 원본 PDF `시험서_ocr.pdf` 는 100MB를 초과하므로 GitHub 저장소에는 포함하지 않습니다.
- 서비스 실행에는 `index.html`, `app.js`, `styles.css`, `manifest.webmanifest`, `sw.js`, `assets/`, `data/` 만 필요합니다.
