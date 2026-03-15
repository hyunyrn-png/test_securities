const STORAGE_KEY = "daily-gosi-drill-progress-v2";
const LEGACY_STORAGE_KEY = "daily-gosi-drill-progress-v1";
const DAILY_COUNT = 10;
const DEFAULT_SUBJECTS = [
  { subjectId: 1, subjectLabel: "1과목", subjectName: "증권분석 및 증권시장", questionCount: 0 },
  { subjectId: 2, subjectLabel: "2과목", subjectName: "금융상품 및 직무윤리", questionCount: 0 },
  { subjectId: 3, subjectLabel: "3과목", subjectName: "법규 및 세제", questionCount: 0 },
];
const DISPLAY_NOISE_PATTERNS = [
  /최근 시험 다시보기/,
  /gosinet\.co\.kr/i,
  /^고시넷$/i,
  /^\.?증권투자권유자문/i,
  /^\d{2}회\s*시험\s*다시보기/i,
];
const COUNT_LABELS = {
  10: "10문제",
  20: "20문제",
  50: "50문제",
  100: "100문제",
  all: "전체",
};
const MODE_CONFIG = {
  daily: {
    startLabel: "오늘 문제 열기",
    showExam: false,
    showSubject: false,
    showCount: false,
    note: "",
    countOptions: [],
  },
  mock: {
    startLabel: "모의고사 시작",
    showExam: true,
    showSubject: false,
    showCount: true,
    note: "선택한 회차의 3과목 문제를 섞어 실전처럼 풉니다.",
    countOptions: [20, 50, 100],
  },
  random: {
    startLabel: "랜덤 세션 시작",
    showExam: true,
    showSubject: true,
    showCount: true,
    note: "필터 조건 안에서 문제를 무작위로 섞습니다.",
    countOptions: [10, 20, "all"],
  },
  subject: {
    startLabel: "과목 세션 시작",
    showExam: true,
    showSubject: true,
    showCount: true,
    note: "과목별 학습은 원본 순서대로, 회차를 고르면 해당 회차만 묶어서 풉니다.",
    countOptions: [10, 20, "all"],
  },
  review: {
    startLabel: "오답 세션 시작",
    showExam: false,
    showSubject: false,
    showCount: true,
    note: "틀린 문제는 복습 레벨이 0이 될 때까지 큐에 남아 반복 출제됩니다.",
    countOptions: [10, 20, "all"],
  },
};

const els = {
  bankCount: document.getElementById("bankCount"),
  streakCount: document.getElementById("streakCount"),
  reviewCount: document.getElementById("reviewCount"),
  dailyStatus: document.getElementById("dailyStatus"),
  dailyMessage: document.getElementById("dailyMessage"),
  examSummary: document.getElementById("examSummary"),
  attemptSummary: document.getElementById("attemptSummary"),
  installButton: document.getElementById("installButton"),
  installHint: document.getElementById("installHint"),
  modeButtons: Array.from(document.querySelectorAll(".mode-button")),
  practiceControls: document.getElementById("practiceControls"),
  practiceNote: document.getElementById("practiceNote"),
  examField: document.getElementById("examField"),
  subjectField: document.getElementById("subjectField"),
  countField: document.getElementById("countField"),
  examFilter: document.getElementById("examFilter"),
  subjectFilter: document.getElementById("subjectFilter"),
  countFilter: document.getElementById("countFilter"),
  startButton: document.getElementById("startButton"),
  restartButton: document.getElementById("restartButton"),
  sessionBoard: document.getElementById("sessionBoard"),
  resultBoard: document.getElementById("resultBoard"),
  emptyBoard: document.getElementById("emptyBoard"),
  emptyMessage: document.getElementById("emptyMessage"),
  sessionLabel: document.getElementById("sessionLabel"),
  sessionTitle: document.getElementById("sessionTitle"),
  progressText: document.getElementById("progressText"),
  progressBar: document.getElementById("progressBar"),
  questionCard: document.getElementById("questionCard"),
  prevButton: document.getElementById("prevButton"),
  nextButton: document.getElementById("nextButton"),
};

const state = {
  bank: null,
  mode: "daily",
  session: null,
  progress: loadProgress(),
  installPrompt: null,
};

init();

async function init() {
  bindEvents();
  registerServiceWorker();

  try {
    const response = await fetch("./data/question-bank.json");
    if (!response.ok) {
      throw new Error("문제은행을 불러오지 못했습니다.");
    }

    state.bank = await response.json();
    populateFilters();
    hydrateDailySession();
    renderMode();
  } catch (error) {
    showEmpty("문제은행 로딩에 실패했습니다. 로컬 서버로 열었는지 확인해 주세요.");
    console.error(error);
  }
}

function bindEvents() {
  els.modeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      state.mode = button.dataset.mode;
      state.session = null;
      renderMode();
    });
  });

  els.startButton.addEventListener("click", () => {
    startSession(false);
  });

  els.restartButton.addEventListener("click", () => {
    startSession(true);
  });

  els.prevButton.addEventListener("click", () => {
    if (!state.session || state.session.index === 0) {
      return;
    }
    state.session.index -= 1;
    renderSession();
  });

  els.nextButton.addEventListener("click", () => {
    if (!state.session) {
      return;
    }

    const question = currentQuestion();
    if (!question) {
      return;
    }

    const answered = state.session.answers[question.id];
    if (!answered) {
      return;
    }

    if (state.session.index < state.session.deck.length - 1) {
      state.session.index += 1;
      renderSession();
      return;
    }

    finishSession();
  });

  els.installButton.addEventListener("click", async () => {
    if (!state.installPrompt) {
      return;
    }
    state.installPrompt.prompt();
    await state.installPrompt.userChoice;
    state.installPrompt = null;
    els.installButton.hidden = true;
  });

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    state.installPrompt = event;
    els.installButton.hidden = false;
  });
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) {
    return;
  }

  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch((error) => {
      console.error("service worker registration failed", error);
    });
  });
}

function loadProgress() {
  const raw = readStoredProgress(STORAGE_KEY) ?? readStoredProgress(LEGACY_STORAGE_KEY);
  return normalizeProgress(raw);
}

function readStoredProgress(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch (error) {
    return null;
  }
}

function normalizeProgress(raw) {
  const progress = raw && typeof raw === "object" ? raw : {};
  const statsByQuestion = {};

  Object.entries(progress.statsByQuestion || {}).forEach(([questionId, stats]) => {
    statsByQuestion[questionId] = normalizeQuestionStats(stats);
  });

  return {
    dailySessions: progress.dailySessions || {},
    statsByQuestion,
    completedSessions: Array.isArray(progress.completedSessions) ? progress.completedSessions : [],
  };
}

function normalizeQuestionStats(stats = {}) {
  return {
    attempts: Number(stats.attempts) || 0,
    correct: Number(stats.correct) || 0,
    wrong: Number(stats.wrong) || 0,
    reviewLevel: Math.max(0, Number(stats.reviewLevel ?? stats.wrong ?? 0) || 0),
    lastResult: stats.lastResult || null,
    lastSeenAt: stats.lastSeenAt || null,
  };
}

function saveProgress() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state.progress));
}

function populateFilters() {
  const exams = [{ value: "all", label: "전체 회차" }].concat(
    state.bank.exams.map((exam) => ({
      value: String(exam.examId),
      label: `${exam.examLabel} (${exam.examDate})`,
    })),
  );

  const subjects = [{ value: "all", label: "전체 과목" }].concat(
    availableSubjects().map((subject) => ({
      value: String(subject.subjectId),
      label: `${subject.subjectLabel} ${subject.subjectName} (${subject.questionCount}문제)`,
    })),
  );

  setOptions(els.examFilter, exams);
  setOptions(els.subjectFilter, subjects);
  els.countFilter.value = "10";
}

function setOptions(select, items) {
  select.innerHTML = "";
  items.forEach((item) => {
    const option = document.createElement("option");
    option.value = item.value;
    option.textContent = item.label;
    select.appendChild(option);
  });
}

function setCountOptions(optionValues) {
  const currentValue = els.countFilter.value;
  const allowedValues = optionValues.map((value) => String(value));
  els.countFilter.innerHTML = "";

  optionValues.forEach((value) => {
    const option = document.createElement("option");
    option.value = String(value);
    option.textContent = COUNT_LABELS[value] || `${value}문제`;
    els.countFilter.appendChild(option);
  });

  if (allowedValues.includes(currentValue)) {
    els.countFilter.value = currentValue;
    return;
  }

  els.countFilter.value = String(optionValues[0] ?? "10");
}

function renderDashboard() {
  const reviewPool = buildReviewPool();
  els.bankCount.textContent = `${state.bank.questionCount}문제`;
  els.examSummary.textContent = state.bank.exams.map((exam) => `${exam.examLabel} ${exam.questionCount}문제`).join(" · ");
  els.streakCount.textContent = `${computeDailyStreak()}일`;
  els.reviewCount.textContent = `${reviewPool.length}문제`;
  els.attemptSummary.textContent = `${state.progress.completedSessions.length}회 / 정리 ${computeMasteredCount()}문제`;

  const today = state.progress.dailySessions[todayKey()];
  if (!today) {
    els.dailyStatus.textContent = "시작 전";
    els.dailyMessage.textContent = "오늘의 10문제를 아직 풀지 않았습니다.";
    return;
  }

  if (today.finished) {
    els.dailyStatus.textContent = `${today.score}/${today.deckIds.length}`;
    els.dailyMessage.textContent = "오늘 세션을 완료했습니다. 모의고사나 오답 복습으로 이어서 학습할 수 있습니다.";
    return;
  }

  const answeredCount = Object.keys(today.answers || {}).length;
  els.dailyStatus.textContent = `${answeredCount}/${today.deckIds.length}`;
  els.dailyMessage.textContent = "오늘 세션이 저장되어 있습니다. 이어서 풀 수 있습니다.";
}

function computeMasteredCount() {
  return Object.values(state.progress.statsByQuestion).filter((stats) => {
    return normalizeQuestionStats(stats).attempts > 0 && normalizeQuestionStats(stats).reviewLevel === 0;
  }).length;
}

function renderMode() {
  els.modeButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.mode === state.mode);
  });

  configurePracticeControls();

  if (state.mode === "daily") {
    hydrateDailySession();
  }

  renderDashboard();
  renderSurface();
}

function configurePracticeControls() {
  const config = MODE_CONFIG[state.mode];
  const usesPracticeControls = Boolean(config.showExam || config.showSubject || config.showCount);

  els.practiceControls.hidden = !usesPracticeControls;
  els.practiceNote.hidden = !config.note;
  els.practiceNote.textContent = config.note;
  els.examField.hidden = !config.showExam;
  els.subjectField.hidden = !config.showSubject;
  els.countField.hidden = !config.showCount;

  els.startButton.textContent = config.startLabel;
  els.restartButton.hidden = !["mock", "random", "subject"].includes(state.mode);
  els.restartButton.textContent = state.mode === "subject" ? "처음부터 다시" : "다시 섞기";

  if (config.showCount) {
    setCountOptions(config.countOptions);
  }

  if (state.mode === "mock" && els.examFilter.value === "all") {
    const latestExam = state.bank?.exams?.[state.bank.exams.length - 1];
    if (latestExam) {
      els.examFilter.value = String(latestExam.examId);
    }
  }

  if (state.mode === "subject" && els.subjectFilter.value === "all") {
    els.subjectFilter.value = String(availableSubjects()[0]?.subjectId || "1");
  }

  if (!config.showSubject) {
    els.subjectFilter.value = "all";
  }
}

function hydrateDailySession() {
  const saved = state.progress.dailySessions[todayKey()];
  if (!saved || !saved.deckIds?.length || saved.finished) {
    return;
  }

  state.session = {
    mode: "daily",
    title: "오늘의 10문제",
    label: formatDateLabel(todayKey()),
    deck: idsToQuestions(saved.deckIds),
    answers: saved.answers || {},
    index: saved.index || 0,
    finished: false,
  };
}

function renderSurface() {
  hide(els.resultBoard);
  hide(els.emptyBoard);

  if (state.session && !state.session.finished) {
    show(els.sessionBoard);
    renderSession();
    return;
  }

  hide(els.sessionBoard);
}

function startSession(forceNew) {
  if (!state.bank) {
    return;
  }

  if (state.mode === "daily") {
    startDailySession(forceNew);
    return;
  }

  if (state.mode === "mock") {
    startMockSession(forceNew);
    return;
  }

  if (state.mode === "random") {
    startRandomSession();
    return;
  }

  if (state.mode === "subject") {
    startSubjectSession();
    return;
  }

  startReviewSession();
}

function startDailySession(forceNew) {
  const key = todayKey();
  const saved = state.progress.dailySessions[key];

  if (saved && !forceNew) {
    state.session = {
      mode: "daily",
      title: "오늘의 10문제",
      label: formatDateLabel(key),
      deck: idsToQuestions(saved.deckIds),
      answers: saved.answers || {},
      index: saved.index || 0,
      finished: false,
    };
    renderSurface();
    return;
  }

  const deck = takeDeterministicSample(state.bank.questions, DAILY_COUNT, `${key}:daily`);
  state.session = {
    mode: "daily",
    title: "오늘의 10문제",
    label: formatDateLabel(key),
    deck,
    answers: {},
    index: 0,
    finished: false,
  };
  state.progress.dailySessions[key] = {
    deckIds: deck.map((item) => item.id),
    answers: {},
    index: 0,
    finished: false,
  };
  saveProgress();
  renderSurface();
}

function startMockSession() {
  const examId = els.examFilter.value;
  if (examId === "all") {
    showEmpty("모의고사는 회차를 선택해야 합니다.");
    return;
  }

  const filtered = state.bank.questions.filter((question) => String(question.examId) === examId);
  if (!filtered.length) {
    showEmpty("선택한 회차에 해당하는 문제가 없습니다.");
    return;
  }

  const exam = state.bank.exams.find((item) => String(item.examId) === examId);
  const count = resolveSelectedCount(filtered.length);
  const deck = shuffle(filtered.slice()).slice(0, count);

  state.session = {
    mode: "mock",
    title: `${exam?.examLabel || examId} 혼합 모의고사`,
    label: `${exam?.examLabel || examId} · 3과목 셔플 · ${count}문제`,
    deck,
    answers: {},
    index: 0,
    finished: false,
  };
  renderSurface();
}

function startRandomSession() {
  const filtered = filterQuestions();
  if (!filtered.length) {
    showEmpty("현재 필터로는 풀 수 있는 문제가 없습니다.");
    return;
  }

  const count = resolveSelectedCount(filtered.length);
  const deck = shuffle(filtered.slice()).slice(0, count);
  state.session = {
    mode: "random",
    title: "랜덤 연습",
    label: sessionPoolLabel(filtered.length, count),
    deck,
    answers: {},
    index: 0,
    finished: false,
  };
  renderSurface();
}

function startSubjectSession() {
  const filtered = filterQuestions().slice().sort(compareQuestionOrder);
  if (!filtered.length) {
    showEmpty("선택한 과목 조합에 해당하는 문제가 없습니다.");
    return;
  }

  const count = resolveSelectedCount(filtered.length);
  state.session = {
    mode: "subject",
    title: selectedSubjectTitle(),
    label: buildOrderedSessionLabel(filtered.length, count),
    deck: filtered.slice(0, count),
    answers: {},
    index: 0,
    finished: false,
  };
  renderSurface();
}

function startReviewSession() {
  const reviewPool = buildReviewPool();
  if (!reviewPool.length) {
    showEmpty("아직 쌓인 오답이 없습니다. 오늘의 문제나 모의고사를 먼저 풀어보세요.");
    return;
  }

  const count = resolveSelectedCount(reviewPool.length);
  state.session = {
    mode: "review",
    title: "오답 반복 복습",
    label: `${reviewPool.length}문제 큐 중 ${count}문제`,
    deck: reviewPool.slice(0, count),
    answers: {},
    index: 0,
    finished: false,
  };
  renderSurface();
}

function filterQuestions() {
  const exam = els.examFilter.value;
  const subject = els.subjectFilter.value;

  return state.bank.questions.filter((question) => {
    const examMatches = exam === "all" || String(question.examId) === exam;
    const subjectMatches = subject === "all" || String(question.subjectId) === subject;
    return examMatches && subjectMatches;
  });
}

function buildReviewPool() {
  if (!state.bank) {
    return [];
  }

  return state.bank.questions
    .filter((question) => getQuestionStats(question.id).reviewLevel > 0)
    .sort((left, right) => {
      const a = getQuestionStats(left.id);
      const b = getQuestionStats(right.id);
      if (b.reviewLevel !== a.reviewLevel) {
        return b.reviewLevel - a.reviewLevel;
      }
      if (b.wrong !== a.wrong) {
        return b.wrong - a.wrong;
      }
      return compareDateDesc(a.lastSeenAt, b.lastSeenAt) || compareQuestionOrder(left, right);
    });
}

function getQuestionStats(questionId) {
  return normalizeQuestionStats(state.progress.statsByQuestion[questionId]);
}

function currentQuestion() {
  return state.session?.deck[state.session.index] || null;
}

function renderSession() {
  const question = currentQuestion();
  if (!question) {
    showEmpty("세션에 문제가 없습니다.");
    return;
  }

  const answered = state.session.answers[question.id];
  const promptLines = displayLines(question.prompt);
  const titleText = promptLines.shift() || `Q${question.number}`;
  const subjectText = [question.subjectLabel, question.subjectName].filter(Boolean).join(" ");
  const stats = getQuestionStats(question.id);

  els.sessionLabel.textContent = state.session.label;
  els.sessionTitle.textContent = state.session.title;
  els.progressText.textContent = `${state.session.index + 1} / ${state.session.deck.length}`;
  els.progressBar.style.width = `${((state.session.index + 1) / state.session.deck.length) * 100}%`;
  els.prevButton.disabled = state.session.index === 0;
  els.nextButton.textContent = state.session.index === state.session.deck.length - 1 ? "결과 보기" : "다음";
  els.nextButton.disabled = !answered;

  els.questionCard.innerHTML = "";

  const head = createElement("div", { className: "question-head" });
  const chips = [chip(`${question.examLabel} · ${question.examDate}`)];
  if (subjectText) {
    chips.push(chip(subjectText));
  }
  chips.push(chip(`Q${question.number}`));
  if (stats.reviewLevel > 0) {
    chips.push(chip(`복습 ${stats.reviewLevel}`));
  }
  if (stats.attempts > 0) {
    chips.push(chip(`누적 ${stats.correct}/${stats.attempts}`));
  }
  head.append(...chips);

  const title = createElement("h3", { className: "question-title", text: titleText });
  const prompt = createPatternBlock(promptLines);

  const options = createElement("div", { className: "options" });
  question.options.forEach((option) => {
    const button = createElement("button", {
      className: optionClassName(question, option.id, answered),
      type: "button",
    });
    button.append(
      createElement("strong", { text: `${option.id}번` }),
      createElement("span", { className: "option-text", text: sanitizeDisplayText(option.text) }),
    );
    button.disabled = Boolean(answered);
    button.addEventListener("click", () => answerQuestion(question, option.id));
    options.append(button);
  });

  els.questionCard.append(head, title);
  if (prompt) {
    els.questionCard.append(prompt);
  }
  els.questionCard.append(options);

  if (answered) {
    els.questionCard.append(renderAnswerPanel(question, answered));
  }
}

function renderAnswerPanel(question, selectedId) {
  const isCorrect = selectedId === question.answer;
  const panel = createElement("section", { className: "answer-panel" });
  const banner = createElement("div", {
    className: `answer-banner ${isCorrect ? "is-correct" : "is-wrong"}`,
    text: isCorrect ? "정답입니다." : "오답입니다.",
  });
  const meta = createElement("p", {
    className: "answer-meta",
    text: `정답: ${question.answer}번 · PDF 문제 ${question.questionPage}쪽 / 해설 ${question.answerPage}쪽`,
  });

  panel.append(banner, meta);

  if (question.explanation) {
    const details = createElement("details", { className: "explanation" });
    const summary = createElement("summary", { text: "해설 보기" });
    const body = createElement("div", { className: "explanation-body", text: sanitizeDisplayText(question.explanation) });
    details.append(summary, body);
    panel.append(details);
  }

  return panel;
}

function answerQuestion(question, optionId) {
  state.session.answers[question.id] = optionId;

  if (state.session.mode === "daily") {
    const saved = state.progress.dailySessions[todayKey()];
    if (saved) {
      saved.answers[question.id] = optionId;
      saved.index = state.session.index;
      saveProgress();
    }
  }

  renderSession();
}

function finishSession() {
  state.session.finished = true;
  const score = computeScore(state.session);

  recordSessionProgress(state.session, score);
  renderDashboard();
  renderResult(score);
}

function recordSessionProgress(session, score) {
  const completedAt = new Date().toISOString();

  Object.entries(session.answers).forEach(([questionId, selected]) => {
    const question = state.bank.questions.find((item) => item.id === questionId);
    if (!question) {
      return;
    }

    const stats = normalizeQuestionStats(state.progress.statsByQuestion[questionId]);
    const isCorrect = selected === question.answer;

    stats.attempts += 1;
    stats.lastSeenAt = completedAt;
    stats.lastResult = isCorrect ? "correct" : "wrong";

    if (isCorrect) {
      stats.correct += 1;
      stats.reviewLevel = Math.max(0, stats.reviewLevel - 1);
    } else {
      stats.wrong += 1;
      stats.reviewLevel = Math.min(stats.reviewLevel + 2, 12);
    }

    state.progress.statsByQuestion[questionId] = stats;
  });

  state.progress.completedSessions.unshift({
    mode: session.mode,
    title: session.title,
    score,
    total: session.deck.length,
    completedAt,
  });
  state.progress.completedSessions = state.progress.completedSessions.slice(0, 50);

  if (session.mode === "daily") {
    state.progress.dailySessions[todayKey()] = {
      deckIds: session.deck.map((item) => item.id),
      answers: session.answers,
      index: session.deck.length - 1,
      finished: true,
      score,
      completedAt,
    };
  }

  saveProgress();
}

function renderResult(score) {
  hide(els.sessionBoard);
  hide(els.emptyBoard);
  show(els.resultBoard);

  const wrongQuestions = state.session.deck.filter((question) => state.session.answers[question.id] !== question.answer);
  const reviewRemaining = state.session.deck.filter((question) => getQuestionStats(question.id).reviewLevel > 0);
  const accuracy = Math.round((score / state.session.deck.length) * 100);

  els.resultBoard.innerHTML = "";

  const wrapper = createElement("div", { className: "result-summary" });
  const hero = createElement("div", { className: "result-hero" });
  const left = createElement("div");
  left.append(
    createElement("span", { className: "result-label", text: state.session.title }),
    createElement("h2", { text: "세션 완료" }),
    createElement("p", { text: `${state.session.label} · 총 ${state.session.deck.length}문제` }),
  );
  const right = createElement("div", { className: "result-score", text: `${score}/${state.session.deck.length}` });
  hero.append(left, right);

  const grid = createElement("div", { className: "result-grid" });
  grid.append(
    resultCard("정답률", `${accuracy}%`),
    resultCard("틀린 문제", `${wrongQuestions.length}문제`),
    resultCard("복습 큐", `${reviewRemaining.length}문제`),
  );

  wrapper.append(hero, grid);

  if (wrongQuestions.length) {
    const reviewTitle = createElement("h3", { text: "이번 세션 오답" });
    const reviewList = createElement("div", { className: "review-list" });
    wrongQuestions.slice(0, 6).forEach((question) => {
      const item = createElement("article", { className: "review-item" });
      const stats = getQuestionStats(question.id);
      item.append(
        createElement("strong", { text: `${question.examLabel} Q${question.number}` }),
        createElement("p", { text: firstDisplayLine(question.prompt) }),
        createElement("p", { text: `정답: ${question.answer}번 · 복습 레벨 ${stats.reviewLevel}` }),
      );
      reviewList.append(item);
    });
    wrapper.append(reviewTitle, reviewList);
  }

  const actions = createElement("div", { className: "result-actions" });
  const dailyButton = createElement("button", { className: "primary-button", type: "button", text: "오늘의 문제로 돌아가기" });
  dailyButton.addEventListener("click", () => {
    state.mode = "daily";
    state.session = null;
    renderMode();
  });

  const reviewButton = createElement("button", { className: "ghost-button", type: "button", text: "오답 복습 시작" });
  reviewButton.addEventListener("click", () => {
    state.mode = "review";
    state.session = null;
    renderMode();
    startSession(false);
  });

  actions.append(dailyButton, reviewButton);
  wrapper.append(actions);

  els.resultBoard.append(wrapper);
}

function computeScore(session) {
  return session.deck.reduce((total, question) => {
    return total + (session.answers[question.id] === question.answer ? 1 : 0);
  }, 0);
}

function computeDailyStreak() {
  const completed = Object.entries(state.progress.dailySessions)
    .filter(([, session]) => session.finished)
    .map(([date]) => date)
    .sort()
    .reverse();

  let streak = 0;
  let cursor = todayKey();
  for (const date of completed) {
    if (date !== cursor) {
      break;
    }
    streak += 1;
    cursor = previousDate(cursor);
  }
  return streak;
}

function takeDeterministicSample(items, count, seedKey) {
  const rng = mulberry32(hashCode(seedKey));
  const copy = items.slice();
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(rng() * (index + 1));
    [copy[index], copy[swapIndex]] = [copy[swapIndex], copy[index]];
  }
  return copy.slice(0, Math.min(count, copy.length));
}

function shuffle(items) {
  for (let index = items.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(Math.random() * (index + 1));
    [items[index], items[swapIndex]] = [items[swapIndex], items[index]];
  }
  return items;
}

function availableSubjects() {
  return state.bank?.subjects?.length ? state.bank.subjects : DEFAULT_SUBJECTS;
}

function resolveSelectedCount(poolSize) {
  if (els.countFilter.value === "all") {
    return poolSize;
  }
  return Math.min(Number(els.countFilter.value), poolSize);
}

function compareQuestionOrder(left, right) {
  if (left.examId !== right.examId) {
    return left.examId - right.examId;
  }
  return left.number - right.number;
}

function compareDateDesc(left, right) {
  if (!left && !right) {
    return 0;
  }
  if (!left) {
    return 1;
  }
  if (!right) {
    return -1;
  }
  return String(right).localeCompare(String(left));
}

function optionClassName(question, optionId, answered) {
  let className = "option-button";
  if (!answered) {
    return className;
  }
  if (optionId === question.answer) {
    className += " is-correct";
  }
  if (optionId === answered && optionId !== question.answer) {
    className += " is-selected is-wrong";
  }
  if (optionId === answered && optionId === question.answer) {
    className += " is-selected";
  }
  return className;
}

function sessionPoolLabel(filteredCount, selectedCount) {
  return `${filteredCount}문제 풀에서 ${selectedCount}문제 생성`;
}

function selectedOptionLabel(select) {
  return select.options[select.selectedIndex]?.textContent?.replace(/\s+\(\d+문제\)$/, "") || "";
}

function selectedSubjectTitle() {
  const subject = selectedOptionLabel(els.subjectFilter);
  return subject === "전체 과목" ? "과목별 학습" : `${subject} 학습`;
}

function buildOrderedSessionLabel(filteredCount, selectedCount) {
  const exam = selectedOptionLabel(els.examFilter);
  const subject = selectedOptionLabel(els.subjectFilter);
  const countLabel = selectedCount === filteredCount ? "전체" : `${selectedCount}문제`;
  return `${exam} · ${subject} · 원본 순서 · ${countLabel}`;
}

function formatDateLabel(key) {
  const [year, month, day] = key.split("-").map(Number);
  return `${year}. ${month}. ${day}.`;
}

function idsToQuestions(ids) {
  const lookup = new Map(state.bank.questions.map((question) => [question.id, question]));
  return ids.map((id) => lookup.get(id)).filter(Boolean);
}

function todayKey() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function previousDate(key) {
  const date = new Date(`${key}T00:00:00`);
  date.setDate(date.getDate() - 1);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function sanitizeDisplayText(text) {
  const lines = [];

  String(text || "")
    .split("\n")
    .forEach((rawLine) => {
      const line = rawLine.replace(/\u00a0/g, " ").trim();
      if (!line || DISPLAY_NOISE_PATTERNS.some((pattern) => pattern.test(line))) {
        return;
      }
      if (lines[lines.length - 1] === line) {
        return;
      }
      lines.push(line);
    });

  return lines.join("\n");
}

function displayLines(text) {
  return sanitizeDisplayText(text)
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function firstDisplayLine(text) {
  return displayLines(text)[0] || "";
}

function hashCode(value) {
  let hash = 0;
  for (let index = 0; index < value.length; index += 1) {
    hash = (hash << 5) - hash + value.charCodeAt(index);
    hash |= 0;
  }
  return hash >>> 0;
}

function mulberry32(seed) {
  return function random() {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function createElement(tag, options = {}) {
  const element = document.createElement(tag);
  if (options.className) {
    element.className = options.className;
  }
  if (options.text) {
    element.textContent = options.text;
  }
  if (options.type) {
    element.type = options.type;
  }
  return element;
}

function chip(text) {
  return createElement("span", { className: "chip", text });
}

function createPatternBlock(lines) {
  if (!lines.length) {
    return null;
  }
  return createElement("div", {
    className: "question-pattern",
    text: lines.join("\n"),
  });
}

function resultCard(label, value) {
  const card = createElement("article", { className: "result-card" });
  card.append(createElement("span", { className: "result-label", text: label }), createElement("strong", { text: value }));
  return card;
}

function show(element) {
  element.hidden = false;
}

function hide(element) {
  element.hidden = true;
}

function showEmpty(message) {
  hide(els.sessionBoard);
  hide(els.resultBoard);
  show(els.emptyBoard);
  els.emptyMessage.textContent = message;
}
