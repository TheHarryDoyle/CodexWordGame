const app = document.querySelector("#app");
const READING_RECORDING_BITS_PER_SECOND = 32000;
const SPANISH_CHATGPT_PROJECT_URL = "https://chatgpt.com/g/g-p-6a5bdb78aecc8191a8f17d8d3fe3fd20-spanish-conversation-practice/project";
const SPANISH_CONVERSATION_STARTER = [
  "Start today's Spanish conversation.",
  "Use the attached official Rosetta Stone Spanish (Latin America) course-content sources and this project's conversation history for context.",
  "When Voice begins, first ask one short question about what I just practiced or remember from Rosetta Stone.",
  "Use whatever I mention naturally in the conversation without turning it into a quiz; if I do not know or remember, accept that and continue normally.",
  "Keep it natural, not flashcards, translation questions, or vocabulary testing.",
  "Match my current level: use short, natural Spanish and cover one idea at a time.",
  "If I show confusion or ask in English, explain accurately in English before continuing in Spanish.",
  "When I confuse verb forms, show the infinitive and a short relevant conjugation contrast.",
  "Correct me briefly and accurately, and never claim I have mastered something unless I have demonstrated it repeatedly.",
  "During this Spanish Voice session, do not add or speak a date, time, or timestamp at the beginning of any response, even if custom instructions normally request one.",
  "Do not assume or claim my exact Rosetta Stone lesson or completion status; adapt only from what I say.",
  "Reply LISTO and wait for Voice.",
].join(" ");
let currentChoices = [];
let currentSpeakWord = "";
let vocabCurrentState = null;
let vocabQuestionToken = "";
let vocabAnswerPending = false;
let vocabPendingAnswer = "";
let vocabRequestSerial = 0;
let speechEnabled = true;
let wordStatRows = [];
let wordStatSort = "priority";
let logProblems = [];
let logProgress = {};
let logIndex = 0;
let logStreak = 0;
let logFeedback = null;
let logDraft = "";
let logScratch = {};
let logQuestionStartedAt = 0;
let logImageData = "";
let logImageName = "";
let logOcrResult = null;
let logOcrBusy = false;
let activeMathTopic = null;
let mathReviewData = null;
let afoqtQuestions = [];
let afoqtProgress = {};
let afoqtSectionFormat = {};
let afoqtDiagnostics = {};
let afoqtTargetedQuestionIds = [];
let afoqtOfficialAnalogyIds = [];
let afoqtDeckCoverage = {};
let afoqtCandidateSummary = {};
let afoqtRelationshipDiagnostics = {};
let afoqtRelationshipChoices = [];
let afoqtRelationshipProgress = {};
let afoqtSynonymAntonymProgress = {};
let afoqtWordKnowledgeQuestions = [];
let afoqtWordKnowledgeProgress = {};
let afoqtWordKnowledgeDiagnostics = {};
let afoqtWordKnowledgeStatus = {};
let afoqtWordKnowledgeSelections = {};
let afoqtWordKnowledgeFormat = {};
let afoqtOfficialWordKnowledgeQuestions = [];
let afoqtReadingQuestions = [];
let afoqtReadingProgress = {};
let afoqtReadingDiagnostics = {};
let afoqtReadingSelections = {};
let afoqtReadingFormat = {};
let afoqtOfficialSamples = [];
let afoqtOfficialSections = [];
let afoqtOfficialProgress = {};
let afoqtOfficialDiagnostics = {};
let afoqtOfficialNotice = "";
let afoqtRun = null;
let afoqtRelationshipRun = null;
let afoqtWordKnowledgeRun = null;
let afoqtReadingRun = null;
let afoqtOfficialRun = null;
let afoqtTimerId = null;
let dailyOperations = null;
let dailyClockId = null;
let dailyVisibilityRefreshBound = false;
let dailyRecorder = null;
let dailyRecorderStream = null;
let dailyRecordingChunks = [];
let dailyRecordingStartedAt = 0;
let dailyRecordingWallStartedAt = 0;
let dailyBusy = false;
let dailyMessage = "";
let dailyExportMarkdown = "";
let spanishConversationDraft = "";
let rosettaSessionController = null;
let healthDashboard = null;
let healthBusy = false;
let healthMessage = "";
let healthTrendSelection = {};
let healthLoadSelection = "";
let readingLibraryData = null;
let readingScanBusy = false;
let readingMessage = "";
let readingSearch = "";
let readingTypeFilter = "all";
let readingStatusFilter = "all";
let readingLibraryView = "shelf";
let readingPositionBusy = "";
let readingSelectedItemId = "";
let readingReaderMessage = "";
let readingReaderPages = {};
let readingPdfInfos = {};
let avalonDashboard = null;
let avalonRefreshId = null;
let avalonBusy = false;
let avalonMessage = "";
let avalonPayoutSelection = "";
let rootQuestions = [];
let rootProgress = {};
let rootDiagnostics = {};
let rootSelections = {};
let rootSummary = {};
let rootRun = null;
let transformationProblems = [];
let transformationProgress = {};
let transformationIndex = 0;
let transformationFeedback = null;
let transformationTutor = null;
let transformationStartedAt = 0;
let transformationMode = "verified";
let transformationRunAnswers = [];
let transformationPlanSource = "";
let transformationAdaptiveBusy = false;
let importedPracticeData = null;
let importedPracticeRun = null;
let importedPracticeTimerId = null;
let certificationOverviewCache = null;
let greWritingData = null;
let greWritingIndex = 0;
let greWritingTimerId = null;
let greWritingSeconds = 1800;

const GRE_SAVED_ANSWERS_KEY = "codexGrePracticeSavedAnswers";
const GRE_SAVED_ANSWERS_LIMIT = 160;
const AFOQT_SAVED_ANSWERS_KEY = "codexAfoqtSavedAnswers";
const AFOQT_SAVED_ANSWERS_LIMIT = 300;
let afoqtSavedAnswers = loadAfoqtSavedAnswers();

const afoqtRelationLabels = {
  synonym: "Synonym",
  antonym: "Antonym",
  degree: "Degree or intensity",
  young_to_adult: "Immature to mature",
  worker_workplace: "Worker to workplace",
  tool_user: "Tool to user",
  object_function: "Object to function",
  part_whole: "Part to whole",
  category_member: "Category to member",
  creator_product: "Creator to creation",
  cause_effect: "Cause or process to result",
  sequence: "Sequence",
  item_container: "Contents to container",
};

function loadAfoqtSavedAnswers() {
  try {
    const parsed = JSON.parse(window.localStorage?.getItem(AFOQT_SAVED_ANSWERS_KEY) || "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item === "object" && item.answer)
      .slice(0, AFOQT_SAVED_ANSWERS_LIMIT);
  } catch (_error) {
    return [];
  }
}

function persistAfoqtSavedAnswers() {
  try {
    window.localStorage?.setItem(
      AFOQT_SAVED_ANSWERS_KEY,
      JSON.stringify(afoqtSavedAnswers.slice(0, AFOQT_SAVED_ANSWERS_LIMIT)),
    );
  } catch (_error) {}
}

function cloneAfoqtAnswer(answer) {
  try {
    return JSON.parse(JSON.stringify(answer || {}));
  } catch (_error) {
    return {};
  }
}

function afoqtSavedSectionLabel(section) {
  return {
    all: "All AFOQT",
    verbal_analogies: "Verbal Analogies",
    relationship_drill: "Focused Relationships",
    word_knowledge: "Word Knowledge",
    reading_comprehension: "Reading Comprehension",
    official_legacy: "Source-Locked Samples",
  }[section] || "AFOQT";
}

function afoqtSavedSectionKeys(scope = "all") {
  if (scope === "all") return null;
  if (scope === "verbal_analogies") return new Set(["verbal_analogies", "relationship_drill"]);
  return new Set([scope]);
}

function afoqtSavedAnswersFor(scope = "all", wrongOnly = false) {
  const sectionKeys = afoqtSavedSectionKeys(scope);
  return afoqtSavedAnswers.filter((item) =>
    (!sectionKeys || sectionKeys.has(item.section)) && (!wrongOnly || !item.correct)
  );
}

function afoqtSavedAnswerSummary(scope = "all") {
  const answers = afoqtSavedAnswersFor(scope, false);
  const wrong = answers.filter((item) => !item.correct);
  return {
    total: answers.length,
    wrong: wrong.length,
    correct: answers.length - wrong.length,
    latest: answers[0],
  };
}

function afoqtModeLabel(section, mode) {
  if (section === "word_knowledge") return afoqtWordKnowledgeModeLabel(mode);
  if (section === "reading_comprehension") return afoqtReadingModeLabel(mode);
  if (section === "official_legacy") return afoqtOfficialSectionLabel(mode);
  if (section === "relationship_drill") {
    return mode === "synonym_antonym" ? "Synonym vs Antonym" : "Relationship Recognition";
  }
  if (section === "verbal_analogies") {
    return {
      study: "Study drill",
      targeted: "Target weak relationships",
      timed: "Timed section",
      official: "Source-locked sample",
    }[mode] || "Verbal Analogies";
  }
  return String(mode || "Practice").replaceAll("_", " ");
}

function saveAfoqtAnswer(section, mode, answer, extra = {}) {
  const saved = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    saved_at: new Date().toISOString(),
    section,
    section_label: afoqtSavedSectionLabel(section),
    mode,
    mode_label: extra.mode_label || afoqtModeLabel(section, mode),
    correct: Boolean(answer?.correct),
    question_id: answer?.question_id || extra.question_id || "",
    prompt: answer?.prompt || extra.prompt || "",
    item_label: extra.item_label || answer?.word || answer?.passage_title || answer?.section_label || "",
    answer: cloneAfoqtAnswer(answer),
  };
  afoqtSavedAnswers = [
    saved,
    ...afoqtSavedAnswers.filter((item) =>
      !(item.section === saved.section && item.question_id === saved.question_id && item.mode === saved.mode)
    ),
  ].slice(0, AFOQT_SAVED_ANSWERS_LIMIT);
  persistAfoqtSavedAnswers();
}

function renderAfoqtSavedAnswerPanel(scope = "all") {
  const summary = afoqtSavedAnswerSummary(scope);
  const latestText = summary.latest
    ? `${afoqtSavedSectionLabel(summary.latest.section)} | ${summary.latest.mode_label}`
    : "answer a question to create review cards";
  return `
    <section class="afoqt-saved-panel">
      <div class="section-heading">
        <div><div class="eyebrow">Saved answer review</div><h2>Browser-local AFOQT cards</h2></div>
      </div>
      <div class="afoqt-diagnostic-grid">
        <article><strong>Saved answers</strong><span>${summary.total}</span></article>
        <article><strong>Wrong-answer cards</strong><span>${summary.wrong}</span></article>
        <article><strong>Correct cards</strong><span>${summary.correct}</span></article>
        <article><strong>Latest</strong><span>${escapeHtml(latestText)}</span></article>
      </div>
      <div class="afoqt-summary-actions">
        <button onclick="renderAfoqtSavedReview('${escapeHtml(scope)}', true)" ${summary.wrong ? "" : "disabled"}>Review saved misses</button>
        <button class="secondary" onclick="renderAfoqtSavedReview('${escapeHtml(scope)}', false)" ${summary.total ? "" : "disabled"}>All saved answers</button>
      </div>
      <p class="afoqt-practice-notice">These cards stay in this browser only. They do not change Word Game mastery, AFOQT diagnostics, or the shared activity database.</p>
    </section>
  `;
}

function afoqtSavedReviewBackAction(scope) {
  return {
    verbal_analogies: "renderAfoqtVerbalAnalogies()",
    word_knowledge: "renderAfoqtWordKnowledge()",
    reading_comprehension: "renderAfoqtReading()",
    official_legacy: "renderAfoqtOfficialSamples()",
  }[scope] || "renderAfoqtHub()";
}

function renderAfoqtSavedReview(scope = "all", wrongOnly = true) {
  cleanupAfoqtTimer();
  const answers = afoqtSavedAnswersFor(scope, wrongOnly).slice(0, 80);
  const allSummary = afoqtSavedAnswerSummary(scope);
  const title = wrongOnly ? "Saved wrong-answer review" : "Saved answer review";
  shell(`
    <header class="module-heading">
      <div class="eyebrow">${escapeHtml(afoqtSavedSectionLabel(scope))}</div>
      <h1>${title}</h1>
      <p>Review cards from checked AFOQT answers saved in this browser. Server-side diagnostics remain unchanged.</p>
    </header>
    <section class="stats-overview" aria-label="Saved AFOQT answer cards">
      ${metricCard("Cards shown", answers.length, wrongOnly ? "wrong answers only" : "all saved answers")}
      ${metricCard("Saved misses", allSummary.wrong, "local review stack")}
      ${metricCard("Saved correct", allSummary.correct, "reinforcement cards")}
      ${metricCard("Storage", "Local", "this browser only")}
    </section>
    <section class="afoqt-review afoqt-saved-review">
      <div class="section-heading">
        <div><div class="eyebrow">Review cards</div><h2>${wrongOnly ? "Missed items" : "Saved answers"}</h2></div>
      </div>
      ${answers.length
        ? answers.map((item) => renderAfoqtSavedAnswerCard(item)).join("")
        : `<p class="afoqt-practice-notice">No ${wrongOnly ? "saved misses" : "saved answers"} for this scope yet.</p>`}
    </section>
    <div class="afoqt-summary-actions">
      <button onclick="renderAfoqtSavedReview('${escapeHtml(scope)}', ${wrongOnly ? "false" : "true"})" ${allSummary.total ? "" : "disabled"}>${wrongOnly ? "Show all saved answers" : "Show misses only"}</button>
      <button class="secondary" onclick="${afoqtSavedReviewBackAction(scope)}">Back to ${escapeHtml(afoqtSavedSectionLabel(scope))}</button>
    </div>
  `, true);
  scrollAfoqtToTop();
}

function renderAfoqtSavedAnswerCard(saved) {
  const answer = saved.answer || {};
  const when = saved.saved_at ? new Date(saved.saved_at).toLocaleString() : "saved answer";
  const label = `${saved.correct ? "Saved correct" : "Saved miss"} | ${saved.mode_label || afoqtModeLabel(saved.section, saved.mode)}`;
  let body = "";
  if (saved.section === "word_knowledge") body = renderAfoqtWordKnowledgeResponse(answer, label);
  else if (saved.section === "reading_comprehension") body = renderAfoqtReadingResponse(answer, label);
  else if (saved.section === "official_legacy") body = renderAfoqtOfficialResponse(answer, label);
  else if (saved.section === "relationship_drill") body = renderAfoqtRelationshipResponse(answer, label);
  else body = renderAfoqtResponse(answer, label);
  return `
    <article class="afoqt-saved-card">
      <div class="afoqt-saved-meta">
        <strong>${escapeHtml(afoqtSavedSectionLabel(saved.section))}</strong>
        <span>${escapeHtml(when)}</span>
        ${saved.item_label ? `<span>${escapeHtml(saved.item_label)}</span>` : ""}
      </div>
      ${body}
    </article>
  `;
}

const modes = [
  ["Daily Plan", "daily"],
  ["Unseen Word Sort", "unseen"],
  ["Due + Weak Drill", "backlog"],
  ["Precision Drill", "precision"],
  ["Dictionary Run", "definition"],
  ["Mixed Run", "mixed"],
  ["Reverse Run", "reverse"],
  ["Synonym Run", "synonym"],
  ["Antonym Run", "antonym"],
  ["Sentence Run", "sentence"],
];

const mathPracticeTopics = {
  logs: {
    key: "logs",
    apiBase: "/api/logs",
    title: "Logarithms",
    description: "Exact free-response drills. Each checked answer contributes to shared activity statistics.",
    storageKey: "codexLogScratch",
    answerPlaceholder: "Exact answer",
    scratchPlaceholder: "Work through powers, fractions, or substitutions here.",
    answerHelp: "Fractions like 3/2, decimals, x = 32, and sqrt(5) are accepted.",
    missingTitle: "Log problems unavailable",
  },
  factorization: {
    key: "factorization",
    apiBase: "/api/factorization",
    title: "Polynomial Factorization",
    description: "Factor completely. Equivalent factor orderings are accepted and shared activity is tracked separately.",
    storageKey: "codexFactorizationScratch",
    answerPlaceholder: "Example: (x+2)(x^2+3)",
    scratchPlaceholder: "Work through grouping, substitutions, roots, or special products here.",
    answerHelp: "Use x, parentheses, ^ for powers, and optional * signs. The factorization must be complete.",
    missingTitle: "Factorization is unavailable",
  },
};

const plannedMathTopics = [
  "Exponentials",
  "Algebra 2 mixed",
  "Geometry",
  "Statistics",
  "Trigonometry",
  "Precalculus",
];

const importedPracticeRoutes = {
  "/gre/text-completion": {
    sectionKey: "gre_verbal",
    endpoint: "/api/gre/text-completion/questions",
    backPath: "/gre",
    eyebrow: "GRE Verbal Source Bank",
  },
  "/gre/quant": {
    sectionKey: "gre_quant",
    endpoint: "/api/gre/quant/questions",
    backPath: "/gre",
    eyebrow: "GRE Quant Source Bank",
  },
  "/certifications/aws-devops": {
    sectionKey: "aws_devops_professional",
    endpoint: "/api/certifications/aws-devops/questions",
    backPath: "/certifications",
    eyebrow: "Certification Practice",
  },
  "/certifications/terraform": {
    sectionKey: "terraform_associate",
    endpoint: "/api/certifications/terraform/questions",
    backPath: "/certifications",
    eyebrow: "Certification Practice",
  },
  "/certifications/pmp": {
    sectionKey: "pmp_legacy",
    endpoint: "/api/certifications/pmp/questions",
    backPath: "/certifications",
    eyebrow: "Certification Practice",
  },
};

const hubSections = [
  ["Hub", "/"],
  ["Word Game", "/vocab"],
  ["GRE", "/gre"],
  ["AFOQT", "/afoqt"],
  ["Certs", "/certifications"],
  ["Math", "/math"],
  ["Roots", "/roots"],
  ["Daily", "/daily"],
  ["Health", "/health"],
  ["Reading", "/reading"],
  ["Miner", "/miner"],
  ["Stats", "/stats"],
];

async function api(path, body = null) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.message || `Request failed: ${path}`);
  return payload;
}

function currentPath() {
  const normalized = window.location.pathname.replace(/\/+$/, "");
  return normalized || "/";
}

function globalNav() {
  const path = currentPath();
  const links = hubSections
    .map(
      ([label, href]) => {
        const active = path === href
          || (href === "/math" && ["/logs", "/factorization", "/transformations"].includes(path))
          || (href === "/afoqt" && path.startsWith("/afoqt/"))
          || (href === "/gre" && path.startsWith("/gre/"))
          || (href === "/certifications" && path.startsWith("/certifications/"));
        return `<a href="${href}" class="hub-nav-link${active ? " active" : ""}">${label}</a>`;
      }
    )
    .join("");
  return `
    <nav class="hub-nav" aria-label="Study applications">
      <a class="hub-brand" href="/">Codex Study Hub</a>
      <div class="hub-tabs">${links}</div>
      <details class="app-switcher">
        <summary>Apps</summary>
        <div class="app-switcher-menu">${links}</div>
      </details>
    </nav>
  `;
}

function shell(content, wide = false) {
  app.innerHTML = `
    <div class="site-shell">
      ${globalNav()}
      <main class="app-shell${wide ? " app-shell-wide" : ""}">${content}</main>
    </div>
  `;
}

function topbar(title) {
  return `
    <div class="topbar">
      <button onclick="navigate('/vocab')">Menu</button>
      <div class="topbar-title">${escapeHtml(title)}</div>
      <button onclick="navigate('/stats')">Stats</button>
    </div>
  `;
}

async function navigate(path) {
  if (currentPath() !== path) window.history.pushState({}, "", path);
  await renderRoute();
}

async function renderHubDashboard() {
  let stats = null;
  let hubStats = null;
  let readingLibrary = null;
  let health = null;
  let avalon = null;
  try {
    [stats, hubStats] = await Promise.all([
      api("/api/stats"),
      api("/api/hub/stats"),
    ]);
    readingLibrary = await api("/api/reading/library").catch(() => null);
    health = await api("/api/health").catch(() => null);
    avalon = await api("/api/avalon/dashboard").catch(() => null);
  } catch (_err) {
    try {
      stats = await api("/api/stats");
    } catch (_statsErr) {
      stats = null;
    }
  }
  const activity = hubStats?.today?.answered ?? stats?.daily?.activity_today_answered ?? 0;
  const dailyGoal = Number(stats?.daily?.daily_goal || stats?.daily?.recommended_goal || 120);
  const dailyAnswered = Number(stats?.daily?.today_answered || 0);
  const dailySeconds = Number(stats?.daily?.today_active_seconds || hubStats?.vocab_today_by_mode?.daily?.active_seconds || 0);
  const afoqtActivity = hubStats?.by_module?.afoqt || {};
  const greActivity = hubStats?.by_module?.gre || {};
  const certificationActivity = hubStats?.by_module?.certifications || {};
  const rootsActivity = hubStats?.by_module?.roots || {};
  const operations = hubStats?.daily_operations || {};
  const readingCounts = readingLibrary?.counts || {};
  const healthRequiredComplete = Number(health?.required_complete || 0);
  const healthRequiredTotal = Number(health?.required_total || 0);
  const minerMode = avalon?.scheduler?.effective_mode || "unknown";
  const minerHashrate = avalon?.f2pool?.summary?.hashrate_th_s;
  shell(`
    <header class="hub-heading">
      <div class="eyebrow">Local Study Command</div>
      <h1>Codex Study Hub</h1>
      <p>Vocabulary, GRE foundations, AFOQT verbal practice, certification banks, and focused math drills share one local study record.</p>
    </header>
    <section class="module-grid" aria-label="Study modules">
      <a class="module-card ready" href="/vocab">
        <span class="module-status">Active</span>
        <h2>Codex Word Game</h2>
        <p>Daily Plan, unseen sorting, due and weak drills, precision practice, pronunciation, and complete vocabulary statistics.</p>
        <strong>${stats ? `${stats.total} answered | ${stats.accuracy}% accuracy` : "Open vocabulary training"}</strong>
      </a>
      <a class="module-card ready" href="/gre">
        <span class="module-status">Foundation</span>
        <h2>GRE Practice</h2>
        <p>Audited text-completion and quant foundations with Word Game credit for tested vocabulary.</p>
        <strong>${Number(greActivity.answered || 0)} GRE answers tracked</strong>
      </a>
      <a class="module-card ready" href="/afoqt">
        <span class="module-status">Active</span>
        <h2>AFOQT Practice</h2>
        <p>Verbal Analogies and full-deck Word Knowledge are live with adaptive study, focused repair, and official-length timed sections.</p>
        <strong>${Number(afoqtActivity.answered || 0)} AFOQT verbal answers tracked</strong>
      </a>
      <a class="module-card ready" href="/math">
        <span class="module-status">Active</span>
        <h2>Math Practice</h2>
        <p>Logarithms, polynomial factorization, and function transformations with separate diagnostics and optional local tutoring.</p>
        <strong>Choose a math topic</strong>
      </a>
      <a class="module-card ready" href="/roots">
        <span class="module-status">New</span>
        <h2>Vocabulary Roots</h2>
        <p>Curated Vocabulary Builder root practice with separate root mastery and safe links back to deck words.</p>
        <strong>${Number(rootsActivity.answered || 0)} root answers tracked</strong>
      </a>
      <a class="module-card ready" href="/certifications">
        <span class="module-status">Imported</span>
        <h2>Certification Practice</h2>
        <p>AWS DevOps Professional, Terraform Associate, and clearly labeled legacy PMP practice.</p>
        <strong>${Number(certificationActivity.answered || 0)} certification answers tracked</strong>
      </a>
      <a class="module-card ready" href="/daily">
        <span class="module-status">Active</span>
        <h2>Daily Operations</h2>
        <p>Reading, Khan Academy, CodeChef, Rosetta Stone, and Duolingo sessions with monthly adherence.</p>
        <strong>${Number(operations.today?.completed || 0)}/${Number(operations.today?.total || 6)} routines complete today</strong>
      </a>
      <a class="module-card ready" href="/health">
        <span class="module-status">Lab</span>
        <h2>Health Baseline</h2>
        <p>Device-backed daily evidence for weigh-ins, morning blood pressure, walks, sleep, and optional body metrics.</p>
        <strong>${health ? `${healthRequiredComplete}/${healthRequiredTotal} required signals today` : "Open health lab"}</strong>
      </a>
      <a class="module-card ready" href="/reading">
        <span class="module-status">Local</span>
        <h2>Reading Workspace</h2>
        <p>Metadata-only inventory for configured PDF, EPUB, MOBI, AZW, and AZW3 files on this Hub computer.</p>
        <strong>${Number(readingCounts.total || 0)} local books indexed</strong>
      </a>
      <a class="module-card ready" href="/miner">
        <span class="module-status">Read-only</span>
        <h2>Miner Console</h2>
        <p>Avalon scheduler state, F2Pool profitability, Powerwall policy context, and Nest AC readings without CLI noise.</p>
        <strong>${avalon?.configured ? `${formatMinerMode(minerMode)} | ${formatHashrate(minerHashrate)}` : "Connect Avalon folder"}</strong>
      </a>
    </section>
    <section class="hub-summary">
      <div><span>Daily minimum</span><strong>${dailyAnswered}/${dailyGoal}</strong></div>
      <div><span>Word Game time</span><strong>${formatDurationSeconds(dailySeconds)}</strong></div>
      <div><span>All activity today</span><strong>${activity}</strong></div>
      <div><span>Due today</span><strong>${stats?.daily?.due_today ?? 0}</strong></div>
      <div><span>Weak and leech</span><strong>${stats?.daily?.weak_words ?? 0}</strong></div>
      <a href="/stats">Open combined statistics</a>
    </section>
  `, true);
}

function renderModulePlaceholder(name, route, description = "The existing project will be audited for coverage and question quality before its engine and progress data are imported.") {
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Codex Study Hub</div>
      <h1>${escapeHtml(name)}</h1>
    </header>
    <section class="placeholder-panel">
      <h2>Integration reserved</h2>
      <p>This route is ready at <strong>${escapeHtml(route)}</strong>. ${escapeHtml(description)}</p>
      <a class="text-command" href="/">Return to Study Hub</a>
    </section>
  `);
}

async function renderGreHub() {
  const data = await api("/api/gre/overview");
  const sections = data.sections || [];
  const verbal = sections.find((item) => item.key === "gre_verbal") || {};
  const quant = sections.find((item) => item.key === "gre_quant") || {};
  const writing = sections.find((item) => item.key === "gre_writing") || {};
  shell(`
    <header class="module-heading">
      <div class="eyebrow">GRE Practice</div>
      <h1>GRE Practice</h1>
      <p>The application supports optional local GRE practice banks. Those banks are intentionally omitted from this public review snapshot.</p>
    </header>
    <section class="stats-overview" aria-label="GRE foundation progress">
      ${metricCard("Verbal bank", verbal.question_count || 0, `${verbal.diagnostics?.attempts || 0} attempts`)}
      ${metricCard("Verbal accuracy", `${verbal.diagnostics?.accuracy || 0}%`, `${verbal.diagnostics?.encountered || 0} encountered`)}
      ${metricCard("Quant bank", quant.question_count || 0, `${quant.diagnostics?.attempts || 0} attempts`)}
      ${metricCard("Quant accuracy", `${quant.diagnostics?.accuracy || 0}%`, `${quant.diagnostics?.encountered || 0} encountered`)}
    </section>
    <section class="afoqt-format-note">
      <div><div class="eyebrow">Public snapshot boundary</div><h2>Practice-bank content not included</h2></div>
      <p>The routes remain visible so reviewers can understand the application structure, but no proprietary question or prompt content is published here.</p>
      <a class="text-command" href="https://www.ets.org/gre/test-takers/general-test/prepare/content/verbal-reasoning.html" target="_blank" rel="noreferrer">Official ETS Verbal overview</a>
    </section>
    <section class="module-grid afoqt-topic-grid" aria-label="GRE sections">
      ${renderImportedSectionCard(verbal, "/gre/text-completion", "Context completion with conservative Word Game credit for the tested answer word.")}
      ${renderImportedSectionCard(quant, "/gre/quant", "Optional local arithmetic, algebra, geometry, and data-analysis practice.")}
      ${renderImportedSectionCard(writing, "/gre/writing", "Optional local writing prompts with a timer and browser-local drafts.")}
      <article class="module-card">
        <span class="module-status">Pending audit</span>
        <h2>Reading and Sentence Equivalence</h2>
        <p>No public question bank is bundled for these formats.</p>
        <strong>Awaiting defensible source material</strong>
      </article>
    </section>
  `, true);
}

async function renderCertificationsHub() {
  const data = await api("/api/certifications/overview");
  certificationOverviewCache = data;
  const sections = data.sections || [];
  const totalQuestions = sections.reduce((total, section) => total + Number(section.question_count || 0), 0);
  const totalAttempts = sections.reduce((total, section) => total + Number(section.diagnostics?.attempts || 0), 0);
  const totalReview = sections.reduce((total, section) => total + Number(section.diagnostics?.needs_review || section.diagnostics?.unresolved || 0), 0);
  const totalSeen = sections.reduce((total, section) => total + Number(section.diagnostics?.encountered || 0), 0);
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Imported Local Banks</div>
      <h1>Certification Practice</h1>
      <p>The application supports optional local certification banks without mixing those results into vocabulary or math accuracy. The banks are omitted from this public snapshot.</p>
    </header>
    <section class="stats-overview" aria-label="Certification progress">
      ${metricCard("Question banks", totalQuestions, `${sections.length} sections active`)}
      ${metricCard("Encountered", totalSeen, "unique questions")}
      ${metricCard("Attempts", totalAttempts, "saved answers")}
      ${metricCard("Needs review", totalReview, "latest result wrong")}
    </section>
    <section class="module-grid afoqt-topic-grid" aria-label="Certification sections">
      ${sections.map((section) => renderImportedSectionCard(section, section.route, section.warning)).join("")}
    </section>
    <p class="afoqt-practice-notice">No proprietary certification questions are included in this public review snapshot.</p>
  `, true);
}

async function loadRootPractice() {
  const data = await api("/api/roots/questions");
  rootQuestions = data.questions || [];
  rootProgress = data.progress || {};
  rootDiagnostics = data.diagnostics || {};
  rootSummary = data.summary || {};
  rootSelections = {
    study: data.study_question_ids || [],
    targeted: data.targeted_question_ids || [],
    meanings: data.meaning_question_ids || [],
    families: data.family_question_ids || [],
  };
}

async function renderRoots() {
  rootRun = null;
  await loadRootPractice();
  renderRootStart();
}

function renderRootStart() {
  const statuses = rootDiagnostics.statuses || {};
  const weakRoots = (rootDiagnostics.roots || []).filter((item) => item.status === "weak");
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Vocabulary Builder Roots</div>
      <h1>Vocabulary Roots</h1>
      <p>Practice curated root meanings and word families. Results are tracked as root activity only; they never change Word Game mastery, missed words, or review scheduling.</p>
    </header>
    <section class="stats-overview" aria-label="Vocabulary roots progress">
      ${metricCard("Curated roots", rootSummary.curated_root_groups || rootDiagnostics.root_count || 0, `Unit ${(rootSummary.units || []).join(", ") || "1"}`)}
      ${metricCard("Questions", rootSummary.question_count || rootQuestions.length, `${rootSummary.linked_words || 0} linked words`)}
      ${metricCard("Attempts", rootDiagnostics.attempts || 0, `${rootDiagnostics.accuracy || 0}% accuracy`)}
      ${metricCard("Weak roots", weakRoots.length, `${statuses.mastered || 0} mastered`)}
    </section>
    <section class="afoqt-format-note">
      <div><div class="eyebrow">Curation boundary</div><h2>Unit 1 active, remaining roots pending</h2></div>
      <p>${escapeHtml(rootSummary.practice_notice || "Root practice is separate from vocabulary mastery.")}</p>
    </section>
    <section class="afoqt-start-grid">
      <article>
        <div class="eyebrow">Mixed recall</div>
        <h2>Root study</h2>
        <p>Blend root meanings, meaning-to-root recall, word family recognition, and root identification.</p>
        <button onclick="startRootRun('study')">Start root study</button>
      </article>
      <article>
        <div class="eyebrow">Repair</div>
        <h2>Target weak roots</h2>
        <p>Prioritize roots with misses or shaky recent answers, then fill with unseen items.</p>
        <button onclick="startRootRun('targeted')">Work weak roots</button>
      </article>
      <article>
        <div class="eyebrow">Meanings</div>
        <h2>Root meanings</h2>
        <p>Focus on translating between a root label and its concise original meaning.</p>
        <button onclick="startRootRun('meanings')">Drill meanings</button>
      </article>
      <article>
        <div class="eyebrow">Families</div>
        <h2>Word families</h2>
        <p>Connect roots to taught headwords without activating or changing any vocabulary progress.</p>
        <button onclick="startRootRun('families')">Drill families</button>
      </article>
    </section>
    ${renderRootDiagnostics()}
    <a class="text-command" href="/">Back to Study Hub</a>
  `, true);
}

function renderRootDiagnostics() {
  const rows = rootDiagnostics.roots || [];
  if (!rows.length) return `<p class="afoqt-practice-notice">Root diagnostics will appear after the first run.</p>`;
  return `
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Root mastery</div><h2>Separate root progress</h2></div></div>
      <div class="afoqt-diagnostic-grid">
        ${rows.map((item) => `
          <article>
            <strong>${escapeHtml(item.root)} <span>${escapeHtml(item.meaning)}</span></strong>
            <span>${escapeHtml(rootStatusLabel(item.status))} | mastery ${Number(item.mastery || 0)} | ${Number(item.correct || 0)}/${Number(item.attempts || 0)} correct</span>
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function rootStatusLabel(status) {
  return {
    new: "New",
    learning: "Learning",
    review: "Review",
    weak: "Weak",
    mastered: "Mastered",
  }[status] || "Learning";
}

function rootModeLabel(mode) {
  return {
    study: "Root study",
    targeted: "Target weak roots",
    meanings: "Root meanings",
    families: "Word families",
  }[mode] || "Root study";
}

function rootQuestionTypeLabel(type) {
  return {
    root_to_meaning: "Root to meaning",
    meaning_to_root: "Meaning to root",
    identify_root: "Identify the root",
    word_family: "Word family",
  }[type] || String(type || "Root question").replaceAll("_", " ");
}

function startRootRun(mode) {
  const ids = rootSelections[mode] || rootSelections.study || [];
  const byId = new Map(rootQuestions.map((question) => [question.id, question]));
  let pool = ids.map((id) => byId.get(id)).filter(Boolean);
  if (!pool.length) pool = rootQuestions.slice(0, 12);
  rootRun = {
    mode,
    questions: pool.slice(0, 12),
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    locked: false,
    error: "",
    complete: false,
    questionStartedAt: performance.now(),
  };
  renderRootQuestion();
  scrollAfoqtToTop();
}

function renderRootQuestion() {
  const run = rootRun;
  if (!run || run.complete) return renderRootSummary();
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const previous = run.answers[run.answers.length - 1];
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">Vocabulary Builder Roots</div>
      <h1>${escapeHtml(rootModeLabel(run.mode))}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current root run">
      ${metricCard("Question", `${run.index + 1}/${run.questions.length}`, "tap an answer to advance")}
      ${metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${metricCard("Session streak", run.streak, "consecutive correct")}
      ${metricCard("Root", question.root, `Unit ${question.unit}`)}
    </section>
    <section class="afoqt-layout">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head"><span>${escapeHtml(question.origin)}</span><strong>${escapeHtml(rootQuestionTypeLabel(question.question_type))}</strong></div>
        <h2 class="afoqt-prompt">${escapeHtml(question.prompt)}</h2>
        <div class="afoqt-choices" aria-label="Answer choices">
          ${question.choices.map((choice) => `
            <button onclick="submitRootChoice('${choice.label}')" ${run.locked ? "disabled" : ""}>
              <span>${escapeHtml(choice.label)}</span><strong>${escapeHtml(choice.text)}</strong>
            </button>
          `).join("")}
        </div>
        ${run.locked ? `<div class="afoqt-feedback">Checking answer...</div>` : ""}
        ${run.error ? `<div class="afoqt-feedback bad"><strong>${escapeHtml(run.error)}</strong></div>` : ""}
        ${previous ? renderRootResponse(previous, "Previous response") : ""}
      </article>
      <aside class="afoqt-side-panel">
        <h2>Root retrieval</h2>
        <p>These answers update only root activity. Linked words are shown for navigation and diagnosis without changing vocabulary mastery.</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${run.questions.map((item, index) => rootRunDot(item, index)).join("")}
        </div>
        <button class="secondary" onclick="finishRootRun()">End and review</button>
        <a class="text-command" href="/roots">Leave this run</a>
      </aside>
    </section>
  `, true);
}

async function submitRootChoice(choice) {
  const run = rootRun;
  if (!run || run.complete || run.locked) return;
  const question = run.questions[run.index];
  const responseSeconds = Math.max(0, (performance.now() - run.questionStartedAt) / 1000);
  run.locked = true;
  run.error = "";
  renderRootQuestion();
  try {
    const result = await api("/api/roots/answer", {
      question_id: question.id,
      answer: choice,
      mode: run.mode,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The answer could not be checked.");
    if (rootRun !== run || run.complete) return;
    rootProgress[question.id] = result.item_progress || rootProgress[question.id] || {};
    rootDiagnostics = result.diagnostics || rootDiagnostics;
    const answer = {
      question_id: question.id,
      prompt: question.prompt,
      question_type: question.question_type,
      root: question.root,
      unit: question.unit,
      choices: question.choices,
      correct: Boolean(result.correct),
      response_seconds: responseSeconds,
      ...result,
    };
    run.answers.push(answer);
    if (result.correct) {
      run.correct += 1;
      run.streak += 1;
    } else {
      run.streak = 0;
    }
    run.index += 1;
    run.locked = false;
    if (run.index >= run.questions.length) finishRootRun();
    else {
      run.questionStartedAt = performance.now();
      renderRootQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (rootRun !== run || run.complete) return;
    run.locked = false;
    run.error = error.message || "The answer could not be checked.";
    renderRootQuestion();
  }
}

function renderRootResponse(answer, label) {
  const headline = answer.correct
    ? `Correct: ${answer.root} means ${answer.meaning}`
    : `Wrong. ${answer.root} means ${answer.meaning}`;
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)}</div>
      <strong>${escapeHtml(headline)}</strong>
      ${answer.correct ? "" : `<p><strong>You chose:</strong> ${escapeHtml(answer.selected_answer)}</p>`}
      <p><strong>Answer:</strong> ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</p>
      <p><strong>Memory aid:</strong> ${escapeHtml(answer.memory_aid)}</p>
      <p><strong>Linked words:</strong> ${escapeHtml((answer.linked_words || []).join(", "))}</p>
      <p><strong>Progress impact:</strong> root activity only; no Word Game mastery change.</p>
    </div>
  `;
}

function rootRunDot(question, index) {
  const answer = rootRun.answers.find((item) => item.question_id === question.id);
  const state = answer ? (answer.correct ? "correct" : "wrong") : index === rootRun.index ? "current" : "";
  return `<span class="${state}" title="Question ${index + 1}">${index + 1}</span>`;
}

function finishRootRun() {
  if (!rootRun) return renderRootStart();
  rootRun.complete = true;
  renderRootSummary();
}

function renderRootSummary() {
  const run = rootRun;
  if (!run) return renderRootStart();
  const answered = run.answers.length;
  const missed = run.answers.filter((answer) => !answer.correct);
  const correct = run.answers.filter((answer) => answer.correct);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Vocabulary Builder Roots</div>
      <h1>Run complete</h1>
      <p>${escapeHtml(rootModeLabel(run.mode))}</p>
    </header>
    <section class="stats-overview">
      ${metricCard("Correct", run.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "root retrieval")}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Root module", "Separate", "no progress.json writes")}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderRootResponse(last, "Last response")}</section>` : ""}
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">After-action review</div><h2>${missed.length ? "Missed root questions" : "No missed roots"}</h2></div></div>
      ${missed.length ? missed.map((answer) => renderRootResponse(answer, "Missed root")).join("") : `<p class="afoqt-practice-notice">Every submitted root question was correct.</p>`}
    </section>
    ${correct.length ? `
      <section class="afoqt-review">
        <div class="section-heading"><div><div class="eyebrow">Reinforcement</div><h2>Correct root questions</h2></div></div>
        ${correct.map((answer) => renderRootResponse(answer, "Correct root")).join("")}
      </section>
    ` : ""}
    <div class="afoqt-summary-actions">
      <button onclick="startRootRun('${escapeHtml(run.mode)}')">Run this mode again</button>
      <button class="secondary" onclick="renderRoots()">Roots menu</button>
    </div>
  `, true);
}

function renderImportedSectionCard(section, href, description) {
  if (section.available === false) {
    return `
      <article class="module-card">
        <span class="module-status">Not included</span>
        <h2>${escapeHtml(section.label || "Practice section")}</h2>
        <p>${escapeHtml(section.unavailable_reason || "Optional local content is not included in this public snapshot.")}</p>
        <strong>Route preserved for compatibility</strong>
      </article>
    `;
  }
  const diagnostic = section.diagnostics || {};
  const needsReview = Number(diagnostic.needs_review ?? diagnostic.unresolved ?? 0);
  const progressText = section.key === "gre_writing"
    ? "Draft locally, no automatic score"
    : `${diagnostic.attempts || 0} attempts | ${diagnostic.accuracy || 0}% accuracy${needsReview ? ` | ${needsReview} review` : ""}`;
  return `
    <a class="module-card ready" href="${escapeHtml(href || "#")}">
      <span class="module-status">${section.question_count || 0} ${section.key === "gre_writing" ? "prompts" : "questions"}</span>
      <h2>${escapeHtml(section.label || "Practice section")}</h2>
      <p>${escapeHtml(description || section.warning || "")}</p>
      <strong>${escapeHtml(progressText)}</strong>
    </a>
  `;
}

async function renderImportedPractice(routeConfig) {
  cleanupImportedPracticeTimer();
  importedPracticeRun = null;
  routeConfig.path = routeConfig.path || currentPath();
  importedPracticeData = await api(routeConfig.endpoint);
  importedPracticeData.routeConfig = routeConfig;
  renderImportedPracticeStart();
}

async function resolveImportedPracticeRoute(path) {
  if (importedPracticeRoutes[path]) {
    return {...importedPracticeRoutes[path], path};
  }
  if (!path.startsWith("/certifications/")) return null;
  const overview = certificationOverviewCache || await api("/api/certifications/overview");
  certificationOverviewCache = overview;
  const section = (overview.sections || []).find((item) => item.route === path);
  if (!section?.endpoint) return null;
  return {
    sectionKey: section.key,
    endpoint: section.endpoint,
    backPath: "/certifications",
    eyebrow: "Certification Practice",
    path,
  };
}

async function refreshImportedPracticeData() {
  const routeConfig = importedPracticeData?.routeConfig;
  if (!routeConfig) return false;
  const refreshed = await api(routeConfig.endpoint);
  refreshed.routeConfig = routeConfig;
  importedPracticeData = refreshed;
  return true;
}

async function runAnotherImportedPracticeSet(mode) {
  if (await refreshImportedPracticeData()) startImportedPracticeRun(mode);
}

async function returnToImportedPracticeMenu() {
  cleanupImportedPracticeTimer();
  await refreshImportedPracticeData();
  importedPracticeRun = null;
  cleanupImportedPracticeTimer();
  renderImportedPracticeStart();
}

function isGreImportedPractice() {
  return importedPracticeData?.module === "gre";
}

function isCertificationImportedPractice() {
  return importedPracticeData?.module === "certifications";
}

function importedPracticeModeLabel(mode) {
  return {
    foundation: "Foundation",
    study: "Full bank",
    weak: "Repair",
    timed: "Timed",
    review: "Miss review",
  }[mode] || "Practice";
}

function importedPracticeTimeLimitSeconds(mode) {
  if (mode !== "timed") return 0;
  const minutes = Number(importedPracticeData?.section_format?.timed_minutes || 0);
  return minutes > 0 ? Math.round(minutes * 60) : 0;
}

function importedPracticeRemainingSeconds(run = importedPracticeRun) {
  if (!run?.endsAt) return 0;
  return Math.max(0, Math.ceil((run.endsAt - performance.now()) / 1000));
}

function cleanupImportedPracticeTimer() {
  if (importedPracticeTimerId) {
    window.clearInterval(importedPracticeTimerId);
    importedPracticeTimerId = null;
  }
}

function startImportedPracticeTimer() {
  cleanupImportedPracticeTimer();
  if (!importedPracticeRun?.endsAt) return;
  importedPracticeTimerId = window.setInterval(() => {
    if (!importedPracticeRun?.endsAt) {
      cleanupImportedPracticeTimer();
      return;
    }
    const remaining = importedPracticeRemainingSeconds();
    const timer = document.querySelector("#imported-practice-timer");
    if (timer) timer.textContent = formatAfoqtTime(remaining);
    if (remaining <= 0) {
      importedPracticeRun.timedOut = true;
      finishImportedPracticeRun();
    }
  }, 250);
}

function readGreSavedAnswers() {
  try {
    const parsed = JSON.parse(localStorage.getItem(GRE_SAVED_ANSWERS_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch (_error) {
    return [];
  }
}

function writeGreSavedAnswers(cards) {
  localStorage.setItem(GRE_SAVED_ANSWERS_KEY, JSON.stringify(cards.slice(0, GRE_SAVED_ANSWERS_LIMIT)));
}

function greSavedAnswersForCurrentSection(wrongOnly = false) {
  const sectionKey = importedPracticeData?.key || "";
  return readGreSavedAnswers().filter((card) =>
    card.section_key === sectionKey && (!wrongOnly || !card.correct)
  );
}

function saveGrePracticeAnswer(answer) {
  if (!isGreImportedPractice() || !answer?.question_id) return;
  let cloned = {};
  try {
    cloned = JSON.parse(JSON.stringify(answer));
  } catch (_error) {
    cloned = {};
  }
  const saved = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    saved_at: new Date().toISOString(),
    section_key: importedPracticeData.key,
    section_label: importedPracticeData.label,
    mode: answer.mode || importedPracticeRun?.mode || "study",
    mode_label: importedPracticeModeLabel(answer.mode || importedPracticeRun?.mode),
    correct: Boolean(answer.correct),
    question_id: answer.question_id,
    prompt: answer.prompt || "",
    answer: cloned,
  };
  const cards = readGreSavedAnswers().filter((card) =>
    !(card.section_key === saved.section_key && card.question_id === saved.question_id && card.mode === saved.mode)
  );
  writeGreSavedAnswers([saved, ...cards]);
}

function clearGreSavedAnswersForCurrentSection() {
  const sectionKey = importedPracticeData?.key || "";
  if (!sectionKey || !window.confirm("Clear saved GRE answer cards for this section in this browser?")) return;
  writeGreSavedAnswers(readGreSavedAnswers().filter((card) => card.section_key !== sectionKey));
  renderImportedPracticeStart();
}

function renderImportedPracticeStart() {
  const data = importedPracticeData;
  const diagnostic = data?.diagnostics || {};
  if (!data) return;
  if (data.available === false) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">${escapeHtml(data.routeConfig.eyebrow)}</div>
        <h1>${escapeHtml(data.label)}</h1>
        <p>${escapeHtml(data.unavailable_reason || data.warning)}</p>
      </header>
      <section class="afoqt-format-note">
        <div><div class="eyebrow">Public snapshot</div><h2>Optional practice bank not included</h2></div>
        <p>The route and API contract remain available, but the local question content was deliberately excluded from this review copy.</p>
      </section>
      <a class="text-command" href="${escapeHtml(data.routeConfig.backPath)}">Back</a>
    `, true);
    return;
  }
  const greSection = isGreImportedPractice();
  const certSection = isCertificationImportedPractice();
  const sectionFormat = data.section_format || {};
  const studyCount = Number(sectionFormat.study_question_count || data.study_question_ids?.length || 20);
  const repairCount = Number(sectionFormat.repair_question_count || data.weak_question_ids?.length || 20);
  const foundationCount = Number(sectionFormat.foundation_question_count || data.foundation_question_ids?.length || 20);
  const timedCount = Number(data.timed_question_ids?.length || sectionFormat.timed_question_count || 0);
  const reviewCount = Number(data.review_question_ids?.length || 0);
  const timedLabel = sectionFormat.timed_label || "Timed source set";
  const savedCards = greSection ? greSavedAnswersForCurrentSection(false) : [];
  const missedSavedCards = greSection ? greSavedAnswersForCurrentSection(true) : [];
  const reviewCards = certSection ? (data.review_cards || []) : [];
  const unresolvedReviewCards = reviewCards.filter((card) => !card.last_correct);
  shell(`
    <header class="module-heading">
      <div class="eyebrow">${escapeHtml(data.routeConfig.eyebrow)}</div>
      <h1>${escapeHtml(data.label)}</h1>
      <p>${escapeHtml(data.warning)}</p>
    </header>
    <section class="stats-overview" aria-label="Section progress">
      ${metricCard("Question bank", data.question_count || 0, "structurally valid unique prompts")}
      ${metricCard("Encountered", diagnostic.encountered || 0, "questions attempted")}
      ${metricCard("Attempts", diagnostic.attempts || 0, "including retries")}
      ${metricCard("Accuracy", `${diagnostic.accuracy || 0}%`, `${diagnostic.correct || 0}/${diagnostic.attempts || 0} correct`)}
      ${greSection ? metricCard("Unresolved misses", diagnostic.unresolved || diagnostic.needs_review || 0, "latest result still wrong") : ""}
      ${greSection ? metricCard("Saved cards", savedCards.length, `${missedSavedCards.length} misses in this browser`) : ""}
      ${certSection ? metricCard("Needs review", diagnostic.needs_review || diagnostic.unresolved || 0, `${diagnostic.ever_missed || reviewCards.length} ever missed`) : ""}
      ${certSection ? metricCard("Unseen", diagnostic.unseen || 0, "not attempted yet") : ""}
    </section>
    <section class="afoqt-start-grid">
      ${data.foundation_count ? `
      <article>
        <div class="eyebrow">Foundation</div>
        <h2>${foundationCount}-question screened core</h2>
        <p>Uses only the original 50-item foundation subset.</p>
        <button onclick="startImportedPracticeRun('foundation')">Start foundation run</button>
      </article>` : ""}
      <article>
        <div class="eyebrow">Full bank</div>
        <h2>${studyCount}-question source run</h2>
        <p>Prioritizes unseen questions, then previous misses, with immediate feedback.</p>
        <button onclick="startImportedPracticeRun('study')">Start study run</button>
      </article>
      <article>
        <div class="eyebrow">Repair</div>
        <h2>${repairCount} weak or unseen questions</h2>
        <p>Starts with prior misses before introducing untouched questions.</p>
        <button onclick="startImportedPracticeRun('weak')">Target weak questions</button>
      </article>
      ${timedCount ? `
      <article>
        <div class="eyebrow">Timed</div>
        <h2>${escapeHtml(timedLabel)}</h2>
        <p>Runs checked source-bank questions without explanations until the after-action review.</p>
        <button onclick="startImportedPracticeRun('timed')" ${timedCount ? "" : "disabled"}>Start timed run</button>
      </article>
      <article>
        <div class="eyebrow">Wrong-answer review</div>
        <h2>${reviewCount} unresolved misses</h2>
        <p>Uses only questions whose latest checked result is still wrong.</p>
        <button onclick="startImportedPracticeRun('review')" ${reviewCount ? "" : "disabled"}>Review misses</button>
      </article>` : ""}
      ${greSection ? `
      <article>
        <div class="eyebrow">Saved answers</div>
        <h2>${savedCards.length} browser-local cards</h2>
        <p>Reopen saved explanations from this browser without changing diagnostics.</p>
        <button onclick="renderGreSavedAnswerCards(true)" ${missedSavedCards.length ? "" : "disabled"}>Open saved misses</button>
        <button class="secondary" onclick="renderGreSavedAnswerCards(false)" ${savedCards.length ? "" : "disabled"}>Open saved cards</button>
      </article>` : ""}
      ${certSection ? `
      <article>
        <div class="eyebrow">Review cards</div>
        <h2>Saved answer cards</h2>
        <p>${reviewCards.length ? `${reviewCards.length} saved missed answer${reviewCards.length === 1 ? "" : "s"} from this section; ${unresolvedReviewCards.length} still need review.` : "No saved missed answers yet."}</p>
        <button onclick="renderCertificationReviewCards(false)" ${reviewCards.length ? "" : "disabled"}>Open review cards</button>
      </article>` : ""}
    </section>
    <p class="afoqt-practice-notice">${escapeHtml(data.warning)}</p>
    <a class="text-command" href="${escapeHtml(data.routeConfig.backPath)}">Back</a>
  `, true);
}

function startImportedPracticeRun(mode) {
  const ids = mode === "weak"
    ? importedPracticeData.weak_question_ids || []
    : mode === "foundation"
      ? importedPracticeData.foundation_question_ids || []
      : mode === "timed"
        ? importedPracticeData.timed_question_ids?.length
          ? importedPracticeData.timed_question_ids
          : importedPracticeData.study_question_ids || []
        : mode === "review"
          ? importedPracticeData.review_question_ids || []
          : importedPracticeData.study_question_ids || [];
  const lookup = new Map((importedPracticeData.questions || []).map((question) => [question.id, question]));
  const questions = ids.map((id) => lookup.get(id)).filter(Boolean);
  if (!questions.length) {
    window.alert(mode === "review" ? "No unresolved misses are ready for review." : "No questions are available for this run.");
    return;
  }
  cleanupImportedPracticeTimer();
  const now = performance.now();
  const timeLimitSeconds = importedPracticeTimeLimitSeconds(mode);
  importedPracticeRun = {
    mode,
    questions,
    index: 0,
    correct: 0,
    answers: [],
    selected: new Set(),
    locked: false,
    startedAt: now,
    runStartedAt: now,
    timeLimitSeconds,
    endsAt: timeLimitSeconds ? now + timeLimitSeconds * 1000 : 0,
    timedOut: false,
  };
  renderImportedPracticeQuestion();
  startImportedPracticeTimer();
  window.scrollTo({top: 0, behavior: "smooth"});
}

function renderImportedPracticeQuestion() {
  const run = importedPracticeRun;
  if (!run || run.index >= run.questions.length) {
    renderImportedPracticeSummary();
    return;
  }
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const multiple = question.selection_type === "multiple";
  const timed = run.mode === "timed";
  const remaining = importedPracticeRemainingSeconds(run);
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">${escapeHtml(importedPracticeData.routeConfig.eyebrow)}</div>
      <h1>${escapeHtml(importedPracticeData.label)}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current run">
      ${metricCard("Question", `${run.index + 1}/${run.questions.length}`, multiple ? "select every correct choice" : "select one answer")}
      ${timed ? metricCard("Answered", `${answered}/${run.questions.length}`, "feedback at review") : metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${timed
        ? `<article class="metric-card"><span>Time</span><strong id="imported-practice-timer">${formatAfoqtTime(remaining)}</strong><small>${escapeHtml(importedPracticeData.section_format?.timed_label || "timed source set")}</small></article>`
        : metricCard("Mode", importedPracticeModeLabel(run.mode), "untimed")}
      ${metricCard("Vocabulary links", question.linked_vocab_words?.length || 0, "eligible deck terms")}
    </section>
    <section class="afoqt-layout">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head"><span>${multiple ? "Multiple answer" : "Single answer"}</span><strong>${escapeHtml(question.question_type.replaceAll("_", " "))}</strong></div>
        <h2 class="afoqt-prompt">${escapeHtml(question.prompt)}</h2>
        <div class="afoqt-choices" aria-label="Answer choices">
          ${question.choices.map((choice) => `
            <button class="${run.selected.has(choice.label) ? "selected" : ""}" onclick="chooseImportedPracticeAnswer('${choice.label}')" ${run.locked ? "disabled" : ""}>
              <span>${choice.label}</span><strong>${escapeHtml(choice.text)}</strong>
            </button>
          `).join("")}
        </div>
        ${multiple ? `<button class="imported-submit" onclick="submitImportedPracticeAnswer()" ${!run.selected.size || run.locked ? "disabled" : ""}>Submit selected answers</button>` : ""}
        ${run.locked ? `<div class="afoqt-feedback">Checking answer...</div>` : ""}
        ${timed ? "" : renderImportedPreviousResponse()}
      </article>
      <aside class="afoqt-side-panel">
        <h2>${timed ? "Timed source set" : multiple ? "Multiple-answer method" : "Question method"}</h2>
        <p>${timed ? "Answer keys and explanations appear in the after-action review." : multiple ? "Select every defensible choice, then submit once. Partial selections count as incorrect." : "Choose the best answer. The next question appears immediately and keeps this explanation below it."}</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${run.questions.map((_item, index) => `<span class="${index < answered ? (timed ? "answered" : run.answers[index].correct ? "correct" : "wrong") : index === run.index ? "current" : ""}"></span>`).join("")}
        </div>
        <button class="secondary" onclick="finishImportedPracticeRun()">End and review</button>
        <a class="text-command" href="${escapeHtml(importedPracticeData.routeConfig.backPath)}">Leave this run</a>
      </aside>
    </section>
  `, true);
}

function greWritingStorageKey(kind, promptId) {
  return `codexGreWriting:${kind}:${promptId}`;
}

async function renderGreWriting() {
  cleanupGreWritingTimer();
  greWritingData = await api("/api/gre/writing/prompts");
  greWritingIndex = Math.min(greWritingIndex, Math.max(0, greWritingData.prompts.length - 1));
  renderGreWritingPrompt();
}

function renderGreWritingPrompt() {
  const prompts = greWritingData?.prompts || [];
  const prompt = prompts[greWritingIndex];
  if (!prompt) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">GRE Analytical Writing</div>
        <h1>Analyze an Issue</h1>
        <p>${escapeHtml(greWritingData?.unavailable_reason || "Optional local prompts are not included in this public snapshot.")}</p>
      </header>
      <section class="afoqt-format-note">
        <div><div class="eyebrow">Public snapshot</div><h2>Prompt bank not included</h2></div>
        <p>The timer and drafting workflow remain in the code, but no proprietary prompts are published.</p>
      </section>
      <a class="text-command" href="/gre">Back to GRE</a>
    `, true);
    return;
  }
  const draft = localStorage.getItem(greWritingStorageKey("draft", prompt.id)) || "";
  const complete = localStorage.getItem(greWritingStorageKey("complete", prompt.id)) === "1";
  greWritingSeconds = 1800;
  shell(`
    <header class="module-heading">
      <div class="eyebrow">GRE Analytical Writing</div>
      <h1>Analyze an Issue</h1>
      <p>${escapeHtml(greWritingData.warning)}</p>
    </header>
    <section class="stats-overview">
      ${metricCard("Prompt", `${greWritingIndex + 1}/${prompts.length}`, complete ? "marked complete" : "not completed")}
      ${metricCard("Timer", "30:00", "optional practice clock")}
      ${metricCard("Draft", draft.length, "browser-local characters")}
      ${metricCard("Scoring", "Manual", "not mixed into GRE accuracy")}
    </section>
    <section class="gre-writing-layout">
      <article class="gre-writing-panel">
        <div class="eyebrow">Issue prompt</div>
        <h2>${escapeHtml(prompt.prompt.replace(/^Analytical Writing[^:]*Prompt:\s*/i, ""))}</h2>
        <textarea id="gre-writing-draft" oninput="saveGreWritingDraft(this.value)" placeholder="Build your thesis, examples, counterargument, and conclusion here.">${escapeHtml(draft)}</textarea>
        <div class="gre-writing-actions">
          <button id="gre-writing-timer-button" onclick="startGreWritingTimer()">Start 30-minute timer</button>
          <button class="secondary" onclick="markGreWritingComplete()">${complete ? "Completed" : "Mark practice complete"}</button>
        </div>
      </article>
      <aside class="afoqt-side-panel">
        <h2 id="gre-writing-clock">30:00</h2>
        <p>${escapeHtml(prompt.guidance)}</p>
        <button class="secondary" onclick="changeGreWritingPrompt(-1)" ${greWritingIndex === 0 ? "disabled" : ""}>Previous prompt</button>
        <button onclick="changeGreWritingPrompt(1)" ${greWritingIndex >= prompts.length - 1 ? "disabled" : ""}>Next prompt</button>
        <a class="text-command" href="/gre">Back to GRE</a>
      </aside>
    </section>
  `, true);
}

function saveGreWritingDraft(value) {
  const prompt = greWritingData?.prompts?.[greWritingIndex];
  if (prompt) localStorage.setItem(greWritingStorageKey("draft", prompt.id), value);
}

function startGreWritingTimer() {
  if (greWritingTimerId) return;
  const button = document.querySelector("#gre-writing-timer-button");
  if (button) button.disabled = true;
  greWritingTimerId = window.setInterval(() => {
    greWritingSeconds = Math.max(0, greWritingSeconds - 1);
    const clock = document.querySelector("#gre-writing-clock");
    if (clock) clock.textContent = `${String(Math.floor(greWritingSeconds / 60)).padStart(2, "0")}:${String(greWritingSeconds % 60).padStart(2, "0")}`;
    if (!greWritingSeconds) cleanupGreWritingTimer();
  }, 1000);
}

function cleanupGreWritingTimer() {
  if (greWritingTimerId) window.clearInterval(greWritingTimerId);
  greWritingTimerId = null;
}

function markGreWritingComplete() {
  const prompt = greWritingData?.prompts?.[greWritingIndex];
  if (!prompt) return;
  localStorage.setItem(greWritingStorageKey("complete", prompt.id), "1");
  cleanupGreWritingTimer();
  renderGreWritingPrompt();
}

function changeGreWritingPrompt(delta) {
  const next = greWritingIndex + delta;
  if (next < 0 || next >= (greWritingData?.prompts?.length || 0)) return;
  cleanupGreWritingTimer();
  greWritingIndex = next;
  renderGreWritingPrompt();
}

function chooseImportedPracticeAnswer(label) {
  const run = importedPracticeRun;
  if (!run || run.locked) return;
  const question = run.questions[run.index];
  if (question.selection_type === "single") {
    run.selected = new Set([label]);
    submitImportedPracticeAnswer();
    return;
  }
  if (run.selected.has(label)) run.selected.delete(label);
  else run.selected.add(label);
  renderImportedPracticeQuestion();
}

async function submitImportedPracticeAnswer() {
  const run = importedPracticeRun;
  if (!run || run.locked || !run.selected.size) return;
  if (run.mode === "timed" && importedPracticeRemainingSeconds(run) <= 0) {
    run.timedOut = true;
    finishImportedPracticeRun();
    return;
  }
  const question = run.questions[run.index];
  const selected = [...run.selected].sort();
  const responseSeconds = Math.max(0, (performance.now() - run.startedAt) / 1000);
  run.locked = true;
  renderImportedPracticeQuestion();
  try {
    const result = await api("/api/imported-practice/answer", {
      section_key: importedPracticeData.key,
      question_id: question.id,
      answers: selected,
      mode: run.mode,
      response_seconds: responseSeconds,
    });
    if (result.ok === false) throw new Error(result.message || "The answer could not be checked.");
    const selectedLookup = new Map(question.choices.map((choice) => [choice.label, choice.text]));
    const answer = {
      question_id: question.id,
      question_type: question.question_type,
      mode: run.mode,
      prompt: question.prompt,
      selected_answers: selected,
      selected_text: selected.map((label) => selectedLookup.get(label)).join("; "),
      response_seconds: responseSeconds,
      ...result,
    };
    run.answers.push(answer);
    saveGrePracticeAnswer(answer);
    if (result.correct) run.correct += 1;
    run.index += 1;
    run.selected = new Set();
    run.locked = false;
    run.startedAt = performance.now();
    importedPracticeData.diagnostics = result.diagnostics || importedPracticeData.diagnostics;
    renderImportedPracticeQuestion();
    window.scrollTo({top: 0, behavior: "smooth"});
  } catch (error) {
    run.locked = false;
    renderImportedPracticeQuestion();
    window.alert(error.message);
  }
}

function renderImportedPreviousResponse() {
  const answers = importedPracticeRun?.answers || [];
  const answer = answers[answers.length - 1];
  if (!answer) return "";
  return renderImportedAnswerFeedback(answer, "Previous response");
}

function renderImportedAnswerFeedback(answer, label = "Response") {
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)}</div>
      <strong>${answer.correct ? "Correct" : "Wrong"}. Q: ${escapeHtml(answer.prompt)}</strong>
      <p>You chose: ${escapeHtml(answer.selected_answers.join(", "))}. ${escapeHtml(answer.selected_text)}</p>
      ${answer.correct ? "" : `<p><strong>Correct answer: ${escapeHtml(answer.correct_answers.join(", "))}. ${escapeHtml(answer.correct_answer_text)}</strong></p>`}
      <p>${escapeHtml(answer.explanation)}</p>
      ${renderAfoqtVocabCredit(answer.vocab_credit || [])}
    </div>
  `;
}

function renderImportedAnswerCard(answer, label = "Review card") {
  const correct = Boolean(answer.correct ?? answer.last_correct);
  const selectedAnswers = answer.selected_answers || [];
  const selectedText = answer.selected_text || answer.selected_answer_text || "";
  const responseSeconds = Number(answer.response_seconds ?? answer.last_response_seconds ?? 0);
  return `
    <article>
      <div class="afoqt-feedback ${correct ? "good" : "bad"}">
        <div class="eyebrow">${escapeHtml(label)}</div>
        <strong>${correct ? "Correct" : "Missed"}. Q: ${escapeHtml(answer.prompt || "")}</strong>
        <p>You chose: ${escapeHtml(selectedAnswers.join(", "))}. ${escapeHtml(selectedText)}</p>
        ${correct ? "" : `<p><strong>Correct answer: ${escapeHtml((answer.correct_answers || []).join(", "))}. ${escapeHtml(answer.correct_answer_text || "")}</strong></p>`}
        <p>${escapeHtml(answer.explanation || "")}</p>
        ${responseSeconds ? `<p><strong>Response time:</strong> ${Math.round(responseSeconds * 10) / 10}s</p>` : ""}
        ${renderAfoqtVocabCredit(answer.vocab_credit || [])}
      </div>
    </article>
  `;
}

function renderGreSavedAnswerCards(wrongOnly = true) {
  if (!isGreImportedPractice()) return;
  cleanupImportedPracticeTimer();
  const cards = greSavedAnswersForCurrentSection(wrongOnly).slice(0, 80);
  const allCards = greSavedAnswersForCurrentSection(false);
  const missedCards = greSavedAnswersForCurrentSection(true);
  shell(`
    <header class="module-heading">
      <div class="eyebrow">${escapeHtml(importedPracticeData.routeConfig.eyebrow)}</div>
      <h1>${wrongOnly ? "Saved GRE misses" : "Saved GRE answers"}</h1>
      <p>Browser-local cards from checked GRE answers in this section. They do not change shared diagnostics.</p>
    </header>
    <section class="stats-overview" aria-label="Saved GRE answer cards">
      ${metricCard("Cards shown", cards.length, wrongOnly ? "wrong answers only" : "all saved answers")}
      ${metricCard("Saved misses", missedCards.length, "this browser")}
      ${metricCard("Saved correct", allCards.length - missedCards.length, "this browser")}
      ${metricCard("Storage", "Local", "no database writes")}
    </section>
    <section class="afoqt-review">
      <div class="section-heading">
        <div><div class="eyebrow">Review cards</div><h2>${wrongOnly ? "Missed items" : "Saved answers"}</h2></div>
      </div>
      ${cards.length
        ? cards.map((card) => renderImportedAnswerCard(card.answer || {}, `${card.mode_label || importedPracticeModeLabel(card.mode)} | ${card.saved_at ? new Date(card.saved_at).toLocaleString() : "saved"}`)).join("")
        : `<p class="afoqt-practice-notice">No ${wrongOnly ? "saved misses" : "saved answers"} for this GRE section yet.</p>`}
    </section>
    <div class="afoqt-summary-actions">
      <button onclick="renderGreSavedAnswerCards(${wrongOnly ? "false" : "true"})" ${allCards.length ? "" : "disabled"}>${wrongOnly ? "Show all saved answers" : "Show misses only"}</button>
      <button class="secondary" onclick="downloadGreSavedAnswerCards(${wrongOnly ? "true" : "false"})" ${cards.length ? "" : "disabled"}>Download cards</button>
      <button class="secondary" onclick="clearGreSavedAnswersForCurrentSection()" ${allCards.length ? "" : "disabled"}>Clear section cards</button>
      <button class="secondary" onclick="returnToImportedPracticeMenu()">Section menu</button>
    </div>
  `, true);
  window.scrollTo({top: 0, behavior: "smooth"});
}

function downloadGreSavedAnswerCards(wrongOnly = true) {
  const cards = greSavedAnswersForCurrentSection(wrongOnly);
  const lines = [
    `# ${importedPracticeData?.label || "GRE Practice"} Saved Cards`,
    "",
    `Scope: ${wrongOnly ? "Saved misses" : "All saved answers"}`,
    `Cards: ${cards.length}`,
    "",
  ];
  cards.forEach((card, index) => {
    const answer = card.answer || {};
    lines.push(`## ${index + 1}. ${answer.correct ? "Correct" : "Missed"} | ${card.mode_label || importedPracticeModeLabel(card.mode)}`);
    lines.push("");
    lines.push(answer.prompt || "");
    lines.push("");
    lines.push(`Selected: ${(answer.selected_answers || []).join(", ")} ${answer.selected_text || ""}`.trim());
    lines.push(`Correct: ${(answer.correct_answers || []).join(", ")} ${answer.correct_answer_text || ""}`.trim());
    if (answer.explanation) {
      lines.push("");
      lines.push(answer.explanation);
    }
    lines.push("");
  });
  const blob = new Blob([lines.join("\n")], {type: "text/markdown;charset=utf-8"});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `gre-saved-cards-${importedPracticeData?.key || "section"}-${new Date().toISOString().slice(0, 10)}.md`;
  link.click();
  URL.revokeObjectURL(link.href);
}

function buildImportedPracticeReviewMarkdown(title, answers, extraLines = []) {
  const lines = [
    `# ${title}`,
    "",
    ...extraLines,
    ...(extraLines.length ? [""] : []),
    "## Answer Cards",
  ];
  for (const [index, answer] of answers.entries()) {
    lines.push(
      "",
      `### ${index + 1}. ${answer.correct ? "Correct" : "Missed"}: ${answer.prompt || ""}`,
      `- Mode: ${answer.mode || answer.last_mode || "study"}`,
      `- Question type: ${String(answer.question_type || "").replaceAll("_", " ")}`,
      `- I chose: ${(answer.selected_answers || []).join(", ")}. ${answer.selected_text || answer.selected_answer_text || ""}`,
      `- Correct: ${(answer.correct_answers || []).join(", ")}. ${answer.correct_answer_text || ""}`,
      `- Response time: ${Math.round(Number(answer.response_seconds ?? answer.last_response_seconds ?? 0))}s`,
      `- Explanation: ${answer.explanation || ""}`,
    );
  }
  lines.push("", "## Tutoring Request", "", "Explain the misses, identify repeated reasoning patterns, and give me a short follow-up drill.");
  return lines.join("\n");
}

function downloadImportedPracticeReview(markdown, name = "certification-practice-review") {
  const blob = new Blob([markdown], {type: "text/markdown;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${name}-${new Date().toISOString().slice(0, 10)}.md`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportImportedPracticeRunReview() {
  const run = importedPracticeRun;
  if (!run) return;
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const markdown = buildImportedPracticeReviewMarkdown(
    `${importedPracticeData.label} After-Action Review`,
    run.answers,
    [
      `- Mode: ${importedPracticeModeLabel(run.mode)}`,
      `- Score: ${run.correct}/${answered} (${accuracy}%)`,
      `- Missed: ${run.answers.filter((answer) => !answer.correct).length}`,
      `- Unanswered: ${Math.max(0, run.questions.length - answered)}`,
      `- Timed out: ${run.timedOut ? "yes" : "no"}`,
    ],
  );
  downloadImportedPracticeReview(markdown, importedPracticeData.key || "certification-practice-review");
}

function certificationReviewCardsForCurrentSection() {
  return (importedPracticeData?.review_cards || []).map((card) => ({
    ...card,
    correct: Boolean(card.last_correct),
    selected_text: card.selected_answer_text || "",
    response_seconds: Number(card.last_response_seconds || 0),
    mode: card.last_mode || "study",
  }));
}

function renderCertificationReviewCards(unresolvedOnly = false) {
  if (!isCertificationImportedPractice()) return renderImportedPracticeStart();
  const cards = certificationReviewCardsForCurrentSection();
  const visible = unresolvedOnly ? cards.filter((card) => !card.correct) : cards;
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Certification review cards</div>
      <h1>${escapeHtml(importedPracticeData.label)}</h1>
      <p>${cards.length} saved missed-answer card${cards.length === 1 ? "" : "s"} for this section.</p>
    </header>
    <section class="stats-overview">
      ${metricCard("Cards", cards.length, "prior misses")}
      ${metricCard("Needs review", cards.filter((card) => !card.correct).length, "latest result wrong")}
      ${metricCard("Cleared", cards.filter((card) => card.correct).length, "later answered correctly")}
      ${metricCard("Showing", visible.length, unresolvedOnly ? "needs review" : "all cards")}
    </section>
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">Review cards</div><h2>${unresolvedOnly ? "Needs review" : "All missed-answer cards"}</h2></div></div>
      ${visible.length ? visible.map((answer) => renderImportedAnswerCard(answer, answer.correct ? "Cleared" : "Needs review")).join("") : `<p class="afoqt-practice-notice">No certification cards match this view.</p>`}
    </section>
    <div class="afoqt-summary-actions">
      <button onclick="renderCertificationReviewCards(${unresolvedOnly ? "false" : "true"})">${unresolvedOnly ? "Show all cards" : "Show needs review"}</button>
      <button onclick="downloadCertificationReviewCards(${unresolvedOnly ? "true" : "false"})" ${visible.length ? "" : "disabled"}>Export cards</button>
      <button class="secondary" onclick="renderImportedPracticeStart()">Section menu</button>
      <button class="secondary" onclick="startImportedPracticeRun('review')" ${(importedPracticeData.review_question_ids || []).length ? "" : "disabled"}>Practice misses</button>
    </div>
  `, true);
}

function downloadCertificationReviewCards(unresolvedOnly = false) {
  const cards = certificationReviewCardsForCurrentSection();
  const visible = unresolvedOnly ? cards.filter((card) => !card.correct) : cards;
  if (!visible.length) return;
  const markdown = buildImportedPracticeReviewMarkdown(
    `${importedPracticeData.label} Certification Review Cards`,
    visible,
    [
      `- Saved missed-answer cards: ${cards.length}`,
      `- Export view: ${unresolvedOnly ? "needs review" : "all cards"}`,
    ],
  );
  downloadImportedPracticeReview(markdown, `${importedPracticeData.key || "certification"}-review-cards`);
}

function finishImportedPracticeRun() {
  if (!importedPracticeRun) return;
  cleanupImportedPracticeTimer();
  importedPracticeRun.index = importedPracticeRun.questions.length;
  renderImportedPracticeSummary();
}

function renderImportedPracticeSummary() {
  const run = importedPracticeRun;
  if (!run) return renderImportedPracticeStart();
  const missed = run.answers.filter((answer) => !answer.correct);
  const answered = run.answers.length;
  const correctAnswers = run.answers.filter((answer) => answer.correct);
  const unanswered = Math.max(0, run.questions.length - answered);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  const averageSeconds = answered
    ? Math.round(run.answers.reduce((total, answer) => total + Number(answer.response_seconds || 0), 0) / answered * 10) / 10
    : 0;
  const savedCardCount = isGreImportedPractice()
    ? greSavedAnswersForCurrentSection(false).length
    : isCertificationImportedPractice()
      ? certificationReviewCardsForCurrentSection().length
      : 0;
  const savedCardSource = isGreImportedPractice() ? "this browser" : "activity history";
  shell(`
    <header class="module-heading">
      <div class="eyebrow">After-action review</div>
      <h1>${run.timedOut ? "Time expired" : "Run complete"}</h1>
      <p>${escapeHtml(importedPracticeData.label)} | ${escapeHtml(importedPracticeModeLabel(run.mode))}</p>
    </header>
    <section class="stats-overview">
      ${metricCard("Answered", answered, "this run")}
      ${metricCard("Correct", run.correct, `${accuracy}% accuracy`)}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Unanswered", unanswered, run.timedOut ? "time limit reached" : "ended early")}
      ${metricCard("Average response", `${averageSeconds}s`, "submitted answers")}
      ${isGreImportedPractice() || isCertificationImportedPractice() ? metricCard("Saved cards", savedCardCount, savedCardSource) : ""}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderImportedAnswerCard(last, "Last response")}</section>` : ""}
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">Wrong-answer review</div><h2>${missed.length ? "Missed questions" : "No missed questions"}</h2></div></div>
      ${missed.length ? missed.map((answer) => renderImportedAnswerCard(answer, "Missed question")).join("") : `<p class="afoqt-practice-notice">Every submitted answer was correct.</p>`}
    </section>
    ${correctAnswers.length ? `
      <section class="afoqt-review">
        <div class="section-heading"><div><div class="eyebrow">Reinforcement</div><h2>Correct answer cards</h2></div></div>
        ${correctAnswers.map((answer) => renderImportedAnswerCard(answer, "Correct question")).join("")}
      </section>
    ` : ""}
    <div class="afoqt-summary-actions">
      <button onclick="runAnotherImportedPracticeSet('${escapeHtml(run.mode)}')">Run another ${escapeHtml(importedPracticeModeLabel(run.mode).toLowerCase())} set</button>
      <button onclick="exportImportedPracticeRunReview()" ${answered ? "" : "disabled"}>Export review</button>
      ${isGreImportedPractice()
        ? `<button onclick="renderGreSavedAnswerCards(false)" ${savedCardCount ? "" : "disabled"}>Saved cards</button>`
        : ""}
      ${isCertificationImportedPractice()
        ? `<button onclick="renderCertificationReviewCards(false)" ${savedCardCount ? "" : "disabled"}>Review cards</button>`
        : ""}
      <button class="secondary" onclick="returnToImportedPracticeMenu()">Section menu</button>
      <a class="text-command" href="${escapeHtml(importedPracticeData.routeConfig.backPath)}">Back</a>
    </div>
  `, true);
}

async function loadAfoqtAnalogies() {
  const data = await api("/api/afoqt/verbal-analogies/questions");
  afoqtQuestions = data.questions || [];
  afoqtProgress = data.progress || {};
  afoqtSectionFormat = data.section_format || {};
  afoqtDiagnostics = data.diagnostics || {};
  afoqtRelationshipDiagnostics = data.relationship_diagnostics || {};
  afoqtRelationshipChoices = data.relationship_choices || [];
  afoqtRelationshipProgress = data.relationship_progress || {};
  afoqtSynonymAntonymProgress = data.synonym_antonym_progress || {};
  afoqtTargetedQuestionIds = data.targeted_question_ids || [];
  afoqtOfficialAnalogyIds = data.official_question_ids || [];
  afoqtDeckCoverage = data.deck_coverage || {};
  afoqtCandidateSummary = data.candidate_summary || {};
}

async function loadAfoqtWordKnowledge() {
  const data = await api("/api/afoqt/word-knowledge/questions");
  afoqtWordKnowledgeQuestions = data.questions || [];
  afoqtWordKnowledgeProgress = data.progress || {};
  afoqtWordKnowledgeDiagnostics = data.diagnostics || {};
  afoqtWordKnowledgeStatus = data.status || {};
  afoqtWordKnowledgeFormat = data.section_format || {};
  afoqtOfficialWordKnowledgeQuestions = data.official_questions || [];
  afoqtWordKnowledgeSelections = {
    study: data.study_question_ids || [],
    targeted: data.targeted_question_ids || [],
    unseen: data.unseen_question_ids || [],
    timed: data.timed_question_ids || [],
  };
}

async function loadAfoqtReading() {
  const data = await api("/api/afoqt/reading-comprehension/questions");
  afoqtReadingQuestions = data.questions || [];
  afoqtReadingProgress = data.progress || {};
  afoqtReadingDiagnostics = data.diagnostics || {};
  afoqtReadingFormat = data.section_format || {};
  afoqtReadingSelections = {
    study: data.study_question_ids || [],
    targeted: data.targeted_question_ids || [],
    timed: data.timed_question_ids || [],
  };
}

async function loadAfoqtOfficialSamples() {
  const data = await api("/api/afoqt/official-samples/questions");
  afoqtOfficialSamples = data.questions || [];
  afoqtOfficialSections = data.sections || [];
  afoqtOfficialProgress = data.progress || {};
  afoqtOfficialDiagnostics = data.diagnostics || {};
  afoqtOfficialNotice = data.practice_notice || "";
}

function afoqtProgressCounts() {
  return {
    encountered: Object.keys(afoqtProgress).length,
    currentlyCorrect: Object.values(afoqtProgress).filter((item) => item.last_correct).length,
    attempts: Object.values(afoqtProgress).reduce(
      (total, item) => total + Number(item.attempts || 0),
      0,
    ),
  };
}

async function renderAfoqtHub() {
  cleanupAfoqtTimer();
  afoqtRun = null;
  afoqtRelationshipRun = null;
  afoqtWordKnowledgeRun = null;
  afoqtReadingRun = null;
  afoqtOfficialRun = null;
  await Promise.all([
    loadAfoqtAnalogies(),
    loadAfoqtWordKnowledge(),
    loadAfoqtReading(),
    loadAfoqtOfficialSamples(),
  ]);
  const hubStats = await api("/api/hub/stats");
  const afoqtVocabEncounters = hubStats.afoqt_vocab_encounters || {};
  const counts = afoqtProgressCounts();
  const wordKnowledgeAttempts = Object.values(afoqtWordKnowledgeProgress).reduce(
    (total, item) => total + Number(item.attempts || 0),
    0,
  );
  const readingAttempts = Object.values(afoqtReadingProgress).reduce(
    (total, item) => total + Number(item.attempts || 0),
    0,
  );
  const officialAttempts = Object.values(afoqtOfficialProgress).reduce(
    (total, item) => total + Number(item.attempts || 0),
    0,
  );
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Verbal Phase</div>
      <h1>AFOQT Practice</h1>
      <p>Verbal Analogies, Word Knowledge, and Reading Comprehension are active. Each retains its own skill diagnostics while contributing to the same local study record.</p>
    </header>
    <section class="stats-overview" aria-label="AFOQT verbal progress">
      ${metricCard("Words encountered", Number(afoqtVocabEncounters.unique_words || 0), "linked Word Game terms")}
      ${metricCard("Analogy correct", `${counts.currentlyCorrect}/${afoqtQuestions.length}`, "latest result per question")}
      ${metricCard("Analogies seen", `${counts.encountered}/${afoqtQuestions.length}`, "original audited questions")}
      ${metricCard("Analogy attempts", counts.attempts, "study and timed runs")}
      ${metricCard("Word Knowledge", wordKnowledgeAttempts, `${afoqtWordKnowledgeQuestions.length} deck-linked questions`)}
      ${metricCard("Reading", readingAttempts, `${afoqtReadingQuestions.length} audited questions`)}
      ${metricCard("Source-locked samples", officialAttempts, "not included in public snapshot")}
      ${metricCard("Official section", `${afoqtSectionFormat.question_count || 25} in ${afoqtSectionFormat.minutes || 8} min`, `${afoqtSectionFormat.choice_count || 5} choices each`)}
    </section>
    ${renderAfoqtSavedAnswerPanel("all")}
    <section class="afoqt-format-note">
      <div>
        <div class="eyebrow">Verified structure</div>
        <h2>25 questions. 8 minutes. Five choices.</h2>
      </div>
      <p>The timed drill follows the Verbal Analogies count and limit listed in the official Form T preparation materials. These practice items are original and unofficial; no operational questions are used.</p>
      <a class="text-command" href="${escapeHtml(afoqtSectionFormat.official_prep_materials_url || "#")}" target="_blank" rel="noreferrer">Official AFOQT preparation materials</a>
    </section>
    <section class="module-grid afoqt-topic-grid" aria-label="AFOQT sections">
      <a class="module-card ready" href="/afoqt/verbal-analogies">
        <span class="module-status">Active</span>
        <h2>Verbal Analogies</h2>
        <p>250 original audited questions with deck-linked credit, focused recognition drills, explanations, and official-length timing.</p>
        <strong>Open Verbal Analogies</strong>
      </a>
      <a class="module-card ready" href="/afoqt/word-knowledge">
        <span class="module-status">Active</span>
        <h2>Word Knowledge</h2>
        <p>${afoqtWordKnowledgeQuestions.length} deck-linked definition questions with unseen, due/weak, study, and timed runs.</p>
        <strong>Open Word Knowledge</strong>
      </a>
      <a class="module-card ready" href="/afoqt/reading-comprehension">
        <span class="module-status">Active</span>
        <h2>Reading Comprehension</h2>
        <p>${afoqtReadingQuestions.length} original audited questions across ${afoqtReadingFormat.passage_count || 10} passages, with weak-skill targeting and official-length timing.</p>
        <strong>Open Reading Comprehension</strong>
      </a>
      <article class="module-card">
        <span class="module-status">Not included</span>
        <h2>Source-Locked Samples</h2>
        <p>This optional local material is intentionally absent from the public review snapshot.</p>
        <strong>Route preserved for compatibility</strong>
      </article>
    </section>
  `, true);
}

async function renderAfoqtWordKnowledge() {
  cleanupAfoqtTimer();
  afoqtWordKnowledgeRun = null;
  await loadAfoqtWordKnowledge();
  renderAfoqtWordKnowledgeStart();
}

function afoqtWordKnowledgeCounts() {
  const values = Object.values(afoqtWordKnowledgeProgress);
  return {
    encountered: values.length,
    currentlyCorrect: values.filter((item) => item.last_correct).length,
    attempts: values.reduce((total, item) => total + Number(item.attempts || 0), 0),
  };
}

function renderAfoqtWordKnowledgeStart() {
  const counts = afoqtWordKnowledgeCounts();
  const diagnostic = afoqtWordKnowledgeDiagnostics || {};
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Verbal</div>
      <h1>Word Knowledge</h1>
      <p>Choose the closest meaning. Every answer is also a full Word Game retrieval attempt, so weak words return sooner and established words spread farther apart.</p>
    </header>
    <section class="stats-overview" aria-label="Word Knowledge progress">
      ${metricCard("Currently correct", `${counts.currentlyCorrect}/${counts.encountered || 0}`, "latest exam result per word")}
      ${metricCard("Total attempts", counts.attempts, `${diagnostic.accuracy || 0}% accuracy`)}
      ${metricCard("Unseen", afoqtWordKnowledgeStatus.unseen || 0, "not yet encountered anywhere")}
      ${metricCard("Due", afoqtWordKnowledgeStatus.due || 0, "scheduled vocabulary review")}
      ${metricCard("Weak / leech", afoqtWordKnowledgeStatus.weak || 0, "needs concentrated retrieval")}
      ${metricCard("Mastered", afoqtWordKnowledgeStatus.mastered || 0, `${afoqtWordKnowledgeQuestions.length} total deck words`)}
    </section>
    ${renderAfoqtSavedAnswerPanel("word_knowledge")}
    <section class="afoqt-start-grid">
      <article>
        <div class="eyebrow">Adaptive study</div>
        <h2>20 mixed retrievals</h2>
        <p>Interleaves due, weak, unseen, and learning words without repeating an item inside the run.</p>
        <button onclick="startAfoqtWordKnowledgeRun('study')">Start adaptive study</button>
      </article>
      <article>
        <div class="eyebrow">Repair drill</div>
        <h2>20 due and weak words</h2>
        <p>Prioritizes repeated misses and overdue vocabulary, then fills with unseen words when needed.</p>
        <button onclick="startAfoqtWordKnowledgeRun('targeted')">Target due and weak</button>
      </article>
      <article>
        <div class="eyebrow">Deck expansion</div>
        <h2>20 unseen words</h2>
        <p>Moves through words you have never answered before so the full deck enters your learning system.</p>
        <button onclick="startAfoqtWordKnowledgeRun('unseen')">Sort unseen words</button>
      </article>
      <article>
        <div class="eyebrow">Section simulation</div>
        <h2>${afoqtWordKnowledgeFormat.question_count || 25} questions, ${afoqtWordKnowledgeFormat.minutes || 5} minutes</h2>
        <p>Uses five answer choices and saves explanations until the after-action review.</p>
        <button onclick="startAfoqtWordKnowledgeRun('timed')">Start timed section</button>
      </article>
      <article>
        <div class="eyebrow">Public snapshot</div>
        <h2>Source-locked samples not included</h2>
        <p>The original Word Knowledge bank remains fully active.</p>
        <button disabled>Not available</button>
      </article>
    </section>
    ${renderAfoqtWordKnowledgeDiagnostics()}
    <p class="afoqt-practice-notice">Correct answers earn a full +1 mastery point. Wrong answers record a full miss, reduce mastery by 2, and schedule the word for earlier review. Activity is also tracked separately under AFOQT Word Knowledge.</p>
    <a class="text-command" href="/afoqt">Back to AFOQT Practice</a>
  `, true);
}

function renderAfoqtWordKnowledgeDiagnostics() {
  const diagnostic = afoqtWordKnowledgeDiagnostics || {};
  if (!Number(diagnostic.answered || 0)) {
    return `<p class="afoqt-practice-notice">Word Knowledge diagnostics will appear after your first answer.</p>`;
  }
  const weak = (diagnostic.weak_words || []).slice(0, 8);
  return `
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Word Knowledge diagnostics</div><h2>Meaning retrieval</h2></div></div>
      <div class="afoqt-diagnostic-grid">
        <article><strong>Accuracy</strong><span>${diagnostic.correct || 0}/${diagnostic.answered || 0} | ${diagnostic.accuracy || 0}%</span></article>
        <article><strong>Average response</strong><span>${diagnostic.average_response_seconds || 0}s</span></article>
        <article><strong>Misses</strong><span>${diagnostic.wrong || 0}</span></article>
      </div>
      ${weak.length ? `
        <div class="afoqt-confusion-list">
          <strong>Words producing the most misses</strong>
          ${weak.map((item) => `<p>${escapeHtml(item.word)}: ${item.wrong} missed | ${item.accuracy}% accuracy</p>`).join("")}
        </div>
      ` : ""}
    </section>
  `;
}

async function startAfoqtWordKnowledgeRun(mode) {
  cleanupAfoqtTimer();
  await loadAfoqtWordKnowledge();
  const timed = mode === "timed";
  const official = mode === "official";
  const ids = afoqtWordKnowledgeSelections[mode] || [];
  const byId = new Map(afoqtWordKnowledgeQuestions.map((question) => [question.id, question]));
  const desired = official ? 5 : timed ? Number(afoqtWordKnowledgeFormat.question_count || 25) : 20;
  const pool = official
    ? [...afoqtOfficialWordKnowledgeQuestions]
    : ids.map((id) => byId.get(id)).filter(Boolean);
  const selectedIds = new Set(pool.map((question) => question.id));
  if (!official && pool.length < desired) {
    pool.push(...shuffleAfoqtQuestions(
      afoqtWordKnowledgeQuestions.filter((question) => !selectedIds.has(question.id)),
    ).slice(0, desired - pool.length));
  }
  afoqtWordKnowledgeRun = {
    mode,
    questions: pool.slice(0, desired),
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    locked: false,
    error: "",
    complete: false,
    timedOut: false,
    questionStartedAt: performance.now(),
    deadline: timed ? Date.now() + Number(afoqtWordKnowledgeFormat.seconds || 300) * 1000 : 0,
  };
  if (timed) afoqtTimerId = window.setInterval(tickAfoqtWordKnowledgeTimer, 250);
  renderAfoqtWordKnowledgeQuestion();
  scrollAfoqtToTop();
}

function afoqtWordKnowledgeModeLabel(mode) {
  return {
    study: "Adaptive study",
    targeted: "Due and weak drill",
    unseen: "Unseen word sort",
    timed: "Timed section",
    official: "Official five-question sample",
  }[mode] || "Word Knowledge";
}

function renderAfoqtWordKnowledgeQuestion() {
  const run = afoqtWordKnowledgeRun;
  if (!run || run.complete) {
    renderAfoqtWordKnowledgeSummary();
    return;
  }
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const remaining = run.mode === "timed"
    ? Math.max(0, Math.ceil((run.deadline - Date.now()) / 1000))
    : 0;
  const previous = run.mode === "timed" ? null : run.answers[run.answers.length - 1];
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">AFOQT Word Knowledge</div>
      <h1>${escapeHtml(afoqtWordKnowledgeModeLabel(run.mode))}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current Word Knowledge run">
      ${metricCard("Question", `${run.index + 1}/${run.questions.length}`, "tap an answer to advance")}
      ${metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${metricCard("Session streak", run.streak, "consecutive correct")}
      <article class="metric-card"><span>Time</span><strong id="afoqt-wk-timer">${run.mode === "timed" ? formatAfoqtTime(remaining) : "Untimed"}</strong><small>${run.mode === "timed" ? "review appears after the section" : "previous answer remains below"}</small></article>
    </section>
    <section class="afoqt-layout">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head"><span>${escapeHtml(question.difficulty)}</span><strong>Choose the closest meaning</strong></div>
        <div class="afoqt-word-prompt-row">
          <h2 class="afoqt-prompt">${escapeHtml(question.prompt)}</h2>
          <button type="button" class="inline-speak" onclick='speakWord(${JSON.stringify(question.word)})'>Speak word</button>
        </div>
        <div class="afoqt-choices" aria-label="Answer choices">
          ${Object.entries(question.choices).map(([letter, text]) => `
            <button onclick="submitAfoqtWordKnowledgeChoice('${letter}')" ${run.locked ? "disabled" : ""}>
              <span>${letter}</span><strong>${escapeHtml(text)}</strong>
            </button>
          `).join("")}
        </div>
        ${run.locked ? `<div class="afoqt-feedback">Checking answer...</div>` : ""}
        ${run.error ? `<div class="afoqt-feedback bad"><strong>${escapeHtml(run.error)}</strong></div>` : ""}
        ${previous ? renderAfoqtWordKnowledgeResponse(previous, "Previous response") : ""}
      </article>
      <aside class="afoqt-side-panel">
        <h2>${run.mode === "timed" ? "Section pace" : "Retrieval habit"}</h2>
        <p>${run.mode === "timed"
          ? "Keep moving and use elimination. Every definition appears in the review after time expires."
          : "Commit to the closest meaning before checking. A miss is useful evidence: it schedules that word sooner across the entire Word Game."}</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${run.questions.map((item, index) => afoqtWordKnowledgeRunDot(item, index)).join("")}
        </div>
        <button class="secondary" onclick="finishAfoqtWordKnowledgeRun(false)">End and review</button>
        <a class="text-command" href="/afoqt/word-knowledge">Leave this run</a>
      </aside>
    </section>
  `, true);
}

async function submitAfoqtWordKnowledgeChoice(choice) {
  const run = afoqtWordKnowledgeRun;
  if (!run || run.complete || run.locked) return;
  const question = run.questions[run.index];
  const responseSeconds = Math.max(0, (performance.now() - run.questionStartedAt) / 1000);
  run.locked = true;
  run.error = "";
  renderAfoqtWordKnowledgeQuestion();
  try {
    const result = await api("/api/afoqt/word-knowledge/answer", {
      question_id: question.id,
      choice,
      mode: run.mode,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The answer could not be checked.");
    if (afoqtWordKnowledgeRun !== run || run.complete) return;
    afoqtWordKnowledgeProgress = result.progress || afoqtWordKnowledgeProgress;
    afoqtWordKnowledgeDiagnostics = result.diagnostics || afoqtWordKnowledgeDiagnostics;
    afoqtWordKnowledgeStatus = result.status || afoqtWordKnowledgeStatus;
    const answer = {
      prompt: question.prompt,
      question_id: question.id,
      correct: Boolean(result.correct),
      ...result,
      response_seconds: responseSeconds,
    };
    run.answers.push(answer);
    saveAfoqtAnswer("word_knowledge", run.mode, answer, {item_label: answer.word});
    if (result.correct) {
      run.correct += 1;
      run.streak += 1;
    } else {
      run.streak = 0;
    }
    run.index += 1;
    run.locked = false;
    if (run.index >= run.questions.length) finishAfoqtWordKnowledgeRun(false);
    else {
      run.questionStartedAt = performance.now();
      renderAfoqtWordKnowledgeQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (afoqtWordKnowledgeRun !== run || run.complete) return;
    run.locked = false;
    run.error = error.message || "The answer could not be checked.";
    renderAfoqtWordKnowledgeQuestion();
  }
}

function renderAfoqtWordKnowledgeResponse(answer, label) {
  const headline = answer.correct
    ? `Correct: ${answer.word} - ${answer.definition}`
    : `Wrong. Correct answer: ${answer.word} - ${answer.definition}`;
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)}</div>
      <strong>${escapeHtml(headline)}</strong>
      ${answer.correct ? "" : `<p><strong>You chose:</strong> ${escapeHtml(answer.selected_answer)}</p>`}
      ${answer.source_type === "official_legacy" ? `<p><strong>Local source answer:</strong> ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</p>` : ""}
      <p><strong>${escapeHtml(answer.part_of_speech)}</strong> | ${escapeHtml(answer.difficulty)}</p>
      ${answer.synonyms?.length ? `<p><strong>Synonyms:</strong> ${escapeHtml(answer.synonyms.join(", "))}</p>` : ""}
      ${answer.antonyms?.length ? `<p><strong>Antonyms:</strong> ${escapeHtml(answer.antonyms.join(", "))}</p>` : ""}
      ${answer.example_sentence ? `<p><strong>Example:</strong> ${escapeHtml(answer.example_sentence)}</p>` : ""}
      <button type="button" class="inline-speak" onclick='speakWord(${JSON.stringify(answer.word)})'>Speak ${escapeHtml(answer.word)}</button>
      ${renderAfoqtVocabCredit(answer.vocab_credit)}
    </div>
  `;
}

function afoqtWordKnowledgeRunDot(question, index) {
  const answer = afoqtWordKnowledgeRun.answers.find((item) => item.question_id === question.id);
  const state = answer ? (answer.correct ? "correct" : "wrong") : index === afoqtWordKnowledgeRun.index ? "current" : "";
  return `<span class="${state}" title="Question ${index + 1}">${index + 1}</span>`;
}

function tickAfoqtWordKnowledgeTimer() {
  const run = afoqtWordKnowledgeRun;
  if (!run || run.mode !== "timed" || run.complete) {
    cleanupAfoqtTimer();
    return;
  }
  const remaining = Math.max(0, Math.ceil((run.deadline - Date.now()) / 1000));
  const timer = document.querySelector("#afoqt-wk-timer");
  if (timer) timer.textContent = formatAfoqtTime(remaining);
  if (remaining <= 0 && !run.locked) finishAfoqtWordKnowledgeRun(true);
}

function finishAfoqtWordKnowledgeRun(timedOut = false) {
  if (!afoqtWordKnowledgeRun) return;
  afoqtWordKnowledgeRun.complete = true;
  afoqtWordKnowledgeRun.timedOut = timedOut;
  afoqtWordKnowledgeRun.locked = false;
  cleanupAfoqtTimer();
  renderAfoqtWordKnowledgeSummary();
  scrollAfoqtToTop();
}

function renderAfoqtWordKnowledgeSummary() {
  const run = afoqtWordKnowledgeRun;
  if (!run) return renderAfoqtWordKnowledgeStart();
  const answered = run.answers.length;
  const missed = run.answers.filter((answer) => !answer.correct);
  const correct = run.answers.filter((answer) => answer.correct);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  shell(`
    <header class="module-heading"><div class="eyebrow">AFOQT Word Knowledge</div><h1>${run.timedOut ? "Time expired" : "Run complete"}</h1><p>${escapeHtml(afoqtWordKnowledgeModeLabel(run.mode))}</p></header>
    <section class="stats-overview">
      ${metricCard("Correct", run.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "definition retrieval")}
      ${metricCard("Missed", missed.length, "scheduled for review")}
      ${metricCard("Unanswered", Math.max(0, run.questions.length - answered), "not counted")}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderAfoqtWordKnowledgeResponse(last, "Last response")}</section>` : ""}
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">After-action review</div><h2>${missed.length ? "Missed word notes" : "No missed words"}</h2></div></div>
      ${missed.length ? missed.map((answer) => renderAfoqtWordKnowledgeResponse(answer, "Missed word")).join("") : `<p class="afoqt-practice-notice">Every submitted definition was correct.</p>`}
    </section>
    ${correct.length ? `
      <section class="afoqt-review">
        <div class="section-heading"><div><div class="eyebrow">Reinforcement</div><h2>Correct word notes</h2></div></div>
        ${correct.map((answer) => renderAfoqtWordKnowledgeResponse(answer, "Correct word")).join("")}
      </section>
    ` : ""}
    <div class="afoqt-summary-actions">
      <button onclick="startAfoqtWordKnowledgeRun('${escapeHtml(run.mode)}')">Run this mode again</button>
      <button class="secondary" onclick="renderAfoqtWordKnowledge()">Word Knowledge menu</button>
    </div>
  `, true);
}

function afoqtReadingSkillLabel(value) {
  return {
    main_idea: "Main idea",
    detail: "Stated detail",
    inference: "Inference",
    vocabulary_in_context: "Vocabulary in context",
    purpose_structure: "Purpose and structure",
  }[value] || String(value || "Other").replaceAll("_", " ");
}

async function renderAfoqtReading() {
  cleanupAfoqtTimer();
  afoqtReadingRun = null;
  await loadAfoqtReading();
  renderAfoqtReadingStart();
}

function afoqtReadingCounts() {
  const values = Object.values(afoqtReadingProgress);
  return {
    encountered: values.length,
    currentlyCorrect: values.filter((item) => item.last_correct).length,
    attempts: values.reduce((total, item) => total + Number(item.attempts || 0), 0),
  };
}

function renderAfoqtReadingStart() {
  const counts = afoqtReadingCounts();
  const diagnostic = afoqtReadingDiagnostics || {};
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Verbal</div>
      <h1>Reading Comprehension</h1>
      <p>Read for stated meaning, implied meaning, and the role each detail plays. Skill accuracy remains separate from vocabulary mastery.</p>
    </header>
    <section class="stats-overview" aria-label="Reading Comprehension progress">
      ${metricCard("Currently correct", `${counts.currentlyCorrect}/${counts.encountered || 0}`, "latest result per question")}
      ${metricCard("Total attempts", counts.attempts, `${diagnostic.accuracy || 0}% accuracy`)}
      ${metricCard("Passages", afoqtReadingFormat.passage_count || 10, `${afoqtReadingQuestions.length} audited questions`)}
      ${metricCard("Average response", `${diagnostic.average_response_seconds || 0}s`, "answered questions only")}
      ${metricCard("Official section", `${afoqtReadingFormat.question_count || 25} in ${afoqtReadingFormat.minutes || 24} min`, "five choices each")}
    </section>
    ${renderAfoqtSavedAnswerPanel("reading_comprehension")}
    <section class="afoqt-start-grid">
      <article>
        <div class="eyebrow">Guided study</div>
        <h2>10 questions, untimed</h2>
        <p>Prioritizes passages with unseen questions or previous misses. The prior explanation remains below the next question.</p>
        <button onclick="startAfoqtReadingRun('study')">Start reading study</button>
      </article>
      <article>
        <div class="eyebrow">Adaptive drill</div>
        <h2>10 weak-skill questions</h2>
        <p>Overweights your two lowest reading-skill families while retaining other question types for interleaving.</p>
        <button onclick="startAfoqtReadingRun('targeted')">Target weak reading skills</button>
      </article>
      <article>
        <div class="eyebrow">Section simulation</div>
        <h2>${afoqtReadingFormat.question_count || 25} questions, ${afoqtReadingFormat.minutes || 24} minutes</h2>
        <p>Uses five complete passages and saves every explanation for the after-action review.</p>
        <button onclick="startAfoqtReadingRun('timed')">Start timed section</button>
      </article>
    </section>
    ${renderAfoqtReadingDiagnostics()}
    <p class="afoqt-practice-notice">Only an explicit vocabulary-in-context item can affect Word Game. Correct context answers give quarter-credit to that one word; misses record exposure only. Other reading answers never alter word mastery.</p>
    <p class="afoqt-practice-notice">${escapeHtml(afoqtReadingFormat.practice_notice || "Original unofficial reading practice.")}</p>
    <a class="text-command" href="${escapeHtml(afoqtReadingFormat.official_url || "https://www.pearsonvue.com/us/en/afoqt.html")}" target="_blank" rel="noreferrer">Official AFOQT description</a>
    <a class="text-command" href="/afoqt">Back to AFOQT Practice</a>
  `, true);
}

function renderAfoqtReadingDiagnostics() {
  const diagnostic = afoqtReadingDiagnostics || {};
  if (!Number(diagnostic.answered || 0)) {
    return `<p class="afoqt-practice-notice">Reading diagnostics will appear after your first answer.</p>`;
  }
  const skills = diagnostic.by_skill || [];
  const weakQuestions = (diagnostic.weak_questions || []).slice(0, 6);
  return `
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Reading diagnostics</div><h2>Skill accuracy</h2></div></div>
      <div class="afoqt-diagnostic-grid">
        ${skills.map((item) => `
          <article>
            <strong>${escapeHtml(afoqtReadingSkillLabel(item.question_type))}</strong>
            <span>${item.correct}/${item.answered} correct | ${item.accuracy}% | ${item.average_response_seconds}s avg</span>
          </article>
        `).join("")}
      </div>
      ${weakQuestions.length ? `
        <div class="afoqt-confusion-list">
          <strong>Questions producing repeat misses</strong>
          ${weakQuestions.map((item) => `<p>${escapeHtml(item.passage_title)} | ${escapeHtml(afoqtReadingSkillLabel(item.question_type))}: ${item.wrong} missed</p>`).join("")}
        </div>
      ` : ""}
    </section>
  `;
}

async function startAfoqtReadingRun(mode) {
  cleanupAfoqtTimer();
  await loadAfoqtReading();
  const timed = mode === "timed";
  const desired = timed ? Number(afoqtReadingFormat.question_count || 25) : 10;
  const ids = afoqtReadingSelections[mode] || [];
  const byId = new Map(afoqtReadingQuestions.map((question) => [question.id, question]));
  const pool = ids.map((id) => byId.get(id)).filter(Boolean);
  const selectedIds = new Set(pool.map((question) => question.id));
  if (pool.length < desired) {
    pool.push(...afoqtReadingQuestions.filter((question) => !selectedIds.has(question.id)).slice(0, desired - pool.length));
  }
  afoqtReadingRun = {
    mode,
    questions: pool.slice(0, desired),
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    locked: false,
    error: "",
    complete: false,
    timedOut: false,
    questionStartedAt: performance.now(),
    deadline: timed ? Date.now() + Number(afoqtReadingFormat.seconds || 1440) * 1000 : 0,
  };
  if (timed) afoqtTimerId = window.setInterval(tickAfoqtReadingTimer, 250);
  renderAfoqtReadingQuestion();
  scrollAfoqtToTop();
}

function afoqtReadingModeLabel(mode) {
  return {
    study: "Guided reading study",
    targeted: "Weak-skill reading drill",
    timed: "Timed reading section",
  }[mode] || "Reading Comprehension";
}

function renderAfoqtReadingQuestion() {
  const run = afoqtReadingRun;
  if (!run || run.complete) {
    renderAfoqtReadingSummary();
    return;
  }
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const remaining = run.mode === "timed"
    ? Math.max(0, Math.ceil((run.deadline - Date.now()) / 1000))
    : 0;
  const previous = run.mode === "timed" ? null : run.answers[run.answers.length - 1];
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">AFOQT Reading Comprehension</div>
      <h1>${escapeHtml(afoqtReadingModeLabel(run.mode))}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current Reading Comprehension run">
      ${metricCard("Question", `${run.index + 1}/${run.questions.length}`, "tap an answer to advance")}
      ${metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${metricCard("Session streak", run.streak, "consecutive correct")}
      <article class="metric-card"><span>Time</span><strong id="afoqt-reading-timer">${run.mode === "timed" ? formatAfoqtTime(remaining) : "Untimed"}</strong><small>${run.mode === "timed" ? "review appears after the section" : "previous answer remains below"}</small></article>
    </section>
    <section class="afoqt-layout afoqt-reading-layout">
      <article class="afoqt-practice-panel">
        <section class="afoqt-reading-passage" aria-label="Reading passage">
          <div class="eyebrow">Passage | ${escapeHtml(question.passage_title)}</div>
          <p>${escapeHtml(question.passage)}</p>
        </section>
        <div class="afoqt-question-head"><span>${escapeHtml(question.difficulty)}</span><strong>${escapeHtml(afoqtReadingSkillLabel(question.question_type))}</strong></div>
        <h2 class="afoqt-prompt afoqt-reading-prompt">${escapeHtml(question.prompt)}</h2>
        <div class="afoqt-choices" aria-label="Answer choices">
          ${Object.entries(question.choices).map(([letter, text]) => `
            <button onclick="submitAfoqtReadingChoice('${letter}')" ${run.locked ? "disabled" : ""}>
              <span>${letter}</span><strong>${escapeHtml(text)}</strong>
            </button>
          `).join("")}
        </div>
        ${run.locked ? `<div class="afoqt-feedback">Checking answer...</div>` : ""}
        ${run.error ? `<div class="afoqt-feedback bad"><strong>${escapeHtml(run.error)}</strong></div>` : ""}
        ${previous ? renderAfoqtReadingResponse(previous, "Previous response") : ""}
      </article>
      <aside class="afoqt-side-panel">
        <h2>${run.mode === "timed" ? "Section pace" : "Reading method"}</h2>
        <p>${run.mode === "timed"
          ? "Answer from the passage, eliminate unsupported choices, and keep moving. Explanations appear after the section."
          : "State what the passage actually supports before comparing choices. For inference questions, choose the smallest conclusion the text justifies."}</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${run.questions.map((item, index) => afoqtReadingRunDot(item, index)).join("")}
        </div>
        <button class="secondary" onclick="finishAfoqtReadingRun(false)">End and review</button>
        <a class="text-command" href="/afoqt/reading-comprehension">Leave this run</a>
      </aside>
    </section>
  `, true);
}

async function submitAfoqtReadingChoice(choice) {
  const run = afoqtReadingRun;
  if (!run || run.complete || run.locked) return;
  const question = run.questions[run.index];
  const responseSeconds = Math.max(0, (performance.now() - run.questionStartedAt) / 1000);
  run.locked = true;
  run.error = "";
  renderAfoqtReadingQuestion();
  try {
    const result = await api("/api/afoqt/reading-comprehension/answer", {
      question_id: question.id,
      choice,
      mode: run.mode,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The answer could not be checked.");
    if (afoqtReadingRun !== run || run.complete) return;
    afoqtReadingProgress = result.progress || afoqtReadingProgress;
    afoqtReadingDiagnostics = result.diagnostics || afoqtReadingDiagnostics;
    const answer = {
      question_id: question.id,
      prompt: question.prompt,
      passage_title: question.passage_title,
      difficulty: question.difficulty,
      question_type: question.question_type,
      response_seconds: responseSeconds,
      ...result,
    };
    run.answers.push(answer);
    saveAfoqtAnswer("reading_comprehension", run.mode, answer, {
      item_label: `${afoqtReadingSkillLabel(question.question_type)} | ${question.passage_title}`,
    });
    if (result.correct) {
      run.correct += 1;
      run.streak += 1;
    } else {
      run.streak = 0;
    }
    run.index += 1;
    run.locked = false;
    if (run.index >= run.questions.length) finishAfoqtReadingRun(false);
    else {
      run.questionStartedAt = performance.now();
      renderAfoqtReadingQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (afoqtReadingRun !== run || run.complete) return;
    run.locked = false;
    run.error = error.message || "The answer could not be checked.";
    renderAfoqtReadingQuestion();
  }
}

function renderAfoqtReadingResponse(answer, label) {
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)} | ${escapeHtml(afoqtReadingSkillLabel(answer.question_type))}</div>
      <strong>${answer.correct ? "Correct" : "Incorrect"}: ${escapeHtml(answer.passage_title)}</strong>
      <p><strong>Q:</strong> ${escapeHtml(answer.prompt)}</p>
      <p><strong>You chose:</strong> ${escapeHtml(answer.selected_choice)}. ${escapeHtml(answer.selected_answer)}</p>
      <p><strong>Correct answer:</strong> ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</p>
      <p>${escapeHtml(answer.explanation)}</p>
      ${renderAfoqtVocabCredit(answer.vocab_credit || [])}
    </div>
  `;
}

function afoqtReadingRunDot(question, index) {
  const answer = afoqtReadingRun.answers.find((item) => item.question_id === question.id);
  const state = answer ? (answer.correct ? "correct" : "wrong") : index === afoqtReadingRun.index ? "current" : "";
  return `<span class="${state}" title="Question ${index + 1}">${index + 1}</span>`;
}

function tickAfoqtReadingTimer() {
  const run = afoqtReadingRun;
  if (!run || run.mode !== "timed" || run.complete) {
    cleanupAfoqtTimer();
    return;
  }
  const remaining = Math.max(0, Math.ceil((run.deadline - Date.now()) / 1000));
  const timer = document.querySelector("#afoqt-reading-timer");
  if (timer) timer.textContent = formatAfoqtTime(remaining);
  if (remaining <= 0 && !run.locked) finishAfoqtReadingRun(true);
}

function finishAfoqtReadingRun(timedOut = false) {
  if (!afoqtReadingRun) return;
  afoqtReadingRun.complete = true;
  afoqtReadingRun.timedOut = timedOut;
  afoqtReadingRun.locked = false;
  cleanupAfoqtTimer();
  renderAfoqtReadingSummary();
  scrollAfoqtToTop();
}

function afoqtReadingRunSkillRows(answers) {
  const skills = {};
  for (const answer of answers) {
    const stats = skills[answer.question_type] || {answered: 0, correct: 0};
    stats.answered += 1;
    stats.correct += answer.correct ? 1 : 0;
    skills[answer.question_type] = stats;
  }
  return Object.entries(skills)
    .map(([questionType, stats]) => ({
      question_type: questionType,
      ...stats,
      accuracy: stats.answered ? Math.round(stats.correct / stats.answered * 100) : 0,
    }))
    .sort((left, right) => left.accuracy - right.accuracy || right.answered - left.answered);
}

function buildAfoqtReadingReviewMarkdown() {
  const run = afoqtReadingRun;
  if (!run) return "";
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const skillRows = afoqtReadingRunSkillRows(run.answers);
  const lines = [
    "# AFOQT Reading Comprehension Review",
    "",
    `Mode: ${afoqtReadingModeLabel(run.mode)}`,
    `Score: ${run.correct}/${answered} (${accuracy}%)`,
    "",
    "## Skill Summary",
    ...skillRows.map((item) => `- ${afoqtReadingSkillLabel(item.question_type)}: ${item.correct}/${item.answered} (${item.accuracy}%)`),
    "",
    "## Answer Review",
  ];
  for (const answer of run.answers) {
    lines.push(
      "",
      `### ${answer.correct ? "Correct" : "Missed"}: ${answer.passage_title}`,
      `Skill: ${afoqtReadingSkillLabel(answer.question_type)}`,
      `Question: ${answer.prompt}`,
      `I chose: ${answer.selected_choice}. ${answer.selected_answer}`,
      `Correct: ${answer.correct_choice}. ${answer.correct_answer}`,
      `Explanation: ${answer.explanation}`,
    );
  }
  lines.push("", "Please explain the mistakes, identify any repeated reading pattern, and give me a short targeted drill.");
  return lines.join("\n");
}

function downloadAfoqtReadingReview() {
  const markdown = buildAfoqtReadingReviewMarkdown();
  if (!markdown) return;
  const blob = new Blob([markdown], {type: "text/markdown;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `afoqt-reading-review-${new Date().toISOString().slice(0, 10)}.md`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function renderAfoqtReadingSummary() {
  const run = afoqtReadingRun;
  if (!run) return renderAfoqtReadingStart();
  const answered = run.answers.length;
  const missed = run.answers.filter((answer) => !answer.correct);
  const correct = run.answers.filter((answer) => answer.correct);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  const skillRows = afoqtReadingRunSkillRows(run.answers);
  shell(`
    <header class="module-heading"><div class="eyebrow">AFOQT Reading Comprehension</div><h1>${run.timedOut ? "Time expired" : "Run complete"}</h1><p>${escapeHtml(afoqtReadingModeLabel(run.mode))}</p></header>
    <section class="stats-overview">
      ${metricCard("Correct", run.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "passage comprehension")}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Unanswered", Math.max(0, run.questions.length - answered), "not counted")}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderAfoqtReadingResponse(last, "Last response")}</section>` : ""}
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Run diagnosis</div><h2>Reading skill breakdown</h2></div></div>
      <div class="afoqt-diagnostic-grid">
        ${skillRows.map((item) => `<article><strong>${escapeHtml(afoqtReadingSkillLabel(item.question_type))}</strong><span>${item.correct}/${item.answered} | ${item.accuracy}%</span></article>`).join("")}
      </div>
      ${skillRows.length ? `<p><strong>Suggested next drill:</strong> ${escapeHtml(afoqtReadingSkillLabel(skillRows[0].question_type))} is the lowest skill in this run. Use Target Weak Reading Skills for focused retrieval.</p>` : ""}
    </section>
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">After-action review</div><h2>${missed.length ? "Missed reading questions" : "No missed questions"}</h2></div></div>
      ${missed.length ? missed.map((answer) => renderAfoqtReadingResponse(answer, "Missed question")).join("") : `<p class="afoqt-practice-notice">Every submitted reading question was correct.</p>`}
    </section>
    ${correct.length ? `
      <section class="afoqt-review">
        <div class="section-heading"><div><div class="eyebrow">Reinforcement</div><h2>Correct reading questions</h2></div></div>
        ${correct.map((answer) => renderAfoqtReadingResponse(answer, "Correct question")).join("")}
      </section>
    ` : ""}
    <div class="afoqt-summary-actions">
      <button onclick="startAfoqtReadingRun('${escapeHtml(run.mode)}')">Run this mode again</button>
      <button onclick="downloadAfoqtReadingReview()">Export review for ChatGPT</button>
      <button class="secondary" onclick="renderAfoqtReading()">Reading menu</button>
    </div>
  `, true);
}

async function renderAfoqtOfficialSamples() {
  cleanupAfoqtTimer();
  afoqtOfficialRun = null;
  await loadAfoqtOfficialSamples();
  renderAfoqtOfficialStart();
}

function afoqtOfficialCounts() {
  const values = Object.values(afoqtOfficialProgress);
  return {
    encountered: values.length,
    currentlyCorrect: values.filter((item) => item.last_correct).length,
    attempts: values.reduce((total, item) => total + Number(item.attempts || 0), 0),
  };
}

function renderAfoqtOfficialStart() {
  const counts = afoqtOfficialCounts();
  const diagnostics = afoqtOfficialDiagnostics || {};
  if (!afoqtOfficialSections.length) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">AFOQT Practice</div>
        <h1>Source-Locked Samples</h1>
        <p>${escapeHtml(afoqtOfficialNotice || "Source-locked sample material is not included in the public review snapshot.")}</p>
      </header>
      <section class="afoqt-format-note">
        <div><div class="eyebrow">Public snapshot</div><h2>Sample bank not included</h2></div>
        <p>The compatibility route returns an explicit empty payload instead of failing at startup.</p>
      </section>
      <a class="text-command" href="/afoqt">Back to AFOQT Practice</a>
    `, true);
    return;
  }
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Local Sample Source</div>
      <h1>Local Source-Locked Samples</h1>
      <p>Run locally supplied samples one section at a time. Results stay in AFOQT diagnostics and do not change Word Game mastery.</p>
    </header>
    <section class="stats-overview" aria-label="Official legacy sample progress">
      ${metricCard("Currently correct", `${counts.currentlyCorrect}/${counts.encountered || 0}`, "latest result per sample")}
      ${metricCard("Attempts", counts.attempts, `${diagnostics.accuracy || 0}% accuracy`)}
      ${metricCard("Active samples", afoqtOfficialSamples.length, `${afoqtOfficialSections.length} sections`)}
      ${metricCard("Visual samples", afoqtOfficialSamples.filter((item) => item.image).length, "diagrams included")}
    </section>
    ${renderAfoqtSavedAnswerPanel("official_legacy")}
    <section class="afoqt-format-note">
      <div><div class="eyebrow">Source boundary</div><h2>Local, source-locked, and incomplete</h2></div>
      <p>${escapeHtml(afoqtOfficialNotice || "Local source samples are not a current full AFOQT simulation.")}</p>
    </section>
    <section class="afoqt-start-grid">
      ${afoqtOfficialSections.map((section) => `
        <article>
          <div class="eyebrow">${escapeHtml(section.group || "official")}${section.legacy_only ? " | retired format" : ""}</div>
          <h2>${escapeHtml(section.label)}</h2>
          <p>${Number(section.answered || 0)} attempts | ${Number(section.accuracy || 0)}% accuracy. ${section.legacy_only ? "Retired-format practice; useful only as spatial warmup." : "Source-locked five-question sample."}</p>
          <button onclick="startAfoqtOfficialRun('${escapeHtml(section.slug)}')">Run ${escapeHtml(section.label)}</button>
        </article>
      `).join("")}
    </section>
    ${renderAfoqtOfficialDiagnostics()}
    <a class="text-command" href="/afoqt">Back to AFOQT Practice</a>
  `, true);
}

function renderAfoqtOfficialDiagnostics() {
  const diagnostics = afoqtOfficialDiagnostics || {};
  const rows = Object.entries(diagnostics.by_section || {}).sort((left, right) =>
    left[1].accuracy - right[1].accuracy || right[1].answered - left[1].answered || left[0].localeCompare(right[0])
  );
  if (!rows.length) return `<p class="afoqt-practice-notice">Official sample diagnostics will appear after your first answer.</p>`;
  return `
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Official sample diagnostics</div><h2>Section accuracy</h2></div></div>
      <div class="afoqt-diagnostic-grid">
        ${rows.map(([slug, stats]) => `
          <article>
            <strong>${escapeHtml(afoqtOfficialSectionLabel(slug))}</strong>
            <span>${stats.correct}/${stats.answered} correct | ${stats.accuracy}% | ${stats.average_response_seconds || 0}s avg</span>
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function afoqtOfficialSectionLabel(slug) {
  return afoqtOfficialSections.find((section) => section.slug === slug)?.label
    || String(slug || "").replaceAll("_", " ");
}

function startAfoqtOfficialRun(sectionSlug) {
  const questions = afoqtOfficialSamples.filter((question) => question.section === sectionSlug);
  if (!questions.length) return;
  afoqtOfficialRun = {
    section: sectionSlug,
    questions,
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    locked: false,
    error: "",
    complete: false,
    questionStartedAt: performance.now(),
  };
  renderAfoqtOfficialQuestion();
  scrollAfoqtToTop();
}

function renderAfoqtOfficialQuestion() {
  const run = afoqtOfficialRun;
  if (!run || run.complete) return renderAfoqtOfficialSummary();
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const previous = run.answers[run.answers.length - 1];
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">Local Source-Locked Sample</div>
      <h1>${escapeHtml(question.section_label)}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current official sample run">
      ${metricCard("Question", `${run.index + 1}/${run.questions.length}`, "tap an answer to advance")}
      ${metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${metricCard("Session streak", run.streak, "consecutive correct")}
      ${metricCard("Source page", question.source_page || "", "local material")}
    </section>
    <section class="afoqt-layout ${question.image ? "afoqt-official-layout" : ""}">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head"><span>${escapeHtml(question.section_label)}</span><strong>Official legacy sample</strong></div>
        <h2 class="afoqt-prompt">${escapeHtml(question.prompt)}</h2>
        ${question.image ? `
          <figure class="afoqt-official-figure">
            <img src="${escapeHtml(question.image)}" alt="${escapeHtml(question.image_alt || question.section_label)}">
          </figure>
        ` : ""}
        <div class="afoqt-choices" aria-label="Answer choices">
          ${Object.entries(question.choices).map(([letter, text]) => `
            <button onclick="submitAfoqtOfficialChoice('${letter}')" ${run.locked ? "disabled" : ""}>
              <span>${letter}</span><strong>${escapeHtml(text)}</strong>
            </button>
          `).join("")}
        </div>
        ${run.locked ? `<div class="afoqt-feedback">Checking answer...</div>` : ""}
        ${run.error ? `<div class="afoqt-feedback bad"><strong>${escapeHtml(run.error)}</strong></div>` : ""}
        ${previous ? renderAfoqtOfficialResponse(previous, "Previous response") : ""}
      </article>
      <aside class="afoqt-side-panel">
        <h2>Source discipline</h2>
        <p>Locally supplied samples are for familiarity and diagnostics, not score prediction.</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${run.questions.map((item, index) => afoqtOfficialRunDot(item, index)).join("")}
        </div>
        <button class="secondary" onclick="finishAfoqtOfficialRun()">End and review</button>
        <a class="text-command" href="/afoqt/official-samples">Official samples menu</a>
      </aside>
    </section>
  `, true);
}

async function submitAfoqtOfficialChoice(choice) {
  const run = afoqtOfficialRun;
  if (!run || run.complete || run.locked) return;
  const question = run.questions[run.index];
  const responseSeconds = Math.max(0, (performance.now() - run.questionStartedAt) / 1000);
  run.locked = true;
  run.error = "";
  renderAfoqtOfficialQuestion();
  try {
    const result = await api("/api/afoqt/official-samples/answer", {
      question_id: question.id,
      choice,
      mode: run.section,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The answer could not be checked.");
    if (afoqtOfficialRun !== run || run.complete) return;
    afoqtOfficialProgress = result.progress || afoqtOfficialProgress;
    afoqtOfficialDiagnostics = result.diagnostics || afoqtOfficialDiagnostics;
    const answer = {
      question_id: question.id,
      choices: question.choices,
      image: question.image || "",
      image_alt: question.image_alt || "",
      correct: Boolean(result.correct),
      response_seconds: responseSeconds,
      ...result,
    };
    run.answers.push(answer);
    saveAfoqtAnswer("official_legacy", run.section, answer, {
      item_label: `${question.section_label} | ${question.id}`,
    });
    if (result.correct) {
      run.correct += 1;
      run.streak += 1;
    } else {
      run.streak = 0;
    }
    run.index += 1;
    run.locked = false;
    if (run.index >= run.questions.length) finishAfoqtOfficialRun();
    else {
      run.questionStartedAt = performance.now();
      renderAfoqtOfficialQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (afoqtOfficialRun !== run || run.complete) return;
    run.locked = false;
    run.error = error.message || "The answer could not be checked.";
    renderAfoqtOfficialQuestion();
  }
}

function renderAfoqtOfficialResponse(answer, label) {
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)} | ${escapeHtml(answer.section_label)}</div>
      <strong>${answer.correct ? "Correct" : "Incorrect"}: ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</strong>
      <p><strong>Q:</strong> ${escapeHtml(answer.prompt)}</p>
      <p><strong>You chose:</strong> ${escapeHtml(answer.selected_choice)}. ${escapeHtml(answer.selected_answer)}</p>
      <p><strong>Correct answer:</strong> ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</p>
      <p>${escapeHtml(answer.explanation)}</p>
      <p><strong>Source:</strong> local material. No vocabulary mastery change from this sample.</p>
    </div>
  `;
}

function afoqtOfficialRunDot(question, index) {
  const answer = afoqtOfficialRun.answers.find((item) => item.question_id === question.id);
  const state = answer ? (answer.correct ? "correct" : "wrong") : index === afoqtOfficialRun.index ? "current" : "";
  return `<span class="${state}" title="Question ${index + 1}">${index + 1}</span>`;
}

function finishAfoqtOfficialRun() {
  if (!afoqtOfficialRun) return;
  afoqtOfficialRun.complete = true;
  afoqtOfficialRun.locked = false;
  renderAfoqtOfficialSummary();
  scrollAfoqtToTop();
}

function buildAfoqtOfficialReviewMarkdown() {
  const run = afoqtOfficialRun;
  if (!run) return "";
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const lines = [
    "# AFOQT Local Sample Review",
    "",
    `Section: ${afoqtOfficialSectionLabel(run.section)}`,
    `Score: ${run.correct}/${answered} (${accuracy}%)`,
    "",
    "## Answer Review",
  ];
  for (const answer of run.answers) {
    lines.push(
      "",
      `### ${answer.correct ? "Correct" : "Missed"}: ${answer.question_id}`,
      `Question: ${answer.prompt}`,
      `I chose: ${answer.selected_choice}. ${answer.selected_answer}`,
      `Correct: ${answer.correct_choice}. ${answer.correct_answer}`,
      `Explanation: ${answer.explanation}`,
      "Source: local material",
    );
  }
  lines.push("", "Please explain any missed concepts and give me a short follow-up drill for this AFOQT section.");
  return lines.join("\n");
}

function downloadAfoqtOfficialReview() {
  const markdown = buildAfoqtOfficialReviewMarkdown();
  if (!markdown) return;
  const blob = new Blob([markdown], {type: "text/markdown;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `afoqt-official-${afoqtOfficialRun.section}-${new Date().toISOString().slice(0, 10)}.md`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function renderAfoqtOfficialSummary() {
  const run = afoqtOfficialRun;
  if (!run) return renderAfoqtOfficialStart();
  const answered = run.answers.length;
  const missed = run.answers.filter((answer) => !answer.correct);
  const correct = run.answers.filter((answer) => answer.correct);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  shell(`
    <header class="module-heading"><div class="eyebrow">AFOQT Local Sample</div><h1>Run complete</h1><p>${escapeHtml(afoqtOfficialSectionLabel(run.section))}</p></header>
    <section class="stats-overview">
      ${metricCard("Correct", run.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "official sample")}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Unanswered", Math.max(0, run.questions.length - answered), "not counted")}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderAfoqtOfficialResponse(last, "Last response")}</section>` : ""}
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">After-action review</div><h2>${missed.length ? "Missed official samples" : "No missed samples"}</h2></div></div>
      ${missed.length ? missed.map((answer) => renderAfoqtOfficialResponse(answer, "Missed sample")).join("") : `<p class="afoqt-practice-notice">Every submitted official sample was correct.</p>`}
    </section>
    ${correct.length ? `
      <section class="afoqt-review">
        <div class="section-heading"><div><div class="eyebrow">Reinforcement</div><h2>Correct official samples</h2></div></div>
        ${correct.map((answer) => renderAfoqtOfficialResponse(answer, "Correct sample")).join("")}
      </section>
    ` : ""}
    <div class="afoqt-summary-actions">
      <button onclick="startAfoqtOfficialRun('${escapeHtml(run.section)}')">Run this section again</button>
      <button onclick="downloadAfoqtOfficialReview()">Export review for ChatGPT</button>
      <button class="secondary" onclick="renderAfoqtOfficialSamples()">Official samples menu</button>
    </div>
  `, true);
}

async function renderAfoqtVerbalAnalogies() {
  cleanupAfoqtTimer();
  afoqtRun = null;
  afoqtRelationshipRun = null;
  await loadAfoqtAnalogies();
  renderAfoqtStart();
}

function renderAfoqtStart() {
  const counts = afoqtProgressCounts();
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Verbal</div>
      <h1>Verbal Analogies</h1>
      <p>Identify the relationship in the first word pair, then choose the pair that follows the same relationship and direction.</p>
    </header>
    <section class="stats-overview" aria-label="Verbal Analogies progress">
      ${metricCard("Currently correct", `${counts.currentlyCorrect}/${afoqtQuestions.length}`, "latest result per item")}
      ${metricCard("Encountered", `${counts.encountered}/${afoqtQuestions.length}`, "questions attempted")}
      ${metricCard("Official pace", "19.2 sec", "per question on average")}
      ${metricCard("Active questions", afoqtQuestions.length, `${Math.floor(afoqtQuestions.length / 25)} official-length sets`)}
      ${metricCard("Deck coverage", `${afoqtDeckCoverage.represented_words || 0}/${afoqtDeckCoverage.total_words || 0}`, "words meaningfully tested")}
      ${metricCard("Verified expansion", afoqtCandidateSummary.verified_candidates || 0, `${afoqtCandidateSummary.verified_coverage || 0} deck words covered`)}
      ${metricCard("Candidate coverage", `${afoqtCandidateSummary.candidate_coverage || 0}/${afoqtCandidateSummary.candidate_records || 0}`, "safe synonym or antonym metadata")}
      ${metricCard("Synonym coverage", afoqtDeckCoverage.synonym_covered_words || 0, `${afoqtCandidateSummary.candidate_synonym_coverage || 0} candidate words`)}
      ${metricCard("Antonym coverage", afoqtDeckCoverage.antonym_covered_words || 0, `${afoqtCandidateSummary.candidate_antonym_coverage || 0} candidate words`)}
      ${metricCard("Uncovered words", afoqtDeckCoverage.uncovered_words || 0, `${afoqtCandidateSummary.rejected_candidates || 0} need manual curation`)}
      ${metricCard("Weak/due uncovered", afoqtDeckCoverage.weak_due_uncovered_words || 0, "not yet in active analogies")}
    </section>
    ${renderAfoqtSavedAnswerPanel("verbal_analogies")}
    <section class="afoqt-start-grid">
      <article>
        <div class="eyebrow">Study drill</div>
        <h2>10 questions, untimed</h2>
        <p>Prioritizes deck-linked questions so every response can reinforce Word Game vocabulary.</p>
        <button onclick="startAfoqtRun('study')">Start study drill</button>
      </article>
      <article>
        <div class="eyebrow">Section simulation</div>
        <h2>${afoqtSectionFormat.question_count || 25} questions, ${afoqtSectionFormat.minutes || 8} minutes</h2>
        <p>Answer continuously under the official section limit, then review misses at the end.</p>
        <button onclick="startAfoqtRun('timed')">Start timed section</button>
      </article>
      <article>
        <div class="eyebrow">Adaptive drill</div>
        <h2>10 targeted questions, untimed</h2>
        <p>Prioritizes weak relationship types and analogy terms you explicitly added to Word Game, with mixed questions retained.</p>
        <button onclick="startAfoqtRun('targeted')">Target weak relationships</button>
      </article>
      <article>
        <div class="eyebrow">Stem training</div>
        <h2>20 relationship recognitions</h2>
        <p>Name the stem relationship before any analogy choices appear.</p>
        <button onclick="startAfoqtRelationshipRun('relationship_recognition')">Relationship Recognition</button>
      </article>
      <article>
        <div class="eyebrow">Contrast drill</div>
        <h2>20 same-or-opposite decisions</h2>
        <p>Fast practice separating synonym pairs from antonym pairs.</p>
        <button onclick="startAfoqtRelationshipRun('synonym_antonym')">Synonym vs Antonym</button>
      </article>
      <article>
        <div class="eyebrow">Public snapshot</div>
        <h2>Source-locked samples not included</h2>
        <p>The 250 original Verbal Analogies questions remain fully active.</p>
        <button disabled>Not available</button>
      </article>
    </section>
    <p class="afoqt-practice-notice">Correct analogies give quarter-credit to deck words in the prompt and correct pair. Misses record exposure only. Only audited one-best-answer analogies are active. Other deck words are routed to Word Knowledge, precision drills, roots, or manual curation.</p>
    ${renderAfoqtLifetimeDiagnostics()}
    <p class="afoqt-practice-notice">${escapeHtml(afoqtSectionFormat.practice_notice || "Original unofficial practice; no operational test questions are used.")}</p>
    <a class="text-command" href="/afoqt">Back to AFOQT Practice</a>
  `, true);
}

function renderAfoqtLifetimeDiagnostics() {
  const relationships = afoqtDiagnostics.by_relationship || [];
  const focused = afoqtRelationshipDiagnostics;
  if (!relationships.length && !focused.answered) {
    return `<p class="afoqt-practice-notice">Relationship diagnostics will appear after you answer analogy questions.</p>`;
  }
  const weakest = relationships.slice(0, 5);
  const confusions = (afoqtDiagnostics.confusions || []).slice(0, 4);
  return `
    <section class="afoqt-diagnostics">
      <div class="section-heading">
        <div><div class="eyebrow">Lifetime diagnostics</div><h2>Relationship accuracy</h2></div>
      </div>
      <div class="afoqt-diagnostic-grid">
        ${weakest.map((item) => `
          <article>
            <strong>${escapeHtml(formatAfoqtRelation(item.relation_type))}</strong>
            <span>${item.correct}/${item.answered} correct | ${item.accuracy}%</span>
          </article>
        `).join("")}
      </div>
      ${confusions.length ? `
        <div class="afoqt-confusion-list">
          <strong>Most frequent confusions</strong>
          ${confusions.map((item) => `<p>${item.count}x ${escapeHtml(formatAfoqtRelation(item.correct_relation))} mistaken for ${escapeHtml(formatAfoqtRelation(item.selected_relation))}</p>`).join("")}
        </div>
      ` : ""}
      <div class="afoqt-diagnostic-grid">
        <article><strong>Focused drills</strong><span>${focused.answered || 0} answered</span></article>
        <article><strong>Synonym accuracy</strong><span>${focused.synonym_accuracy || 0}%</span></article>
        <article><strong>Antonym accuracy</strong><span>${focused.antonym_accuracy || 0}%</span></article>
        <article><strong>Same as opposite</strong><span>${focused.synonym_mistaken_for_antonym || 0} misses</span></article>
        <article><strong>Opposite as same</strong><span>${focused.antonym_mistaken_for_synonym || 0} misses</span></article>
        <article><strong>Later full misses</strong><span>${focused.later_full_analogy_misses || 0}</span></article>
      </div>
      ${focused.answered ? `
        <div class="afoqt-confusion-list">
          <strong>Focused recommendation</strong>
          <p>${escapeHtml(focused.pattern_diagnosis || "")}</p>
          <p>${escapeHtml(focused.recommended_drill || "")}</p>
        </div>
      ` : ""}
    </section>
  `;
}

async function startAfoqtRelationshipRun(mode) {
  cleanupAfoqtTimer();
  await loadAfoqtAnalogies();
  const contrast = mode === "synonym_antonym";
  const eligible = contrast
    ? afoqtQuestions.filter((question) => question.synonym_antonym_eligible)
    : [...afoqtQuestions];
  const drillProgress = contrast ? afoqtSynonymAntonymProgress : afoqtRelationshipProgress;
  const weakFirst = buildAfoqtRelationshipPool(eligible, drillProgress, 20);
  afoqtRelationshipRun = {
    mode,
    questions: weakFirst.slice(0, Math.min(20, weakFirst.length)),
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    locked: false,
    error: "",
    questionStartedAt: performance.now(),
    complete: false,
  };
  renderAfoqtRelationshipQuestion();
  scrollAfoqtToTop();
}

function buildAfoqtRelationshipPool(eligible, progress, count) {
  const unseen = shuffleAfoqtQuestions(
    eligible.filter((question) => !Number(progress[question.id]?.attempts || 0)),
  );
  const missed = shuffleAfoqtQuestions(
    eligible.filter((question) => Number(progress[question.id]?.attempts || 0) > 0 && !progress[question.id]?.last_correct),
  ).sort((left, right) => Number(progress[right.id]?.wrong || 0) - Number(progress[left.id]?.wrong || 0));
  const practiced = shuffleAfoqtQuestions(
    eligible.filter((question) => Number(progress[question.id]?.attempts || 0) > 0 && progress[question.id]?.last_correct),
  ).sort((left, right) => Number(progress[left.id]?.attempts || 0) - Number(progress[right.id]?.attempts || 0));
  const selected = [];
  const selectedIds = new Set();
  const add = (items, limit) => {
    for (const item of items) {
      if (selectedIds.has(item.id)) continue;
      selected.push(item);
      selectedIds.add(item.id);
      if (selected.length >= limit) break;
    }
  };
  add(unseen, Math.min(count, 12));
  add(missed, Math.min(count, selected.length + 6));
  add(unseen, count);
  add(practiced, count);
  add(shuffleAfoqtQuestions([...eligible]), count);
  return selected.slice(0, count);
}

function afoqtRelationshipRunTitle() {
  return afoqtRelationshipRun?.mode === "synonym_antonym"
    ? "Synonym vs Antonym"
    : "Relationship Recognition";
}

function renderAfoqtRelationshipQuestion() {
  const run = afoqtRelationshipRun;
  if (!run || run.complete) {
    renderAfoqtRelationshipSummary();
    return;
  }
  const question = run.questions[run.index];
  const answered = run.answers.length;
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const choices = run.mode === "synonym_antonym"
    ? [
        {value: "synonym", label: "Same meaning"},
        {value: "antonym", label: "Opposite meaning"},
      ]
    : afoqtRelationshipChoices;
  const stem = (question.stem_pair || []).map((word) => String(word).toUpperCase());
  const previous = run.answers[run.answers.length - 1];
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">AFOQT / GRE Verbal</div>
      <h1>${escapeHtml(afoqtRelationshipRunTitle())}</h1>
      <p>${run.mode === "synonym_antonym" ? "Decide whether the pair means the same thing or opposite things." : "Name the stem relationship before looking at a full analogy."}</p>
    </header>
    <section class="stats-overview" aria-label="Focused relationship run">
      ${metricCard("Item", `${run.index + 1}/${run.questions.length}`, "untimed")}
      ${metricCard("Accuracy", `${accuracy}%`, `${run.correct}/${answered || 0} correct`)}
      ${metricCard("Streak", run.streak, "consecutive correct")}
      ${metricCard("Mode", run.mode === "synonym_antonym" ? "Same / opposite" : "12 relationships", "tap once to advance")}
    </section>
    <section class="afoqt-layout">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head"><span>Stem only</span><strong>Identify the relationship</strong></div>
        <h2 class="afoqt-prompt">${escapeHtml(stem[0] || "")} <span>is to</span> ${escapeHtml(stem[1] || "")}</h2>
        <div class="afoqt-relation-choices ${run.mode === "synonym_antonym" ? "contrast" : ""}" aria-label="Relationship choices">
          ${choices.map((choice) => `
            <button onclick="submitAfoqtRelationship('${escapeHtml(choice.value)}')" ${run.locked ? "disabled" : ""}>
              ${escapeHtml(choice.label)}
            </button>
          `).join("")}
        </div>
        ${run.locked ? `<div class="afoqt-feedback">Checking relationship...</div>` : ""}
        ${run.error ? `<div class="afoqt-feedback bad"><strong>${escapeHtml(run.error)}</strong></div>` : ""}
        ${previous ? renderAfoqtRelationshipResponse(previous, "Previous response") : ""}
      </article>
      <aside class="afoqt-side-panel">
        <h2>First-step habit</h2>
        <p>Say what the first word does to the second. Decide same meaning versus opposite meaning before testing any other relationship.</p>
        <button class="secondary" onclick="finishAfoqtRelationshipRun()">End and review</button>
        <a class="text-command" href="/afoqt/verbal-analogies">Leave this drill</a>
      </aside>
    </section>
  `, true);
}

function renderAfoqtRelationshipResponse(answer, label) {
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)}</div>
      <strong>${escapeHtml(answer.feedback_text)}</strong>
      <p><strong>You chose:</strong> ${escapeHtml(answer.selected_relation_label)}</p>
      ${answer.diagnosis ? `<p><strong>Pattern diagnosis:</strong> ${escapeHtml(answer.diagnosis)}</p>` : ""}
      ${renderAfoqtRelationshipDefinitions(answer.pair_definitions)}
      ${renderAfoqtVocabCredit(answer.vocab_credit)}
    </div>
  `;
}

function renderAfoqtRelationshipDefinitions(terms = []) {
  if (!terms.length) return "";
  return `
    <div class="afoqt-vocab-terms">
      <strong>Pair meanings</strong>
      ${terms.map((term) => `
        <article>
          <div><strong>${escapeHtml(term.word)}</strong><span>${escapeHtml(term.definition)}</span></div>
        </article>
      `).join("")}
    </div>
  `;
}

async function submitAfoqtRelationship(relationship) {
  const run = afoqtRelationshipRun;
  if (!run || run.complete || run.locked) return;
  const question = run.questions[run.index];
  const responseSeconds = Math.max(0, (performance.now() - run.questionStartedAt) / 1000);
  run.locked = true;
  run.error = "";
  renderAfoqtRelationshipQuestion();
  try {
    const result = await api("/api/afoqt/verbal-analogies/relationship-answer", {
      question_id: question.id,
      relationship,
      drill_mode: run.mode,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The relationship could not be checked.");
    if (afoqtRelationshipRun !== run || run.complete) return;
    afoqtRelationshipDiagnostics = result.relationship_diagnostics || afoqtRelationshipDiagnostics;
    const answer = {
      question_id: question.id,
      prompt: question.prompt,
      correct: Boolean(result.correct),
      relation_type: result.relation_type,
      relation_label: result.relation_label,
      recognition_category: result.recognition_category,
      selected_relation_type: result.selected_relation_type,
      selected_relation_label: result.selected_relation_label,
      confusion_type: result.confusion_type,
      diagnosis: result.diagnosis,
      source_words: result.source_words || [],
      pair_definitions: result.pair_definitions || [],
      vocab_terms: result.vocab_terms || [],
      feedback_text: result.feedback_text,
      vocab_credit: result.vocab_credit || [],
      response_seconds: responseSeconds,
    };
    run.answers.push(answer);
    saveAfoqtAnswer("relationship_drill", run.mode, answer, {
      item_label: answer.relation_label || formatAfoqtRelation(answer.relation_type),
    });
    if (result.correct) {
      run.correct += 1;
      run.streak += 1;
    } else {
      run.streak = 0;
    }
    run.index += 1;
    run.locked = false;
    if (run.index >= run.questions.length) finishAfoqtRelationshipRun();
    else {
      run.questionStartedAt = performance.now();
      renderAfoqtRelationshipQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (afoqtRelationshipRun !== run || run.complete) return;
    run.locked = false;
    run.error = error.message || "The relationship could not be checked.";
    renderAfoqtRelationshipQuestion();
  }
}

function finishAfoqtRelationshipRun() {
  if (!afoqtRelationshipRun) return;
  afoqtRelationshipRun.complete = true;
  afoqtRelationshipRun.locked = false;
  renderAfoqtRelationshipSummary();
  scrollAfoqtToTop();
}

function afoqtRelationshipRunPattern() {
  const answers = afoqtRelationshipRun?.answers || [];
  const synonymAsAntonym = answers.filter((item) => item.relation_type === "synonym" && item.selected_relation_type === "antonym").length;
  const antonymAsSynonym = answers.filter((item) => item.relation_type === "antonym" && item.selected_relation_type === "synonym").length;
  const total = synonymAsAntonym + antonymAsSynonym;
  return {
    synonymAsAntonym,
    antonymAsSynonym,
    diagnosis: total
      ? `You made ${total} same-meaning versus opposite-meaning confusion${total === 1 ? "" : "s"}. Identify that contrast before considering any full analogy choices.`
      : "No same-meaning versus opposite-meaning confusion appeared in this run.",
    recommendation: total
      ? "Run Synonym vs Antonym for 20 items, then Target Weak Relationships."
      : "Continue with Relationship Recognition or a full Study Drill.",
  };
}

function renderAfoqtRelationshipSummary() {
  const run = afoqtRelationshipRun;
  if (!run) return renderAfoqtStart();
  const answered = run.answers.length;
  const missed = run.answers.filter((item) => !item.correct);
  const accuracy = answered ? Math.round(run.correct / answered * 100) : 0;
  const last = run.answers[answered - 1];
  const pattern = afoqtRelationshipRunPattern();
  shell(`
    <header class="module-heading"><div class="eyebrow">Focused relationship drill</div><h1>Run complete</h1><p>${escapeHtml(afoqtRelationshipRunTitle())}</p></header>
    <section class="stats-overview">
      ${metricCard("Correct", run.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "relationship identification")}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Unanswered", Math.max(0, run.questions.length - answered), "ended early")}
    </section>
    ${last ? `<section class="afoqt-last-response">${renderAfoqtRelationshipResponse(last, "Last response")}</section>` : ""}
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Pattern diagnosis</div><h2>Same meaning versus opposite meaning</h2></div></div>
      <p>${escapeHtml(pattern.diagnosis)}</p>
      <p><strong>Suggested drill:</strong> ${escapeHtml(pattern.recommendation)}</p>
      <div class="afoqt-diagnostic-grid">
        <article><strong>Synonym as antonym</strong><span>${pattern.synonymAsAntonym}</span></article>
        <article><strong>Antonym as synonym</strong><span>${pattern.antonymAsSynonym}</span></article>
      </div>
    </section>
    <section class="afoqt-review">
      <div class="section-heading"><div><div class="eyebrow">After-action review</div><h2>${missed.length ? "Missed relationships" : "Clean run"}</h2></div></div>
      ${missed.length ? missed.map((item) => renderAfoqtRelationshipResponse(item, "Missed relationship")).join("") : `<p class="afoqt-practice-notice">Every submitted relationship was correct.</p>`}
    </section>
    <div class="afoqt-summary-actions">
      <button onclick="startAfoqtRelationshipRun('${escapeHtml(run.mode)}')">Run another ${escapeHtml(afoqtRelationshipRunTitle())}</button>
      <button class="secondary" onclick="renderAfoqtVerbalAnalogies()">Verbal Analogies menu</button>
    </div>
  `, true);
}

function startAfoqtRun(mode) {
  cleanupAfoqtTimer();
  const timed = mode === "timed";
  const targeted = mode === "targeted";
  const official = mode === "official";
  const questionCount = official
    ? afoqtOfficialAnalogyIds.length
    : timed
    ? Number(afoqtSectionFormat.question_count || 25)
    : 10;
  const targetedSet = new Set(afoqtTargetedQuestionIds);
  const source = official
    ? afoqtOfficialAnalogyIds
        .map((id) => afoqtQuestions.find((question) => question.id === id))
        .filter(Boolean)
    : targeted
    ? afoqtTargetedQuestionIds
        .map((id) => afoqtQuestions.find((question) => question.id === id))
        .filter(Boolean)
    : timed
      ? shuffleAfoqtQuestions([...afoqtQuestions])
      : [
          ...shuffleAfoqtQuestions(afoqtQuestions.filter((question) => Number(question.vocab_credit_count || 0) > 0)),
          ...shuffleAfoqtQuestions(afoqtQuestions.filter((question) => Number(question.vocab_credit_count || 0) === 0)),
        ];
  if (targeted && source.length < questionCount) {
    source.push(...shuffleAfoqtQuestions(afoqtQuestions.filter((question) => !targetedSet.has(question.id))));
  }
  const pool = source.slice(0, questionCount);
  afoqtRun = {
    mode: official ? "official" : timed ? "timed" : targeted ? "targeted" : "study",
    questions: pool,
    index: 0,
    answers: [],
    correct: 0,
    streak: 0,
    feedback: null,
    locked: false,
    questionStartedAt: performance.now(),
    deadline: timed ? Date.now() + Number(afoqtSectionFormat.seconds || 480) * 1000 : 0,
    complete: false,
    timedOut: false,
  };
  if (timed) {
    afoqtTimerId = window.setInterval(tickAfoqtTimer, 250);
  }
  renderAfoqtQuestion();
  scrollAfoqtToTop();
}

function shuffleAfoqtQuestions(items) {
  for (let index = items.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(Math.random() * (index + 1));
    [items[index], items[swapIndex]] = [items[swapIndex], items[index]];
  }
  return items;
}

function tickAfoqtTimer() {
  if (!afoqtRun || afoqtRun.mode !== "timed" || afoqtRun.complete) {
    cleanupAfoqtTimer();
    return;
  }
  const remaining = Math.max(0, Math.ceil((afoqtRun.deadline - Date.now()) / 1000));
  const timer = document.querySelector("#afoqt-timer");
  if (timer) timer.textContent = formatAfoqtTime(remaining);
  if (remaining <= 0 && !afoqtRun.locked) finishAfoqtRun(true);
}

function formatAfoqtTime(seconds) {
  const safe = Math.max(0, Number(seconds || 0));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

function formatAfoqtRelation(value) {
  if (afoqtRelationLabels[value]) return afoqtRelationLabels[value];
  return String(value || "other")
    .split("_")
    .map((part) => part ? part[0].toUpperCase() + part.slice(1) : "")
    .join(" ");
}

function renderAfoqtQuestion() {
  if (!afoqtRun || afoqtRun.complete) {
    renderAfoqtSummary();
    return;
  }
  const question = afoqtRun.questions[afoqtRun.index];
  const answered = afoqtRun.answers.length;
  const accuracy = answered ? Math.round(afoqtRun.correct / answered * 100) : 0;
  const remaining = afoqtRun.mode === "timed"
    ? Math.max(0, Math.ceil((afoqtRun.deadline - Date.now()) / 1000))
    : 0;
  shell(`
    <header class="module-heading afoqt-run-heading">
      <div class="eyebrow">AFOQT Verbal Analogies</div>
      <h1>${afoqtRun.mode === "official" ? "Official five-question sample" : afoqtRun.mode === "timed" ? "Timed section" : afoqtRun.mode === "targeted" ? "Target weak relationships" : "Study drill"}</h1>
    </header>
    <section class="stats-overview afoqt-run-overview" aria-label="Current run">
      ${metricCard("Question", `${afoqtRun.index + 1}/${afoqtRun.questions.length}`, "one answer per item")}
      ${metricCard("Accuracy", `${accuracy}%`, `${afoqtRun.correct}/${answered || 0} correct`)}
      ${metricCard("Session streak", afoqtRun.streak, "consecutive correct")}
      <article class="metric-card"><span>Time</span><strong id="afoqt-timer">${afoqtRun.mode === "timed" ? formatAfoqtTime(remaining) : "Untimed"}</strong><small>${afoqtRun.mode === "timed" ? "19.2 seconds per item" : "explanations enabled"}</small></article>
    </section>
    <section class="afoqt-layout">
      <article class="afoqt-practice-panel">
        <div class="afoqt-question-head">
          <span>${escapeHtml(question.difficulty)}</span>
          <strong>Choose the matching relationship</strong>
        </div>
        <h2 class="afoqt-prompt">${escapeHtml(question.prompt)}</h2>
        <div class="afoqt-choices" aria-label="Answer choices">
          ${Object.entries(question.choices).map(([letter, text]) => `
            <button class="${afoqtChoiceClass(letter)}" onclick="submitAfoqtChoice('${letter}')" ${afoqtRun.feedback || afoqtRun.locked ? "disabled" : ""}>
              <span>${letter}</span><strong>${escapeHtml(text)}</strong>
            </button>
          `).join("")}
        </div>
        ${renderAfoqtFeedback()}
      </article>
      <aside class="afoqt-side-panel">
        <h2>${afoqtRun.mode === "timed" ? "Section pace" : "Relationship method"}</h2>
        <p>${afoqtRun.mode === "timed"
          ? "Keep moving. If a relationship is unclear, choose the best directional match and continue. Explanations appear after the section."
          : "State the first relationship as a short sentence, preserve its direction, then test that sentence against every option."}</p>
        <div class="afoqt-run-dots" aria-label="Run progress">
          ${afoqtRun.questions.map((item, index) => afoqtRunDot(item, index)).join("")}
        </div>
        <button class="secondary" onclick="finishAfoqtRun(false)">End and review</button>
        <a class="text-command" href="/afoqt/verbal-analogies">Leave this run</a>
      </aside>
    </section>
  `, true);
}

function afoqtChoiceClass(letter) {
  const feedback = afoqtRun?.feedback;
  if (!feedback || feedback.message) return "";
  if (letter === feedback.correct_choice) return "correct";
  if (letter === feedback.selected_choice) return "wrong";
  return "";
}

function renderAfoqtFeedback() {
  const feedback = afoqtRun?.feedback;
  const previous = afoqtRun?.mode !== "timed"
    ? afoqtRun.answers[afoqtRun.answers.length - 1]
    : null;
  const checking = afoqtRun?.locked
    ? `<div class="afoqt-feedback">Checking answer...</div>`
    : "";
  if (feedback?.message) {
    return `
      <div class="afoqt-feedback bad">
        <strong>${escapeHtml(feedback.message)}</strong>
        <button onclick="clearAfoqtFeedbackError()">Try this question again</button>
      </div>
      ${previous ? renderAfoqtResponse(previous, "Previous response") : ""}
    `;
  }
  return `${checking}${previous ? renderAfoqtResponse(previous, "Previous response") : ""}`;
}

function renderAfoqtResponse(answer, label) {
  const result = answer.correct ? "Correct" : "Wrong";
  const choiceLine = answer.correct
    ? `Answer: ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}`
    : `You chose: ${escapeHtml(answer.selected_choice)}. ${escapeHtml(answer.selected_answer)}`;
  const correction = answer.correct
    ? ""
    : `<p><strong>Correct answer: ${escapeHtml(answer.correct_choice)}. ${escapeHtml(answer.correct_answer)}</strong></p>`;
  return `
    <div class="afoqt-feedback ${answer.correct ? "good" : "bad"}">
      <div class="eyebrow">${escapeHtml(label)}</div>
      <strong>${result}. Q: ${escapeHtml(answer.prompt)}</strong>
      <p>${choiceLine}</p>
      ${correction}
      <p><strong>Relationship:</strong> ${escapeHtml(answer.relation_label || formatAfoqtRelation(answer.relation_type))} | ${escapeHtml(answer.relation_template || "")}</p>
      <p>${escapeHtml(answer.explanation)}</p>
      ${answer.diagnosis ? `<p><strong>Why the choice missed:</strong> ${escapeHtml(answer.diagnosis)}</p>` : ""}
      ${renderAfoqtVocabCredit(answer.vocab_credit)}
      ${renderAfoqtVocabTerms(answer)}
    </div>
  `;
}

function renderAfoqtVocabCredit(credits = []) {
  if (!credits.length) return `<p><strong>Vocabulary credit:</strong> No Word Game deck terms were eligible in this response.</p>`;
  return `
    <div class="afoqt-vocab-credit">
      <strong>Vocabulary credit</strong>
      ${credits.map((credit) => {
        const points = Number(credit.points || 0);
        const label = credit.credit_type === "partial_vocab_rep"
          ? `+${Number(credit.points || 0).toFixed(2)} partial credit`
          : credit.credit_type === "full_vocab_rep"
            ? points > 0
              ? `+${points.toFixed(2)} full credit`
              : "full miss recorded; scheduled for review"
            : "exposure only";
        return `<p><strong>${escapeHtml(credit.word)}</strong>: ${escapeHtml(label)}</p>`;
      }).join("")}
    </div>
  `;
}

function renderAfoqtVocabTerms(answer) {
  const terms = answer.vocab_terms || [];
  if (!terms.length) return "";
  return `
    <div class="afoqt-vocab-terms">
      <strong>Terms worth knowing</strong>
      ${terms.map((term) => `
        <article>
          <div><strong>${escapeHtml(term.word)}</strong><span>${escapeHtml(term.definition)}</span></div>
          <button type="button" onclick="addAfoqtVocab('${escapeHtml(answer.question_id)}', '${encodeURIComponent(term.word)}', this)">I did not know this word</button>
        </article>
      `).join("")}
    </div>
  `;
}

async function addAfoqtVocab(questionId, encodedWord, button) {
  if (button) {
    button.disabled = true;
    button.textContent = "Adding...";
  }
  try {
    const result = await api("/api/afoqt/verbal-analogies/add-vocab", {
      question_id: questionId,
      word: decodeURIComponent(encodedWord),
    });
    if (!result.ok) throw new Error(result.message || "The term could not be added.");
    if (button) button.textContent = result.added ? "Added and marked for review" : "Marked for review";
  } catch (error) {
    if (button) {
      button.disabled = false;
      button.textContent = error.message || "Try again";
    }
  }
}

function afoqtRunDot(question, index) {
  const answer = afoqtRun.answers.find((item) => item.question_id === question.id);
  const state = answer ? (answer.correct ? "correct" : "wrong") : index === afoqtRun.index ? "current" : "";
  return `<span class="${state}" title="Question ${index + 1}">${index + 1}</span>`;
}

function clearAfoqtFeedbackError() {
  if (!afoqtRun || !afoqtRun.feedback?.message) return;
  afoqtRun.feedback = null;
  afoqtRun.questionStartedAt = performance.now();
  renderAfoqtQuestion();
}

async function submitAfoqtChoice(choice) {
  if (!afoqtRun || afoqtRun.complete || afoqtRun.locked || afoqtRun.feedback) return;
  const run = afoqtRun;
  const question = afoqtRun.questions[afoqtRun.index];
  const responseSeconds = Math.max(0, (performance.now() - afoqtRun.questionStartedAt) / 1000);
  afoqtRun.locked = true;
  renderAfoqtQuestion();
  try {
    const result = await api("/api/afoqt/verbal-analogies/answer", {
      question_id: question.id,
      choice,
      mode: afoqtRun.mode,
      response_seconds: responseSeconds,
    });
    if (!result.ok) throw new Error(result.message || "The answer could not be checked.");
    afoqtProgress = result.progress || afoqtProgress;
    afoqtDiagnostics = result.diagnostics || afoqtDiagnostics;
    if (afoqtRun !== run || run.complete) return;
    const answer = {
      question_id: question.id,
      prompt: question.prompt,
      selected_choice: choice,
      selected_answer: question.choices[choice],
      correct: Boolean(result.correct),
      correct_choice: result.correct_choice,
      correct_answer: result.correct_answer,
      relation_type: result.relation_type,
      relation_label: result.relation_label,
      relation_template: result.relation_template,
      relation_direction: result.relation_direction,
      selected_relation_type: result.selected_relation_type,
      selected_relation_label: result.selected_relation_label,
      selected_relation_template: result.selected_relation_template,
      confusion_type: result.confusion_type,
      diagnosis: result.diagnosis,
      vocab_terms: result.vocab_terms || [],
      vocab_credit: result.vocab_credit || [],
      response_seconds: responseSeconds,
      explanation: result.explanation,
    };
    afoqtRun.answers.push(answer);
    saveAfoqtAnswer("verbal_analogies", afoqtRun.mode, answer, {
      item_label: answer.relation_label || formatAfoqtRelation(answer.relation_type),
    });
    if (result.correct) {
      afoqtRun.correct += 1;
      afoqtRun.streak += 1;
    } else {
      afoqtRun.streak = 0;
    }
    afoqtRun.locked = false;
    afoqtRun.feedback = null;
    afoqtRun.index += 1;
    if (afoqtRun.index >= afoqtRun.questions.length) {
      finishAfoqtRun(false);
    } else {
      afoqtRun.questionStartedAt = performance.now();
      renderAfoqtQuestion();
      scrollAfoqtToTop();
    }
  } catch (error) {
    if (afoqtRun !== run || run.complete) return;
    afoqtRun.locked = false;
    afoqtRun.feedback = { message: error.message || "The answer could not be checked." };
    renderAfoqtQuestion();
  }
}

function finishAfoqtRun(timedOut = false) {
  if (!afoqtRun) return;
  cleanupAfoqtTimer();
  afoqtRun.complete = true;
  afoqtRun.timedOut = Boolean(timedOut);
  afoqtRun.locked = false;
  renderAfoqtSummary();
  scrollAfoqtToTop();
}

function renderAfoqtSummary() {
  if (!afoqtRun) {
    renderAfoqtStart();
    return;
  }
  const answered = afoqtRun.answers.length;
  const missed = afoqtRun.answers.filter((item) => !item.correct);
  const lastAnswer = afoqtRun.answers[afoqtRun.answers.length - 1];
  const unanswered = Math.max(0, afoqtRun.questions.length - answered);
  const accuracy = answered ? Math.round(afoqtRun.correct / answered * 100) : 0;
  const averageSeconds = answered
    ? Math.round(afoqtRun.answers.reduce((total, item) => total + Number(item.response_seconds || 0), 0) / answered * 10) / 10
    : 0;
  const correctAnswers = afoqtRun.answers.filter((item) => item.correct);
  const relationshipStats = afoqtRunRelationshipStats();
  const confusions = afoqtRunConfusions();
  const pattern = afoqtRunPatternDiagnosis();
  const reviewHeading = missed.length
    ? "Missed relationships"
    : unanswered
      ? "No misses among answered questions"
      : "Clean run";
  shell(`
    <header class="module-heading">
      <div class="eyebrow">AFOQT Verbal Analogies</div>
      <h1>${afoqtRun.timedOut ? "Time expired" : "Run complete"}</h1>
      <p>${afoqtRun.mode === "timed" ? "Official-length section simulation" : afoqtRun.mode === "targeted" ? "Adaptive weak-relationship drill" : "Untimed study drill"}</p>
    </header>
    <section class="stats-overview" aria-label="Run results">
      ${metricCard("Correct", afoqtRun.correct, `${answered} answered`)}
      ${metricCard("Accuracy", `${accuracy}%`, "answered questions")}
      ${metricCard("Missed", missed.length, "review below")}
      ${metricCard("Unanswered", unanswered, afoqtRun.timedOut ? "time limit reached" : "ended early")}
      ${metricCard("Average response", `${averageSeconds}s`, "submitted answers")}
    </section>
    ${lastAnswer ? `
      <section class="afoqt-last-response">
        ${renderAfoqtResponse(lastAnswer, "Last response")}
      </section>
    ` : ""}
    <section class="afoqt-diagnostics">
      <div class="section-heading">
        <div><div class="eyebrow">Weakness summary</div><h2>Relationships this run</h2></div>
      </div>
      <div class="afoqt-diagnostic-grid">
        ${relationshipStats.map((item) => `
          <article>
            <strong>${escapeHtml(item.label)}</strong>
            <span>${item.correct}/${item.answered} correct | ${item.accuracy}%</span>
          </article>
        `).join("") || "<p>No answered relationships yet.</p>"}
      </div>
      ${confusions.length ? `
        <div class="afoqt-confusion-list">
          <strong>Confusion patterns this run</strong>
          ${confusions.map((item) => `<p>${item.count}x ${escapeHtml(item.label)}</p>`).join("")}
        </div>
      ` : ""}
    </section>
    <section class="afoqt-diagnostics">
      <div class="section-heading"><div><div class="eyebrow">Pattern diagnosis</div><h2>Recommended next drill</h2></div></div>
      <p>${escapeHtml(pattern.diagnosis)}</p>
      <p><strong>Suggested drill:</strong> ${escapeHtml(pattern.recommendation)}</p>
    </section>
    <section class="afoqt-review">
      <div class="section-heading">
        <div><div class="eyebrow">After-action review</div><h2>${reviewHeading}</h2></div>
      </div>
      ${missed.length
        ? missed.map((item) => renderAfoqtResponse(item, "Missed relationship")).join("")
        : unanswered
          ? `<p class="afoqt-practice-notice">Every submitted answer was correct. ${unanswered} question${unanswered === 1 ? " was" : "s were"} left unanswered.</p>`
          : `<p class="afoqt-practice-notice">Every analogy was answered correctly.</p>`}
    </section>
    <section class="afoqt-review">
      <div class="section-heading">
        <div><div class="eyebrow">Reinforced patterns</div><h2>Correct relationships</h2></div>
      </div>
      ${correctAnswers.length
        ? correctAnswers.map((item) => `
          <article>
            <h3>${escapeHtml(item.prompt)}</h3>
            <p><strong>${escapeHtml(item.correct_choice)}. ${escapeHtml(item.correct_answer)}</strong></p>
            <p>${escapeHtml(item.relation_label || formatAfoqtRelation(item.relation_type))} | ${escapeHtml(item.relation_template || "")}</p>
            <p>${escapeHtml(item.explanation)}</p>
          </article>
        `).join("")
        : `<p class="afoqt-practice-notice">No correct relationships in this run yet.</p>`}
    </section>
    <div class="afoqt-summary-actions">
      <button onclick="exportAfoqtReview()">Export review for ChatGPT</button>
      <button onclick="startAfoqtRun('${afoqtRun.mode}')">Run another ${afoqtRun.mode === "timed" ? "timed section" : afoqtRun.mode === "targeted" ? "targeted drill" : "study drill"}</button>
      <button class="secondary" onclick="renderAfoqtVerbalAnalogies()">Verbal Analogies menu</button>
      <a class="text-command" href="/afoqt">AFOQT overview</a>
    </div>
    <p id="afoqt-export-status" class="afoqt-practice-notice" hidden></p>
  `, true);
}

function afoqtRunRelationshipStats() {
  if (!afoqtRun) return [];
  const totals = {};
  for (const answer of afoqtRun.answers) {
    const key = answer.relation_type || "other";
    const item = totals[key] || {
      relation_type: key,
      label: answer.relation_label || formatAfoqtRelation(key),
      answered: 0,
      correct: 0,
    };
    item.answered += 1;
    if (answer.correct) item.correct += 1;
    totals[key] = item;
  }
  return Object.values(totals)
    .map((item) => ({...item, accuracy: Math.round(item.correct / item.answered * 100)}))
    .sort((left, right) => left.accuracy - right.accuracy || right.answered - left.answered || left.label.localeCompare(right.label));
}

function afoqtRunConfusions() {
  if (!afoqtRun) return [];
  const totals = {};
  for (const answer of afoqtRun.answers.filter((item) => !item.correct && item.confusion_type)) {
    const item = totals[answer.confusion_type] || {
      count: 0,
      label: `${answer.relation_label || formatAfoqtRelation(answer.relation_type)} mistaken for ${answer.selected_relation_label || formatAfoqtRelation(answer.selected_relation_type)}`,
    };
    item.count += 1;
    totals[answer.confusion_type] = item;
  }
  return Object.values(totals).sort((left, right) => right.count - left.count || left.label.localeCompare(right.label));
}

function afoqtRunPatternDiagnosis() {
  const answers = afoqtRun?.answers || [];
  const synonymAsAntonym = answers.filter((item) => item.relation_type === "synonym" && item.selected_relation_type === "antonym").length;
  const antonymAsSynonym = answers.filter((item) => item.relation_type === "antonym" && item.selected_relation_type === "synonym").length;
  const total = synonymAsAntonym + antonymAsSynonym;
  const confusedWords = [...new Set(
    answers
      .filter((item) => !item.correct && ["synonym", "antonym"].includes(item.relation_type))
      .flatMap((item) => (item.vocab_terms || []).map((term) => term.word)),
  )].sort();
  const exposureOnlyWords = [...new Set(
    answers
      .filter((item) => !item.correct)
      .flatMap((item) => (item.vocab_credit || []).filter((credit) => credit.credit_type === "exposure_only").map((credit) => credit.word)),
  )].sort();
  return {
    synonymAsAntonym,
    antonymAsSynonym,
    confusedWords,
    exposureOnlyWords,
    diagnosis: total
      ? `You missed ${total} synonym/antonym item${total === 1 ? "" : "s"} by reversing same meaning and opposite meaning. Identify the stem contrast before reading the answer choices.`
      : "No synonym-versus-antonym reversal appeared in this run. Continue checking relationship direction before selecting an answer.",
    recommendation: total
      ? "Run Synonym vs Antonym for 20 items, then Target Weak Relationships."
      : "Run Relationship Recognition for 20 items, then return to full analogies.",
  };
}

function buildAfoqtReviewMarkdown() {
  if (!afoqtRun) return "";
  const answered = afoqtRun.answers.length;
  const missed = afoqtRun.answers.filter((item) => !item.correct);
  const correct = afoqtRun.answers.filter((item) => item.correct);
  const unanswered = Math.max(0, afoqtRun.questions.length - answered);
  const accuracy = answered ? Math.round(afoqtRun.correct / answered * 100) : 0;
  const pattern = afoqtRunPatternDiagnosis();
  const lines = [
    "# AFOQT Verbal Analogies Review",
    "",
    `- Mode: ${afoqtRun.mode}`,
    `- Correct: ${afoqtRun.correct}`,
    `- Missed: ${missed.length}`,
    `- Unanswered: ${unanswered}`,
    `- Accuracy: ${accuracy}%`,
    "",
    "## Relationship Summary",
    "",
    ...afoqtRunRelationshipStats().map((item) => `- ${item.label}: ${item.correct}/${item.answered} correct (${item.accuracy}%)`),
    "",
    "## Pattern Diagnosis",
    "",
    pattern.diagnosis,
    "",
    `- Synonym mistaken for antonym: ${pattern.synonymAsAntonym}`,
    `- Antonym mistaken for synonym: ${pattern.antonymAsSynonym}`,
    `- Recommended drill: ${pattern.recommendation}`,
    `- Words to send to Word Game: ${pattern.confusedWords.join(", ") || "None"}`,
    `- Words that received only exposure credit because the question was missed: ${pattern.exposureOnlyWords.join(", ") || "None"}`,
    "",
    "## Missed Relationships",
    "",
  ];
  if (!missed.length) lines.push("None.", "");
  for (const [index, item] of missed.entries()) {
    lines.push(
      `### ${index + 1}. ${item.prompt}`,
      "",
      `- I chose: ${item.selected_choice}. ${item.selected_answer}`,
      `- Correct answer: ${item.correct_choice}. ${item.correct_answer}`,
      `- Correct relationship: ${item.relation_label} | ${item.relation_template}`,
      `- Chosen relationship: ${item.selected_relation_label} | ${item.selected_relation_template}`,
      `- Relationship confused with: ${item.selected_relation_label || formatAfoqtRelation(item.selected_relation_type)}`,
      `- Diagnosis: ${item.diagnosis || "No automatic diagnosis available."}`,
      `- Explanation: ${item.explanation}`,
      `- Recommended drill: ${["synonym", "antonym"].includes(item.relation_type) ? "Synonym vs Antonym" : "Relationship Recognition"}`,
    );
    if ((item.vocab_terms || []).length) {
      lines.push("- Terms worth reviewing:");
      for (const term of item.vocab_terms) lines.push(`  - ${term.word}: ${term.definition}`);
    }
    if ((item.vocab_credit || []).length) {
      lines.push("- Vocabulary credit:");
      for (const credit of item.vocab_credit) {
        lines.push(`  - ${credit.word}: ${credit.credit_type} (${credit.points || 0} points)`);
      }
    }
    const exposureWords = (item.vocab_credit || [])
      .filter((credit) => credit.credit_type === "exposure_only")
      .map((credit) => credit.word);
    lines.push(`- Exposure-only words from this miss: ${exposureWords.join(", ") || "None"}`);
    lines.push("");
  }
  lines.push("## Correct Relationships", "");
  if (!correct.length) lines.push("None.", "");
  for (const item of correct) {
    lines.push(`- ${item.prompt} ${item.correct_choice}. ${item.correct_answer} | ${item.relation_template}`);
    for (const credit of item.vocab_credit || []) {
      lines.push(`  - Vocab: ${credit.word}: ${credit.credit_type} (${credit.points || 0} points)`);
    }
  }
  lines.push("", "## Tutoring Request", "", "Help me understand why I made these relationship confusions. Explain the weakest patterns, quiz me on them, and give short memory aids for unfamiliar terms.");
  return lines.join("\n");
}

async function exportAfoqtReview() {
  const markdown = buildAfoqtReviewMarkdown();
  const status = document.querySelector("#afoqt-export-status");
  let copied = false;
  if (window.isSecureContext && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(markdown);
      copied = true;
    } catch (_error) {}
  }
  if (!copied) {
    const textarea = document.createElement("textarea");
    textarea.value = markdown;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    copied = document.execCommand("copy");
    textarea.remove();
  }
  if (!copied) downloadAfoqtReview(markdown);
  if (status) {
    status.hidden = false;
    status.textContent = copied
      ? "Review copied. Paste it into ChatGPT."
      : "Clipboard access was blocked, so the review was downloaded as a Markdown file.";
  }
}

function downloadAfoqtReview(markdown) {
  const blob = new Blob([markdown], {type: "text/markdown;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `afoqt-analogy-review-${new Date().toISOString().slice(0, 10)}.md`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function cleanupAfoqtTimer() {
  if (afoqtTimerId) {
    window.clearInterval(afoqtTimerId);
    afoqtTimerId = null;
  }
}

function scrollAfoqtToTop() {
  window.scrollTo({ top: 0, behavior: "auto" });
}

async function renderMathMenu() {
  try {
    mathReviewData = await api("/api/math/review");
  } catch (_error) {
    mathReviewData = null;
  }
  const topics = mathReviewData?.topics || [];
  const totals = topics.reduce(
    (total, topic) => ({
      answered: total.answered + Number(topic.answered || 0),
      currentCorrect: total.currentCorrect + Number(topic.current_correct || 0),
      totalProblems: total.totalProblems + Number(topic.total_problems || 0),
      dueReview: total.dueReview + Number(topic.due_review || 0),
    }),
    {answered: 0, currentCorrect: 0, totalProblems: 0, dueReview: 0},
  );
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Codex Study Hub</div>
      <h1>Math Practice</h1>
      <p>Focused math drills with separate topic accuracy, saved answer evidence, and review queues.</p>
    </header>
    <section class="stats-overview math-dashboard-overview" aria-label="Math Practice dashboard">
      ${metricCard("Math answers", totals.answered, "all tracked math attempts")}
      ${metricCard("Currently correct", `${totals.currentCorrect}/${totals.totalProblems}`, "latest result per verified problem")}
      ${metricCard("Wrong-answer review", totals.dueReview, "latest attempt still missed")}
      ${metricCard("Active topics", topics.filter((topic) => topic.available).length, "verified banks")}
    </section>
    <section class="math-dashboard-layout">
      <div>
        <h2 class="section-title">Active Topics</h2>
        <section class="module-grid math-topic-grid" aria-label="Math topics">
          ${renderMathTopicCard("logs", "Logarithms", "Exact-answer laws, powers, fractions, and equations.", "/logs")}
          ${renderMathTopicCard("factorization", "Polynomial Factorization", "Complete factoring with symbolic equivalence checks.", "/factorization")}
          ${renderMathTopicCard("transformations", "Function Transformations", "Algebra 2 graph rules, notation, point maps, and adaptive repair.", "/transformations")}
        </section>
        <h2 class="section-title">Build Queue</h2>
        <section class="module-grid math-topic-grid math-planned-grid" aria-label="Planned math topics">
          ${plannedMathTopics.map((topic) => `
            <article class="module-card pending">
              <span class="module-status">Queued</span>
              <h2>${escapeHtml(topic)}</h2>
              <p>Awaiting a verified question bank and deterministic grading path.</p>
            </article>
          `).join("")}
        </section>
      </div>
      <aside class="math-review-panel">
        <h2>Wrong-Answer Review</h2>
        ${renderMathReviewList(mathReviewData?.review_items || [], "No unresolved math misses yet.")}
        <h2>Saved Answers</h2>
        ${renderMathReviewList(mathReviewData?.recent_answers || [], "No saved math answers yet.")}
      </aside>
    </section>
  `, true);
}

function renderMathTopicCard(topicKey, title, description, href) {
  const summary = mathTopicSummary(topicKey);
  const attempted = Number(summary?.attempted_items || 0);
  const total = Number(summary?.total_problems || 0);
  const currentCorrect = Number(summary?.current_correct || 0);
  const dueReview = Number(summary?.due_review || 0);
  const answered = Number(summary?.answered || 0);
  const accuracy = Number(summary?.accuracy || 0);
  const available = summary?.available !== false;
  return `
    <a class="module-card ${available ? "ready" : "pending"}" href="${href}">
      <span class="module-status">${available ? "Active" : "Unavailable"}</span>
      <h2>${escapeHtml(title)}</h2>
      <p>${escapeHtml(description)}</p>
      <div class="math-topic-metrics">
        <span><strong>${currentCorrect}/${total}</strong> current</span>
        <span><strong>${attempted}</strong> seen</span>
        <span><strong>${dueReview}</strong> review</span>
        <span><strong>${answered ? `${accuracy}%` : "0%"}</strong> accuracy</span>
      </div>
      <strong>${available ? "Open practice" : "Check setup"}</strong>
    </a>
  `;
}

function mathTopicSummary(topicKey) {
  return (mathReviewData?.topics || []).find((topic) => topic.key === topicKey) || null;
}

async function refreshMathReviewData() {
  try {
    mathReviewData = await api("/api/math/review");
  } catch (_error) {}
}

function renderMathReviewList(items, emptyText) {
  if (!items?.length) return `<p class="math-review-empty">${escapeHtml(emptyText)}</p>`;
  return `
    <div class="math-review-list">
      ${items.slice(0, 6).map((item) => `
        <article class="${item.correct ? "correct" : "wrong"}">
          <div>
            <span>${escapeHtml(item.topic_title)} - ${escapeHtml(mathSkillLabel(item))}</span>
            <strong>${formatLogMath(item.prompt || item.problem_id)}</strong>
          </div>
          <p class="math-answer-line">
            <span>Your answer: ${escapeHtml(item.revealed ? "Revealed" : item.student_answer || "not saved")}</span>
            <span>Expected: ${formatLogMath(item.correct_answer || "")}</span>
          </p>
          <a class="text-command" href="${item.route}#problem=${encodeURIComponent(item.problem_id)}">Open problem</a>
        </article>
      `).join("")}
    </div>
  `;
}

function renderTopicAfterAction(topicKey) {
  const summary = mathTopicSummary(topicKey);
  const misses = (mathReviewData?.review_items || []).filter((item) => item.topic_key === topicKey);
  const recent = (mathReviewData?.recent_answers || []).filter((item) => item.topic_key === topicKey);
  if (!summary && !misses.length && !recent.length) return "";
  return `
    <section class="math-after-action" aria-label="Topic after-action review">
      <h2>After-Action Review</h2>
      ${summary ? `
        <div class="math-after-metrics">
          <span><strong>${summary.current_correct}/${summary.total_problems}</strong> current</span>
          <span><strong>${summary.due_review}</strong> review</span>
          <span><strong>${summary.accuracy}%</strong> lifetime</span>
        </div>
      ` : ""}
      <h3>Review Next</h3>
      ${renderMathReviewList(misses.slice(0, 3), "No unresolved misses in this topic.")}
      <h3>Recent Answers</h3>
      ${renderMathReviewList(recent.slice(0, 3), "No saved answers in this topic yet.")}
    </section>
  `;
}

function mathSkillLabel(item) {
  const skill = item?.skill || "";
  return transformationSkillLabel(skill)
    .replace("factor_completely", "Factor completely")
    .replace("evaluate", "Evaluate")
    .replace("solve", "Solve")
    || skill;
}

function requestedProblemIdFromHash() {
  const hash = window.location.hash.replace(/^#/, "");
  if (!hash) return "";
  const params = new URLSearchParams(hash);
  return params.get("problem") || "";
}

async function renderFunctionTransformations() {
  const [data, reviewData] = await Promise.all([
    api("/api/transformations/problems"),
    api("/api/math/review").catch(() => null),
  ]);
  mathReviewData = reviewData;
  transformationProblems = data.problems || [];
  transformationProgress = data.progress || {};
  transformationMode = "verified";
  transformationRunAnswers = [];
  transformationPlanSource = "";
  transformationAdaptiveBusy = false;
  transformationFeedback = null;
  transformationTutor = null;
  const requestedId = requestedProblemIdFromHash();
  const requestedIndex = transformationProblems.findIndex((problem) => problem.id === requestedId);
  const unresolved = transformationProblems.findIndex(
    (problem) => !transformationProgress[problem.id]?.last_correct,
  );
  transformationIndex = requestedIndex >= 0 ? requestedIndex : unresolved >= 0 ? unresolved : 0;
  transformationStartedAt = performance.now();
  renderTransformationQuestion();
}

function renderTransformationQuestion() {
  const problem = transformationProblems[transformationIndex];
  if (!problem) {
    shell(`<section class="placeholder-panel"><h2>Function transformations unavailable</h2><p>No verified problems were loaded.</p></section>`);
    return;
  }
  const values = transformationProblems
    .map((item) => transformationProgress[item.id])
    .filter(Boolean);
  const correctNow = values.filter((item) => item.last_correct).length;
  const attempts = values.reduce((total, item) => total + Number(item.attempts || 0), 0);
  const runCorrect = transformationRunAnswers.filter((item) => item.correct).length;
  const runAnswered = transformationRunAnswers.length;
  const adaptive = transformationMode === "adaptive";
  const letters = ["A", "B", "C", "D"];
  const feedbackClass = transformationFeedback?.correct ? "good" : transformationFeedback ? "bad" : "";
  shell(`
    <header class="module-heading">
      <div class="eyebrow">Algebra 2</div>
      <h1>Function Transformations</h1>
      <p>${adaptive ? `Adaptive reinforcement planned from recorded weak skills. ${escapeHtml(transformationPlanSource)}` : "Read inside changes inversely for horizontal movement. Outside changes act directly on outputs."}</p>
    </header>
    <section class="stats-overview" aria-label="Function transformation progress">
      ${metricCard(adaptive ? "Run correct" : "Currently correct", adaptive ? `${runCorrect}/${runAnswered || transformationProblems.length}` : `${correctNow}/${transformationProblems.length}`, adaptive ? "this adaptive run" : "latest result per problem")}
      ${metricCard(adaptive ? "Run progress" : "Encountered", adaptive ? `${runAnswered}/${transformationProblems.length}` : `${values.length}/${transformationProblems.length}`, adaptive ? "misses may add reinforcement" : "problems attempted")}
      ${metricCard(adaptive ? "Run accuracy" : "Total attempts", adaptive ? `${runAnswered ? Math.round(runCorrect / runAnswered * 100) : 0}%` : attempts, adaptive ? "current adaptive session" : "including retries")}
      ${metricCard("Current skill", transformationSkillLabel(problem.skill), problem.level)}
    </section>
    <section class="transformation-layout">
      <article class="transformation-panel">
        <div class="log-problem-head">
          <div><span>Problem</span><strong>${transformationIndex + 1}/${transformationProblems.length}</strong></div>
          <div><span>Skill</span><strong>${escapeHtml(transformationSkillLabel(problem.skill))}</strong></div>
        </div>
        <div class="transformation-prompt">${escapeHtml(problem.prompt)}</div>
        <div class="transformation-choices">
          ${problem.choices.map((choice, index) => `
            <button onclick="answerTransformation('${letters[index]}')" ${transformationFeedback ? "disabled" : ""}>
              <span>${letters[index]}</span><strong>${escapeHtml(choice)}</strong>
            </button>
          `).join("")}
        </div>
        ${transformationFeedback ? `
          <div class="transformation-feedback ${feedbackClass}">
            <strong>${transformationFeedback.correct ? "Correct" : transformationFeedback.revealed ? "Revealed and marked missed" : "Not quite"}: ${escapeHtml(transformationFeedback.correct_choice)}. ${escapeHtml(transformationFeedback.correct_answer)}</strong>
            <p>${escapeHtml(transformationFeedback.explanation)}</p>
          </div>
          ${transformationTutor ? `
            <article class="transformation-tutor">
              <div><span>${escapeHtml(transformationTutor.source)}</span><strong>Targeted explanation</strong></div>
              <p>${escapeHtml(transformationTutor.message)}</p>
              <button onclick="openTransformationFollowUp('${escapeHtml(transformationTutor.follow_up.id)}')">Practice verified follow-up</button>
            </article>
          ` : ""}
          ${adaptive && transformationFeedback.reinforcement_added ? `<p class="afoqt-practice-notice">A fresh ${escapeHtml(transformationSkillLabel(problem.skill))} reinforcement was added to the end of this run.</p>` : ""}
          ${adaptive && transformationIndex === transformationProblems.length - 1 ? `
            <article class="transformation-tutor">
              <div><span>Adaptive run complete</span><strong>${runCorrect}/${runAnswered} correct</strong></div>
              <p>The next adaptive run will use these results through the shared transformation activity history.</p>
              <button onclick="startAdaptiveTransformations()">Build another adaptive 10</button>
            </article>
          ` : ""}
        ` : `<p class="afoqt-practice-notice">Tip: f(3x) compresses horizontally; 3f(x) stretches vertically.</p>`}
      </article>
      <aside class="transformation-side">
        <button onclick="moveTransformation(-1)" ${transformationIndex === 0 ? "disabled" : ""}>Previous</button>
        <button onclick="moveTransformation(1)" ${transformationIndex === transformationProblems.length - 1 ? "disabled" : ""}>Next</button>
        <button class="secondary" onclick="revealTransformation()" ${transformationFeedback ? "disabled" : ""}>Reveal and mark missed</button>
        ${transformationFeedback && !transformationFeedback.correct ? `<button onclick="requestTransformationFollowUp()" ${transformationTutor ? "disabled" : ""}>Build targeted follow-up</button>` : ""}
        <button onclick="${adaptive ? "renderFunctionTransformations()" : "startAdaptiveTransformations()"}" ${transformationAdaptiveBusy ? "disabled" : ""}>${adaptive ? "Return to verified 36" : "Start adaptive 10"}</button>
        <div class="transformation-rule">
          <h2>Direction rule</h2>
          <p><strong>Inside f:</strong> horizontal and inverse.</p>
          <p><strong>Outside f:</strong> vertical and direct.</p>
          <p>To undo g(x) = f(x/3), substitute 3x: f(x) = g(3x).</p>
        </div>
        ${renderTopicAfterAction("transformations")}
      </aside>
    </section>
  `, true);
}

async function answerTransformation(choice) {
  if (transformationFeedback) return;
  const problem = transformationProblems[transformationIndex];
  const result = await api("/api/transformations/answer", {
    problem_id: problem.id,
    choice,
    response_seconds: Math.max(0, (performance.now() - transformationStartedAt) / 1000),
  });
  transformationProgress = result.progress || transformationProgress;
  transformationRunAnswers.push({problem_id: problem.id, skill: problem.skill, correct: Boolean(result.correct)});
  if (transformationMode === "adaptive" && !result.correct && transformationProblems.length < 15) {
    try {
      const reinforcement = await api("/api/transformations/reinforcement", {problem_id: problem.id});
      if (reinforcement.problem && !transformationProblems.some((item) => item.id === reinforcement.problem.id)) {
        transformationProblems.push(reinforcement.problem);
        result.reinforcement_added = true;
      }
    } catch (_error) {}
  }
  transformationFeedback = {...result, selected_choice: choice};
  transformationTutor = null;
  await refreshMathReviewData();
  renderTransformationQuestion();
}

async function revealTransformation() {
  if (transformationFeedback) return;
  const problem = transformationProblems[transformationIndex];
  const result = await api("/api/transformations/reveal", {
    problem_id: problem.id,
    response_seconds: Math.max(0, (performance.now() - transformationStartedAt) / 1000),
  });
  transformationProgress = result.progress || transformationProgress;
  transformationRunAnswers.push({problem_id: problem.id, skill: problem.skill, correct: false});
  if (transformationMode === "adaptive" && transformationProblems.length < 15) {
    try {
      const reinforcement = await api("/api/transformations/reinforcement", {problem_id: problem.id});
      if (reinforcement.problem && !transformationProblems.some((item) => item.id === reinforcement.problem.id)) {
        transformationProblems.push(reinforcement.problem);
        result.reinforcement_added = true;
      }
    } catch (_error) {}
  }
  transformationFeedback = result;
  transformationTutor = null;
  await refreshMathReviewData();
  renderTransformationQuestion();
}

async function startAdaptiveTransformations() {
  if (transformationAdaptiveBusy) return;
  transformationAdaptiveBusy = true;
  shell(`<section class="placeholder-panel"><h2>Building adaptive transformation drill</h2><p>Reading your weak-skill history and asking local Gemma for an interleaved ten-question plan...</p></section>`, true);
  try {
    const result = await api("/api/transformations/adaptive-start", {});
    transformationProblems = result.problems || [];
    transformationMode = "adaptive";
    transformationRunAnswers = [];
    transformationPlanSource = result.source || "recorded weak-skill plan";
    transformationIndex = 0;
    transformationFeedback = null;
    transformationTutor = null;
    transformationStartedAt = performance.now();
  } catch (error) {
    transformationAdaptiveBusy = false;
    shell(`
      <section class="placeholder-panel">
        <h2>Adaptive drill could not start</h2>
        <p>${escapeHtml(error.message)}</p>
        <button onclick="startAdaptiveTransformations()">Try again</button>
        <button class="secondary" onclick="renderFunctionTransformations()">Return to verified 36</button>
      </section>
    `);
    return;
  } finally {
    transformationAdaptiveBusy = false;
  }
  renderTransformationQuestion();
}

async function requestTransformationFollowUp() {
  const problem = transformationProblems[transformationIndex];
  if (!problem || !transformationFeedback) return;
  transformationTutor = {source: "Hub computer", message: "Asking local Gemma and selecting a verified follow-up...", follow_up: problem};
  renderTransformationQuestion();
  try {
    const result = await api("/api/transformations/follow-up", {
      problem_id: problem.id,
      choice: transformationFeedback.selected_choice || "",
    });
    transformationTutor = result;
  } catch (error) {
    transformationTutor = {
      source: "verified explanation",
      message: `${transformationFeedback.explanation} Local Gemma was unavailable: ${error.message}`,
      follow_up: problem,
    };
  }
  renderTransformationQuestion();
}

function openTransformationFollowUp(problemId) {
  const index = transformationProblems.findIndex((problem) => problem.id === problemId);
  if (index >= 0) jumpTransformation(index);
}

function moveTransformation(delta) {
  jumpTransformation(Math.max(0, Math.min(transformationProblems.length - 1, transformationIndex + delta)));
}

function jumpTransformation(index) {
  transformationIndex = index;
  transformationFeedback = null;
  transformationTutor = null;
  transformationStartedAt = performance.now();
  renderTransformationQuestion();
  window.scrollTo({top: 0, behavior: "auto"});
}

function transformationSkillLabel(skill) {
  return {
    horizontal_notation: "Horizontal scaling",
    notation_translation: "Write the notation",
    inverse_rewrite: "Rewrite f and g",
    point_mapping: "Map points",
    vertical_vs_horizontal: "Vertical vs horizontal",
    shifts_reflections: "Shifts and reflections",
  }[skill] || skill;
}

function renderMenu() {
  resetVocabAnswerState(true);
  shell(`
    <h1 class="title">Codex Word Game</h1>
    <p class="subtitle">Mobile question-card mode for the same GRE/SAT/AFOQT vocab deck. No tower defense here, just taps and reps.</p>
    <p class="subtitle">Daily Plan is the 30-day study lane: 120-question minimum, spaced review, and unlimited extra reps.</p>
    <div class="menu-list">
      ${modes.map(([label, mode]) => `<button onclick="startRun('${mode}')">${label}</button>`).join("")}
      <button onclick="renderReview()">Review Missed Words</button>
      <button onclick="navigate('/stats')">Stats</button>
    </div>
  `);
}

function resetVocabAnswerState(invalidateRequests = false) {
  if (invalidateRequests) vocabRequestSerial += 1;
  vocabCurrentState = null;
  vocabQuestionToken = "";
  vocabAnswerPending = false;
  vocabPendingAnswer = "";
}

async function startRun(mode) {
  resetVocabAnswerState(true);
  renderQuestion(await api("/api/start", { mode }));
}

async function submitAnswer(answer) {
  if (vocabAnswerPending) return;
  const questionToken = vocabQuestionToken;
  const requestSerial = ++vocabRequestSerial;
  vocabAnswerPending = true;
  vocabPendingAnswer = answer;
  if (vocabCurrentState?.state === "question") renderQuestion(vocabCurrentState);
  try {
    const state = await api("/api/answer", { answer, question_token: questionToken });
    if (requestSerial !== vocabRequestSerial) return;
    vocabAnswerPending = false;
    vocabPendingAnswer = "";
    if (state.state === "summary") renderSummary(state);
    else if (state.question) renderQuestion(state);
    else renderMenu();
  } catch (error) {
    if (requestSerial !== vocabRequestSerial) return;
    vocabAnswerPending = false;
    vocabPendingAnswer = "";
    if (vocabCurrentState?.state === "question") {
      renderQuestion({
        ...vocabCurrentState,
        feedback: error.message || "The answer could not be checked. Try again.",
      });
      return;
    }
    window.alert(error.message || "The answer could not be checked.");
  }
}

async function nextRound() {
  resetVocabAnswerState(true);
  renderQuestion(await api("/api/next-round", {}));
}

function renderQuestion(state) {
  const q = state.question;
  const letters = ["A", "B", "C", "D"];
  vocabCurrentState = state;
  vocabQuestionToken = q.token || "";
  currentChoices = q.choices;
  currentSpeakWord = speakableWord(q);
  const isTyping = Boolean(q.typing_answer);
  const feedbackText = vocabAnswerPending
    ? "Checking answer..."
    : state.feedback || "Tap an answer. No timer, no boss, just recognition reps.";
  shell(`
    ${topbar(state.mode_label)}
    <div class="meta">
      <div>Score<br><strong>${state.score}</strong></div>
      <div>Round<br><strong>${state.round_number}</strong></div>
      <div>Progress<br><strong>${state.round_answered}/${state.round_length}</strong></div>
      <div>Accuracy<br><strong>${state.accuracy}%</strong></div>
    </div>
    ${state.mode === "daily" ? renderDailyBanner(state.daily) : ""}
    ${state.mode === "unseen" ? renderUnseenBanner(state.daily) : ""}
    ${state.mode === "backlog" ? renderBacklogBanner(state.daily) : ""}
    <article class="card">
      <div class="prompt-head">
        <div class="eyebrow">Lexicon Target</div>
        ${currentSpeakWord ? `<button class="speak-button" onclick="speakCurrentWord()">Speak word</button>` : ""}
      </div>
      <div class="prompt">${escapeHtml(q.prompt)}</div>
    </article>
    ${
      isTyping
        ? `<form class="typing-form" onsubmit="submitTypedAnswer(event)">
            <input id="typed-answer" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Type the vocabulary word" ${vocabAnswerPending ? "disabled" : ""} />
            <button type="submit" ${vocabAnswerPending ? "disabled" : ""}>Submit recall</button>
          </form>`
        : `<div class="choices">
            ${q.choices
              .map(
                (choice, index) =>
                  `<button class="choice${vocabAnswerPending && choice === vocabPendingAnswer ? " pending" : ""}" onclick="submitAnswer(currentChoices[${index}])" ${vocabAnswerPending ? "disabled" : ""}><span>${letters[index]}</span>${escapeHtml(choice)}</button>`
              )
              .join("")}
          </div>`
    }
    <div class="feedback">
      <span>${escapeHtml(feedbackText)}</span>
      ${state.last_answer_word ? `<button class="inline-speak" onclick='speakWord(${JSON.stringify(state.last_answer_word)})'>Speak last word</button>` : ""}
    </div>
  `);
  if (!state.feedback && !vocabAnswerPending) {
    setTimeout(() => speakCurrentWord(true), 80);
  }
}

function submitTypedAnswer(event) {
  event.preventDefault();
  if (vocabAnswerPending) return;
  const input = document.querySelector("#typed-answer");
  submitAnswer((input?.value || "").trim());
}

function renderSummary(state) {
  resetVocabAnswerState(false);
  shell(`
    ${topbar(`Round ${state.round_number} Complete`)}
    <div class="meta">
      <div>Score<br><strong>${state.score}</strong></div>
      <div>Round Accuracy<br><strong>${state.round_accuracy}%</strong></div>
      <div>Missed<br><strong>${state.missed_words.length}</strong></div>
      <div>Correct<br><strong>${state.correct_words.length}</strong></div>
    </div>
    <div class="feedback">
      <span>Last answer: ${escapeHtml(state.feedback || "Round complete")}</span>
      ${state.last_answer_word ? `<button class="inline-speak" onclick='speakWord(${JSON.stringify(state.last_answer_word)})'>Speak last word</button>` : ""}
    </div>
    ${state.mode === "daily" ? renderDailyBanner(state.daily) : ""}
    ${state.mode === "unseen" ? renderUnseenBanner(state.daily) : ""}
    ${state.mode === "backlog" ? renderBacklogBanner(state.daily) : ""}
    <div class="actions">
      <button onclick="nextRound()">Next Round</button>
    </div>
    <h2 class="section-title">Missed word notes</h2>
    <div class="notes">${renderNotes(state.missed_words, "None this round.")}</div>
    <h2 class="section-title">Correct word notes</h2>
    <div class="notes">${renderNotes(state.correct_words, "None this round.")}</div>
  `);
}

function renderNotes(words, emptyText) {
  if (!words.length) return `<p class="subtitle">${emptyText}</p>`;
  return words.map(renderNote).join("");
}

function renderNote(entry) {
  return `
    <article class="note speak-note" onclick='speakWord(${JSON.stringify(entry.word)})'>
      <h3>${escapeHtml(entry.word)} <small>${escapeHtml(entry.part_of_speech)}</small></h3>
      <p>${escapeHtml(entry.definition)}</p>
      <p class="tap-hint">Tap card to hear word</p>
    </article>
  `;
}

async function renderReview() {
  const data = await api("/api/review");
  shell(`
    ${topbar("Review")}
    <p class="subtitle">${data.words.length} missed/trouble words.</p>
    <div class="actions">
      <button onclick="clearReview()">Clear Missed Queue</button>
    </div>
    <div class="notes">${renderReviewCards(data.words)}</div>
  `);
}

function renderReviewCards(words) {
  if (!words.length) return `<p class="subtitle">No missed or trouble words yet.</p>`;
  return words
    .map(
      (entry) => `
      <article class="note speak-note" onclick='speakWord(${JSON.stringify(entry.word)})'>
        <h3>${escapeHtml(entry.word)} <small>${escapeHtml(entry.part_of_speech)}</small></h3>
        <p><strong>Definition:</strong> ${escapeHtml(entry.definition)}</p>
        <p><strong>Synonyms:</strong> ${escapeHtml((entry.synonyms || []).join(", ") || "None listed")}</p>
        <p><strong>Antonyms:</strong> ${escapeHtml((entry.antonyms || []).join(", ") || "None listed")}</p>
        ${entry.memory_hook ? `<p><strong>Hook:</strong> ${escapeHtml(entry.memory_hook)}</p>` : ""}
        <p><strong>Example:</strong> ${escapeHtml(entry.example_sentence)}</p>
        <p class="tap-hint">Tap card to hear word</p>
      </article>`
    )
    .join("");
}

function speakableWord(question) {
  if (!question) return "";
  if (["definition", "synonym", "antonym"].includes(question.type)) {
    return question.source_word || "";
  }
  return "";
}

function speakCurrentWord(auto = false) {
  speakWord(currentSpeakWord, auto);
}

function speakWord(word, auto = false) {
  if (!word || !("speechSynthesis" in window)) return;
  if (auto && !speechEnabled) return;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(word);
    utterance.lang = "en-US";
    utterance.rate = 0.82;
    utterance.pitch = 1;
    utterance.volume = 1;
    window.speechSynthesis.speak(utterance);
  } catch (_err) {
    speechEnabled = false;
  }
}

async function clearReview() {
  await api("/api/clear-review", {});
  renderReview();
}

async function loadDailyOperations() {
  dailyOperations = await api("/api/daily");
}

async function renderDailyOperations() {
  bindDailyVisibilityRefresh();
  getRosettaSessionController();
  try {
    await loadDailyOperations();
    renderDailyOperationsView();
  } catch (error) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">Codex Study Hub</div>
        <h1>Daily Operations</h1>
      </header>
      <section class="placeholder-panel"><h2>Tracker unavailable</h2><p>${escapeHtml(error.message)}</p></section>
    `, true);
  }
}

function getRosettaSessionController() {
  if (rosettaSessionController || typeof window.createRosettaSessionController !== "function") {
    return rosettaSessionController;
  }
  rosettaSessionController = window.createRosettaSessionController({
    canFinish: () => document.visibilityState === "visible" && window.location.pathname === "/daily",
    onClosed: finishRosettaAfterTabClosed,
    onError: (error) => {
      dailyMessage = `Rosetta closed, but the Hub could not finish its timer: ${error.message}. Choose I finished with Rosetta to retry.`;
      renderDailyOperationsSurface();
    },
  });
  return rosettaSessionController;
}

async function finishRosettaAfterTabClosed(context = {}) {
  await loadDailyOperations();
  const routine = dailyOperations?.routines?.find((item) => item.key === "rosetta_stone");
  const active = routine?.active_session;
  if (routine?.today_complete || !active || active.session_id !== context.sessionId) {
    renderDailyOperationsSurface();
    return;
  }

  dailyBusy = true;
  dailyMessage = "Rosetta closed. Finishing its session timer...";
  renderDailyOperationsSurface();
  try {
    const result = await api("/api/daily/complete", {
      routine_key: "rosetta_stone",
      session_id: active.session_id,
      quantity: 1,
      note: "",
      study_notes: "",
      details: {},
    });
    if (!result.ok) throw new Error(result.message || "Rosetta could not be completed.");
    dailyOperations = result.dashboard || await api("/api/daily");
    dailyMessage = "Rosetta closed and was logged. Start Spanish Voice below.";
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

function bindDailyVisibilityRefresh() {
  if (dailyVisibilityRefreshBound) return;
  dailyVisibilityRefreshBound = true;
  document.addEventListener("visibilitychange", async () => {
    if (document.visibilityState !== "visible" || window.location.pathname !== "/daily") return;
    try {
      const completedFromClosedTab = await getRosettaSessionController()?.check();
      if (completedFromClosedTab) return;
      await loadDailyOperations();
      renderDailyOperationsView();
    } catch (_error) {
      // Keep the last rendered board; a normal refresh can retry the local API.
    }
  });
}

function renderDailyOperationsView() {
  cleanupDailyClock();
  const data = dailyOperations || {};
  const today = data.today || {};
  const routines = data.routines || [];
  const wordGame = data.word_game || {};
  const health = data.health || {};
  const readingBundle = data.reading_session;
  const processor = data.processor || {};
  const trackedMinutes = Math.round(Number(today.duration_seconds || 0) / 60);
  const voiceProcessorDetail = processor.whisper_installed
    ? `${processor.whisper_model || "Whisper"}${processor.silence_trim_enabled ? " + trim" : ""}`
    : `Whisper optional${processor.ffmpeg_available ? ", trim ready" : ""}`;
  shell(`
    <header class="module-heading operations-heading">
      <div class="eyebrow">Daily command board</div>
      <h1>Daily Operations</h1>
      <p>${escapeHtml(data.date || "")}</p>
    </header>
    <section class="stats-overview operations-overview" aria-label="Daily routine totals">
      ${metricCard("Complete today", `${Number(today.completed || 0)}/${Number(today.total || routines.length)}`, "daily targets met")}
      ${metricCard("Tracked time", `${trackedMinutes} min`, "completed sessions")}
      ${metricCard("Reading notes", Number(today.reading_notes || 0), "captured today")}
      ${metricCard("Voice processing", processor.whisper_installed ? "Ready" : "Audio saves", voiceProcessorDetail)}
    </section>
    ${dailyMessage ? `<div class="operations-message">${escapeHtml(dailyMessage)}</div>` : ""}
    <section class="operations-grid" aria-label="Daily routines">
      ${renderWordGameDailyCard(wordGame)}
      ${renderHealthDailyCard(health)}
      ${routines.map(renderRoutineCard).join("")}
    </section>
    ${readingBundle ? renderReadingWorkspace(readingBundle, processor) : ""}
  `, true);
  startDailyClock();
}

function renderDailyOperationsSurface() {
  if (window.location.pathname === "/reading" && readingLibraryData) {
    renderReadingLibraryView();
    return;
  }
  renderDailyOperationsView();
}

function renderReadingLibraryView() {
  cleanupDailyClock();
  shell(renderReadingLibraryShell(), true);
  startDailyClock();
}

function renderHealthDailyCard(health) {
  const complete = Number(health.required_total || 0) > 0
    && Number(health.required_complete || 0) >= Number(health.required_total || 0);
  const checks = health.checks || [];
  const required = checks.filter((item) => item.required);
  const pending = required.filter((item) => !item.complete);
  return `
    <article class="operation-card${complete ? " complete" : ""}">
      <div class="operation-card-head">
        <div><span>${complete ? "Complete" : "Evidence pending"}</span><h2>Health Baseline</h2></div>
        <strong>${Number(health.required_complete || 0)}/${Number(health.required_total || required.length)} signals</strong>
      </div>
      <div class="operation-progress"><span style="width:${Math.min(100, Number(health.required_total || 0) ? Number(health.required_complete || 0) / Number(health.required_total || 1) * 100 : 0)}%"></span></div>
      <p>Device observations complete the daily baseline automatically when they are present.</p>
      <div class="operation-month">
        <span>${Number(health.observations_today || 0)} observations today</span>
        <span>${Number(health.metrics_today || 0)} metrics</span>
        <span>${pending.length ? `${pending.length} required pending` : "required evidence found"}</span>
      </div>
      <div class="operation-actions">
        <a class="button-link" href="/health">Open health lab</a>
      </div>
    </article>
  `;
}

function renderRoutineCard(routine) {
  const active = routine.active_session;
  const isReading = routine.key === "kindle";
  const isKhan = routine.key === "khan_academy";
  const isRosetta = routine.key === "rosetta_stone";
  const hasExternalImport = ["codechef", "duolingo"].includes(routine.key);
  const progress = Number(routine.today_progress || 0);
  const target = Number(routine.daily_target || 0);
  const progressText = routine.unit === "minutes"
    ? `${Math.round(progress)}/${Math.round(target)} min`
    : `${formatRoutineNumber(progress)}/${formatRoutineNumber(target)} ${escapeHtml(routine.unit)}`;
  const loggedMinutes = Math.round(Number(routine.today_duration_seconds || 0) / 60);
  const details = active?.details || {};
  const profile = routine.profile || {};
  const currentPosition = details.current_position || profile.current_position || "";
  const nextStep = details.next_step || profile.next_step || "";
  const processor = dailyOperations?.processor || {};
  const latestBook = dailyOperations?.reading_session?.session?.details?.book_title || "";
  const bookChoices = processor.book_choices || [];
  return `
    <article class="operation-card${routine.today_complete ? " complete" : ""}">
      <div class="operation-card-head">
        <div>
          <span>${routine.today_complete ? "Complete" : active ? "In progress" : "Pending"}</span>
          <h2>${escapeHtml(routine.name)}</h2>
        </div>
        <strong>${progressText}</strong>
      </div>
      <div class="operation-progress"><span style="width:${Math.min(100, target ? progress / target * 100 : 0)}%"></span></div>
      <p>${escapeHtml(routine.description)}</p>
      <div class="operation-month">
        <span>${Number(routine.month_days_met || 0)} days met this month</span>
        <span>${Number(routine.month_days_missed || 0)} prior days missed</span>
        ${loggedMinutes ? `<span>${loggedMinutes} min logged today</span>` : ""}
      </div>
      ${isKhan ? renderKhanImportPanel() : ""}
      ${isRosetta ? renderRosettaFocusStatus(routine) : ""}
      ${hasExternalImport ? renderRoutineImportStatus(routine.key) : ""}
      ${active ? `
        <div class="operation-active">
          <strong data-session-start="${escapeHtml(active.started_at)}">${formatActiveSessionTime(active.started_at)}</strong>
          ${isReading && details.book_title ? `<span>${escapeHtml(details.book_title)}</span>` : ""}
          ${!isReading && !isRosetta ? `
            <label>Completed ${escapeHtml(routine.unit)}
              <input id="routine-quantity-${routine.key}" type="number" min="0" step="1" value="1">
            </label>
            <label>Where I am now
              <input id="routine-position-${routine.key}" maxlength="1000" value="${escapeHtml(currentPosition)}" placeholder="Course, unit, level, lesson, or roadmap step">
            </label>
            <label>Next step
              <input id="routine-next-${routine.key}" maxlength="1000" value="${escapeHtml(nextStep)}" placeholder="What should I open next time?">
            </label>
            <label>Short session note
              <input id="routine-note-${routine.key}" maxlength="4000" placeholder="What I completed">
            </label>
            <label>Study notes or pasted ChatGPT chat
              <textarea id="routine-study-${routine.key}" maxlength="120000" rows="5" placeholder="Optional. If filled, Log complete also prepares an Obsidian note."></textarea>
            </label>
            <label>ChatGPT share link
              <input id="routine-source-${routine.key}" type="url" maxlength="2000" placeholder="Optional source link, such as https://chatgpt.com/share/...">
            </label>
            <p class="routine-note-hint">Log complete imports the public shared conversation, asks local Gemma to organize it, and saves the result plus transcript in Obsidian.</p>
          ` : ""}
          ${isRosetta ? `<p class="routine-note-hint"><strong>No form to maintain.</strong> The session timer is running. Close the Rosetta tab when you finish; if this browser cannot detect that, choose I finished with Rosetta.</p>` : ""}
        </div>
        <div class="operation-actions">
          ${!isReading ? `<button onclick="completeDailyRoutine('${routine.key}')">${isRosetta ? "I finished with Rosetta" : "Log complete"}</button>` : `<a class="button-link" href="#reading-workspace">Open reading notes</a><a class="button-link secondary" href="/reading">Open library</a>`}
          <button class="secondary" onclick="cancelDailyRoutine('${active.session_id}')">Cancel</button>
          ${routine.external_url ? `<button class="button-link secondary" onclick="openDailyRoutineSite('${routine.key}')">${isRosetta ? "Open Rosetta" : "Open site"}</button>` : ""}
        </div>
      ` : `
        ${isReading ? `
          <div class="operation-start-fields">
            <label>Book
              <input id="reading-book-title" list="reading-book-choices" maxlength="200" value="${escapeHtml(latestBook)}" placeholder="Current book">
              <datalist id="reading-book-choices">${bookChoices.map((title) => `<option value="${escapeHtml(title)}"></option>`).join("")}</datalist>
            </label>
            <label>Starting page or percent
              <input id="reading-start-position" maxlength="80" value="${escapeHtml(profile.current_position || "")}" placeholder="Page 1, 12%, or Chapter 3">
            </label>
          </div>
        ` : isRosetta ? `
          <div class="operation-start-fields rosetta-simple-start">
            <p><strong>${routine.today_complete ? "Rosetta is logged." : "Nothing to type."}</strong> ${routine.today_complete ? "Continue to Step 2 below for Spanish Voice." : "Start Rosetta and study normally. Closing its tab finishes the timer on supported desktop browsers; the one-tap finish button is the phone and recovery fallback."}</p>
          </div>
        ` : `
          <div class="operation-start-fields">
            ${currentPosition ? `<p><strong>Current:</strong> ${escapeHtml(currentPosition)}</p>` : ""}
            ${nextStep ? `<p><strong>Next:</strong> ${escapeHtml(nextStep)}</p>` : ""}
            <label>Where I am now
              <input id="routine-position-${routine.key}" maxlength="1000" value="${escapeHtml(currentPosition)}" placeholder="Course, unit, level, lesson, or roadmap step">
            </label>
            <label>Next step
              <input id="routine-next-${routine.key}" maxlength="1000" value="${escapeHtml(nextStep)}" placeholder="What should I open next time?">
            </label>
          </div>
        `}
        <div class="operation-actions">
          ${isRosetta
            ? `<button onclick="openDailyRoutineSite('${routine.key}')">${routine.today_complete ? "Open Rosetta again" : "Start Rosetta"}</button>${routine.today_complete ? "" : `<button class="secondary" onclick="quickCompleteDailyRoutine('${routine.key}')">I already studied on phone</button>`}`
            : `<button onclick="startDailyRoutine('${routine.key}')">${isReading ? "Start reading" : "Start session"}</button>`}
          ${isReading ? `<a class="button-link secondary" href="/reading">Open library</a>` : ""}
          ${!isReading && !isRosetta ? `<button class="secondary" onclick="quickCompleteDailyRoutine('${routine.key}')">Log complete</button>` : ""}
          ${!isReading && !isRosetta ? `<button class="secondary" onclick="saveDailyRoutinePosition('${routine.key}')">Save position</button>` : ""}
          ${routine.external_url && !isRosetta ? `<button class="button-link secondary" onclick="openDailyRoutineSite('${routine.key}')">Open site</button>` : ""}
        </div>
      `}
      ${isRosetta ? renderSpanishConversationPanel(routine) : ""}
    </article>
  `;
}

function renderKhanImportPanel() {
  const status = dailyOperations?.khan_import_status || {};
  return `
    <details class="khan-import-panel">
      <summary>Backfill Khan stats</summary>
      ${renderKhanImportStatus(status)}
      <label>Khan stats rows
        <textarea id="khan-stats-import" rows="5" maxlength="12000" placeholder="Paste the Khan Progress table, or one row like: 2026-06-29 | 42 min | High school geometry | circles and trig"></textarea>
      </label>
      <div class="operation-actions khan-import-actions">
        <button class="secondary" onclick="importKhanStats()" ${dailyBusy ? "disabled" : ""}>Import missing days</button>
      </div>
      <p class="routine-note-hint">Local backfill only. Whole Khan Progress table pastes are summed by day; this does not store Khan credentials or change Word Game progress.</p>
    </details>
  `;
}

function renderKhanImportStatus(status) {
  if (!status || !status.ran_at) {
    return `<p class="khan-import-status">Nightly local importer has not run yet.</p>`;
  }
  const when = formatDateTime(status.ran_at);
  const message = status.message || (status.ok ? "Completed." : "Needs attention.");
  const pageCount = Number(status.pages_scanned || 0);
  const parts = [
    status.ok ? `Last run ${when}` : `Needs attention ${when}`,
    `${Number(status.total_minutes || 0)} min`,
    `${pageCount} page${pageCount === 1 ? "" : "s"}`,
  ];
  if (status.progress_unchanged === true) parts.push("vocab unchanged");
  if (status.progress_unchanged === false) parts.push("check vocab file");
  return `<p class="khan-import-status${status.ok ? "" : " warning"}">${escapeHtml(parts.join(" | "))}<br>${escapeHtml(message)}</p>`;
}

function renderRoutineImportStatus(routineKey) {
  const status = dailyOperations?.external_import_statuses?.[routineKey];
  if (!status || !status.ran_at) {
    return `<p class="khan-import-status">Local progress importer has not run yet.</p>`;
  }
  const when = formatDateTime(status.ran_at);
  const message = status.message || (status.ok ? "Completed." : "Needs attention.");
  const parts = [
    status.ok ? `Last run ${when}` : `Needs attention ${when}`,
  ];
  const imported = Number(status.imported_count || 0);
  const skipped = Number(status.skipped_count || 0);
  const evidence = Number(status.evidence_count || 0);
  if (imported) parts.push(`${imported} imported`);
  if (skipped) parts.push(`${skipped} skipped`);
  if (evidence) parts.push(`${evidence} signal${evidence === 1 ? "" : "s"}`);
  if (status.progress_unchanged === true) parts.push("vocab unchanged");
  if (status.progress_unchanged === false) parts.push("check vocab file");
  return `<p class="khan-import-status${status.ok ? "" : " warning"}">${escapeHtml(parts.join(" | "))}<br>${escapeHtml(message)}</p>`;
}

function renderRosettaFocusStatus(routine) {
  const focus = routine.focus_tracking || {};
  const minutes = Number(focus.focused_minutes || 0);
  const target = Number(focus.target_minutes || 30);
  const language = focus.language || "Spanish (Latin America)";
  const state = routine.today_complete
    ? "Complete today | Spanish Voice is ready"
    : routine.active_session
      ? "Session timer running | close Rosetta or use the finish button when done"
      : "Ready to start";
  const optionalFocus = !routine.today_complete && focus.last_heartbeat_at
    ? `<br>${escapeHtml(`Optional focus helper: ${minutes}/${target} min | last check ${formatDateTime(focus.last_heartbeat_at)}`)}`
    : "";
  return `
    <p class="khan-import-status">
      <strong>Step 1 · Rosetta</strong><br>
      ${escapeHtml(state)}<br>
      ${escapeHtml(`${language} only. The Hub records the ordinary Start-to-Finish session; it does not inspect lessons or require Chrome on the Hub PC.`)}${optionalFocus}
    </p>
  `;
}

function renderSpanishConversationPanel(_routine) {
  const bundle = dailyOperations?.spanish_session;
  const session = bundle?.session;
  const conversation = session?.details?.spanish_conversation || {};
  const voice = session?.details?.spanish_voice || {};
  const savedCount = Number(conversation.count || 0);
  const voiceComplete = Boolean(voice.completed);
  const obsidianReady = Boolean(session?.obsidian_ready);
  const reviewPending = Boolean(conversation.review_pending);
  const available = Boolean(session?.session_id && session?.status === "completed");
  const sessionDate = session?.local_date || "";
  const archiveStatus = savedCount
    ? `${savedCount} full conversation${savedCount === 1 ? "" : "s"} stored on Hub${reviewPending ? " | Review rebuild pending" : obsidianReady ? " | Obsidian note ready" : " | Obsidian note not ready"}`
    : "No conversation has been stored on the Hub. This is optional.";
  const voiceStatus = voiceComplete
    ? "Spanish Voice is complete for this Rosetta session."
    : available
      ? `Ready for Spanish Voice${sessionDate && sessionDate !== dailyOperations?.date ? ` from ${sessionDate}` : ""}.`
      : "Start or log Rosetta today; this stays available after the Rosetta timer finishes.";
  if (!available) {
    return `
      <section class="spanish-conversation-panel" aria-label="Spanish conversation note">
        <div>
          <span>Step 2 · Spanish conversation</span>
          <h3>Voice comes after Rosetta</h3>
        </div>
        <p>Finish or log Rosetta first. Then this section opens for Spanish Voice.</p>
        <p id="spanish-voice-status" class="routine-note-hint">${escapeHtml(voiceStatus)}</p>
      </section>
    `;
  }
  return `
    <section class="spanish-conversation-panel" aria-label="Spanish conversation note">
      <div>
        <span>Step 2 · Spanish conversation</span>
        <h3>Start Spanish Voice, then mark it finished</h3>
      </div>
      <p>No course position, transcript, or notes are required. Start opens the existing Spanish Project and copies its conversation starter. Paste it once, send it, and begin Voice.</p>
      <div class="operation-actions spanish-conversation-actions">
        <a class="button-link" href="${SPANISH_CHATGPT_PROJECT_URL}" target="_blank" rel="noopener" onclick="copySpanishConversationStarter()">Start Spanish Voice</a>
        <button onclick="completeSpanishVoice()" ${dailyBusy || voiceComplete ? "disabled" : ""}>${voiceComplete ? "Spanish Voice finished" : "I finished Spanish Voice"}</button>
      </div>
      <p id="spanish-voice-status" class="routine-note-hint">${escapeHtml(voiceStatus)}</p>
      <details class="spanish-conversation-archive">
        <summary>Optional: Spanish conversation archive</summary>
        ${savedCount ? `
          <div class="spanish-conversation-rebuild">
            <p>The Hub already has the saved transcript. Rebuild its Gemma review and Obsidian note from stored text; no paste or file is needed.</p>
            <button onclick="rebuildSpanishConversation()" ${!dailyBusy ? "" : "disabled"}>Rebuild review from stored transcript</button>
          </div>
        ` : ""}
        <p>${savedCount
          ? "Add another conversation only when you have a new transcript. Paste it below or load an existing transcript file."
          : "For an optional Gemma review and Obsidian archive, paste the conversation below or load an existing transcript file."}</p>
        <label>Add a new conversation transcript
          <textarea id="spanish-conversation-transcript" maxlength="120000" rows="8" oninput="spanishConversationDraft=this.value" placeholder="Paste a complete ChatGPT Voice conversation that has not already been saved.">${escapeHtml(spanishConversationDraft)}</textarea>
        </label>
        <div class="operation-actions spanish-conversation-actions">
          <label class="file-command secondary ${!dailyBusy ? "" : "disabled"}">
            Load an existing .txt or .md transcript
            <input type="file" accept=".txt,.md,text/plain,text/markdown" onchange="loadSpanishConversationFile(event)" ${!dailyBusy ? "" : "disabled"}>
          </label>
          <button onclick="saveSpanishConversation()" ${!dailyBusy ? "" : "disabled"}>Organize &amp; save new transcript</button>
        </div>
        <p id="spanish-conversation-status" class="routine-note-hint">${escapeHtml(archiveStatus)}</p>
      </details>
    </section>
  `;
}

async function copySpanishConversationStarter() {
  const status = document.querySelector("#spanish-voice-status");
  let copied = false;
  if (window.isSecureContext && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(SPANISH_CONVERSATION_STARTER);
      copied = true;
    } catch (_error) {}
  }
  if (!copied) {
    const textarea = document.createElement("textarea");
    textarea.value = SPANISH_CONVERSATION_STARTER;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    copied = document.execCommand("copy");
    textarea.remove();
  }
  if (status) {
    status.textContent = copied
      ? "Spanish Project opened and the starter is copied. Paste it once, send it, then start Voice."
      : "Spanish Project opened, but the browser blocked clipboard access. Tell it: Start today's Spanish conversation.";
  }
  return copied;
}

async function completeSpanishVoice() {
  const session = dailyOperations?.spanish_session?.session;
  if (!session?.session_id || session?.status !== "completed") {
    dailyMessage = "Finish or log today's Rosetta Stone session first.";
    renderDailyOperationsSurface();
    return;
  }
  dailyBusy = true;
  dailyMessage = "Marking Spanish Voice complete...";
  renderDailyOperationsSurface();
  try {
    const result = await api("/api/daily/spanish-voice/complete", {
      session_id: session.session_id,
    });
    if (!result.ok) throw new Error(result.message || "Spanish Voice could not be completed.");
    dailyOperations = result.dashboard || await api("/api/daily");
    dailyMessage = result.message || "Spanish Voice completed.";
  } catch (error) {
    dailyMessage = `${error.message} Choose "I finished Spanish Voice" again to retry.`;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

async function loadSpanishConversationFile(event) {
  const file = event.target?.files?.[0];
  const textarea = document.querySelector("#spanish-conversation-transcript");
  const status = document.querySelector("#spanish-conversation-status");
  if (!file || !textarea) return;
  try {
    if (file.size > 1024 * 1024) throw new Error("That transcript file is over 1 MB.");
    const transcript = await file.text();
    if (!transcript.trim()) throw new Error("That transcript file is empty.");
    if (transcript.length > 120000) throw new Error("That conversation is over the 120,000-character limit.");
    spanishConversationDraft = transcript;
    textarea.value = transcript;
    if (status) status.textContent = `${file.name} loaded. Review it, then choose Organize & save new transcript.`;
  } catch (error) {
    if (status) status.textContent = error.message;
  } finally {
    event.target.value = "";
  }
}

async function saveSpanishConversation() {
  const session = dailyOperations?.spanish_session?.session;
  const transcript = document.querySelector("#spanish-conversation-transcript")?.value.trim() || "";
  if (!session?.session_id || session?.status !== "completed") {
    dailyMessage = "Finish or log today's Rosetta Stone session first.";
    renderDailyOperationsSurface();
    return;
  }
  if (!transcript) {
    const status = document.querySelector("#spanish-conversation-status");
    if (status) status.textContent = "Paste or load the complete conversation first.";
    return;
  }
  spanishConversationDraft = transcript;
  dailyBusy = true;
  dailyMessage = "Saving the full Spanish conversation and asking local Gemma to organize it...";
  renderDailyOperationsSurface();
  try {
    const result = await api("/api/daily/spanish-conversation", {
      session_id: session.session_id,
      transcript,
    });
    if (result.dashboard) dailyOperations = result.dashboard;
    if (!result.ok) throw new Error(result.message || "The Spanish conversation could not be saved.");
    dailyOperations = result.dashboard || await api("/api/daily");
    spanishConversationDraft = "";
    dailyMessage = result.message || "Spanish conversation saved.";
  } catch (error) {
    dailyMessage = `${error.message} The conversation is still in the transcript box.`;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

async function rebuildSpanishConversation() {
  const session = dailyOperations?.spanish_session?.session;
  const savedCount = Number(session?.details?.spanish_conversation?.count || 0);
  if (!session?.session_id || session?.status !== "completed" || !savedCount) {
    dailyMessage = "Save a Spanish conversation transcript before rebuilding its note.";
    renderDailyOperationsSurface();
    return;
  }
  dailyBusy = true;
  dailyMessage = "Rebuilding the Spanish note from the transcript already stored on the Hub...";
  renderDailyOperationsSurface();
  try {
    const result = await api("/api/daily/spanish-conversation/rebuild", {
      session_id: session.session_id,
    });
    if (result.dashboard) dailyOperations = result.dashboard;
    if (!result.ok) throw new Error(result.message || "The saved Spanish note could not be rebuilt.");
    dailyOperations = result.dashboard || await api("/api/daily");
    dailyMessage = result.message || "Spanish conversation note rebuilt.";
  } catch (error) {
    dailyMessage = `${error.message} The saved transcript is still stored on the Hub.`;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

function formatDateTime(value) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value || "");
  return parsed.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function renderWordGameDailyCard(daily) {
  const answered = Number(daily.today_answered || 0);
  const goal = Number(daily.daily_goal || daily.recommended_goal || 120);
  const complete = Boolean(daily.completed_today);
  const section = daily.current_section || {};
  const remaining = Math.max(0, goal - answered);
  const dailySeconds = Number(daily.today_active_seconds || daily.daily_mode_today_active_seconds || 0);
  const completionSeconds = Number(daily.today_completion_active_seconds || 0);
  return `
    <article class="operation-card${complete ? " complete" : ""}">
      <div class="operation-card-head">
        <div><span>${complete ? "Complete" : "Pending"}</span><h2>Codex Word Game</h2></div>
        <strong>${answered}/${goal} questions</strong>
      </div>
      <div class="operation-progress"><span style="width:${Math.min(100, goal ? answered / goal * 100 : 0)}%"></span></div>
      <p>Daily minimum uses the adaptive recommendation: the base plan plus carryover and backlog pressure.</p>
      <div class="operation-month">
        <span>${complete ? `Finished in ${formatDurationSeconds(completionSeconds || dailySeconds)}` : `${remaining} left`}</span>
        <span>${formatDurationSeconds(dailySeconds)} today</span>
        <span>${escapeHtml(section.label || "Extra Practice")}</span>
        <span>${Number(daily.due_today || 0)} due | ${Number(daily.weak_words || 0)} weak/leech</span>
      </div>
      <div class="operation-actions">
        <button onclick="startWordGameDailyFromOperations()">${complete ? "Continue Word Game" : "Open Daily Plan"}</button>
        <a class="button-link secondary" href="/stats">Open vocabulary stats</a>
      </div>
    </article>
  `;
}

async function startWordGameDailyFromOperations() {
  window.history.pushState({}, "", "/vocab");
  await startRun("daily");
}

async function renderHealthLab() {
  try {
    healthDashboard = await api("/api/health");
    renderHealthLabView();
  } catch (error) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">Codex Study Hub</div>
        <h1>Health Baseline</h1>
      </header>
      <section class="placeholder-panel"><h2>Health lab unavailable</h2><p>${escapeHtml(error.message)}</p></section>
    `, true);
  }
}

function renderHealthLabView() {
  const data = healthDashboard || {};
  const checks = data.checks || [];
  const providers = data.providers || [];
  const trends = data.trends || [];
  const days = data.recent_day_status || data.recent_days || [];
  const completeText = `${Number(data.required_complete || 0)}/${Number(data.required_total || 0)}`;
  shell(`
    <header class="module-heading health-heading">
      <div class="eyebrow">Device evidence lab</div>
      <h1>Health Baseline</h1>
      <p>${escapeHtml(data.date || "")}</p>
    </header>
    <section class="stats-overview health-overview" aria-label="Health baseline totals">
      ${metricCard("Required signals", completeText, "weigh-in, morning BP, walk, sleep")}
      ${metricCard("Optional signals", Number(data.optional_complete || 0), "body, temperature, exercise")}
      ${metricCard("Observations today", Number(data.observations_today || 0), `${Number(data.metrics_today || 0)} metric types`)}
      ${metricCard("Live sources", providers.length, "OAuth connection required")}
    </section>
    ${healthMessage ? `<div class="operations-message">${escapeHtml(healthMessage)}</div>` : ""}
    ${renderHealthSyncDebug(data.sync_log || [])}
    ${renderHealthStepDiagnostics(data.sync_log || [])}
    ${renderHealthMetricSemantics(data.activity_metric_semantics || [])}
    <section class="health-layout">
      <div class="health-main">
        ${renderHealthActiveZoneMinutesPanel(data.active_zone_minutes_summary || {})}
        ${renderHealthWorkoutPanel(data.recent_workouts || [])}
        <section class="stats-section">
          <div class="section-heading">
            <div><div class="eyebrow">Today</div><h2>Baseline checklist</h2></div>
            <span>${completeText} required</span>
          </div>
          <p class="stats-footnote">Checklist cards only use observations dated ${escapeHtml(data.date || "today")}; trend graphs can include older imported days.</p>
          <div class="health-check-grid">
            ${checks.map(renderHealthCheck).join("")}
          </div>
        </section>
        <section class="stats-section">
          <div class="section-heading">
            <div><div class="eyebrow">Trends</div><h2>Year view</h2></div>
            <span>${Number(data.trend_days || 365)} days</span>
          </div>
          ${renderHealthTrendGrid(trends)}
        </section>
      </div>
      <aside class="health-side">
        ${renderHealthAutomationPanel(providers)}
        <section class="stats-section">
          <div class="section-heading">
            <div><div class="eyebrow">Sources</div><h2>What can feed it</h2></div>
          </div>
          <div class="health-provider-list">
            ${providers.map(renderHealthProvider).join("")}
          </div>
        </section>
        <section class="stats-section">
          <div class="section-heading">
            <div><div class="eyebrow">History</div><h2>Recent days</h2></div>
          </div>
          <div class="health-day-status-grid">
            ${days.length ? days.map(renderHealthDayStatus).join("") : `<p class="stats-footnote">No dated health imports yet.</p>`}
          </div>
        </section>
      </aside>
    </section>
  `, true);
}

function renderHealthActiveZoneMinutesPanel(summary) {
  const points = summary.points || [];
  if (!points.length) return "";
  const unit = summary.unit || "";
  const latest = summary.latest || {};
  const selectedDate = healthLoadSelection || latest.date || "";
  const selected = points.find((point) => point.date === selectedDate) || latest || {};
  const selectedText = selected.value == null
    ? "No data"
    : healthValueLabel(selected.value, unit);
  const providerText = summary.provider && summary.provider !== "combined"
    ? providerLabel(summary.provider)
    : "";
  const sourceText = [providerText, summary.source_label]
    .filter(Boolean)
    .join(" | ");
  const latestText = latest.value == null
    ? "No recent load"
    : `${shortHealthDate(latest.date)} | ${healthValueLabel(latest.value, unit)}`;
  const weeklyTotal = healthValueLabel(summary.this_week_total || 0, unit);
  const weeklyGuide = healthValueLabel(summary.weekly_guide || 0, unit);
  const previous = healthValueLabel(summary.previous_week_total || 0, unit);
  const status = summary.status || "building";
  return `
    <section class="stats-section health-load-section">
      <div class="health-load-panel ${escapeHtml(status)}">
        <div class="health-load-head">
          <div>
            <div class="eyebrow">Year intensity minutes</div>
            <h2>${escapeHtml(summary.metric_label || "Active Zone Minutes")}</h2>
          </div>
          <span>${escapeHtml(sourceText)}</span>
        </div>
        <div class="health-load-summary">
          <strong>${weeklyTotal}</strong>
          <span>${escapeHtml(summary.status_label || "Building")}</span>
          <small>7-day total | General guide ${weeklyGuide} | Previous ${previous}</small>
        </div>
        <p>${escapeHtml(summary.trend_message || "")}</p>
        <p class="stats-footnote">${escapeHtml(summary.distinction || "")}</p>
        <div class="health-load-dots" aria-label="Daily Active Zone Minutes for the last year">
          ${points.map((point) => renderHealthLoadDot(point, unit, selected.date || "")).join("")}
        </div>
        <div class="health-load-selected">
          <strong>${escapeHtml(selected.date ? shortHealthDate(selected.date) : "No day selected")}</strong>
          <span>${escapeHtml(selectedText)}</span>
          <small>${escapeHtml(healthLoadPointStatusLabel(selected.status))}</small>
        </div>
        <div class="health-load-foot">
          <span>Latest ${escapeHtml(latestText)}</span>
          <span>${Number(summary.current_week_samples || 0)} days this week</span>
        </div>
      </div>
    </section>
  `;
}

function renderHealthLoadDot(point, unit, selectedDate) {
  const status = point.status || "missing";
  const valueText = point.value == null ? "No data" : healthValueLabel(point.value, unit);
  const label = `${shortHealthDate(point.date)} ${valueText}`;
  const dateArg = escapeHtml(JSON.stringify(point.date || ""));
  const selected = point.date === selectedDate;
  return `
    <button
      type="button"
      class="health-load-dot ${escapeHtml(status)}${selected ? " selected" : ""}"
      title="${escapeHtml(label)}"
      aria-label="${escapeHtml(label)}"
      aria-pressed="${selected ? "true" : "false"}"
      onclick="selectHealthLoadPoint(${dateArg})"
    ></button>
  `;
}

function selectHealthLoadPoint(date) {
  if (!date) return;
  healthLoadSelection = date;
  renderHealthLabView();
}

function healthLoadPointStatusLabel(status) {
  return {
    good: "At or above daily guide",
    mixed: "Some intensity minutes",
    low: "Below half the daily guide",
    missing: "No data",
  }[status] || "No data";
}

function renderHealthMetricSemantics(items) {
  if (!items.length) return "";
  return `
    <section class="stats-section health-semantics-panel">
      <div class="section-heading">
        <div><div class="eyebrow">Source semantics</div><h2>What the activity numbers mean</h2></div>
      </div>
      <div class="health-semantics-grid">
        ${items.map((item) => `
          <article>
            <strong>${escapeHtml(item.label || item.metric_key || "Metric")}</strong>
            <p>${escapeHtml(item.meaning || "")}</p>
          </article>
        `).join("")}
      </div>
    </section>
  `;
}

function renderHealthWorkoutPanel(workouts) {
  if (!workouts.length) return "";
  return `
    <details class="stats-section health-workout-panel">
      <summary class="health-workout-summary">
        <h2>
          <span class="health-workout-title">
            <small class="eyebrow">Google Health exercise sessions</small>
            <span>Recent workouts</span>
          </span>
          <small class="health-workout-count">${workouts.length} shown</small>
          <span class="health-workout-chevron" aria-hidden="true"></span>
        </h2>
      </summary>
      <div class="health-workout-body">
        <p class="stats-footnote">Runs count when Google records a run session; there is no arbitrary five-minute pass/fail gate.</p>
        <div class="health-workout-grid">
          ${workouts.map(renderHealthWorkoutCard).join("")}
        </div>
      </div>
    </details>
  `;
}

function renderHealthWorkoutCard(workout) {
  const details = workout.details || {};
  const summary = details.workout_summary || {};
  const facts = [];
  if (summary.active_duration_minutes != null) facts.push(`${healthValueLabel(summary.active_duration_minutes, "")} min active`);
  if (summary.average_heart_rate_bpm != null) facts.push(`${healthValueLabel(summary.average_heart_rate_bpm, "")} bpm avg`);
  if (summary.distance_miles != null) facts.push(`${healthValueLabel(summary.distance_miles, "")} mi`);
  if (summary.calories_kcal != null) facts.push(`${healthValueLabel(summary.calories_kcal, "")} kcal workout`);
  if (summary.steps != null) facts.push(`${healthValueLabel(summary.steps, "")} steps`);
  if (summary.active_zone_minutes != null) facts.push(`${healthValueLabel(summary.active_zone_minutes, "")} AZM`);
  if (summary.average_speed_mph != null) facts.push(`${healthValueLabel(summary.average_speed_mph, "")} mph avg`);
  if (summary.average_pace_minutes_per_mile != null) facts.push(`${healthValueLabel(summary.average_pace_minutes_per_mile, "")} min/mi pace`);
  return `
    <article class="health-workout-card">
      <div>
        <span>${escapeHtml(shortHealthDate(workout.local_date || ""))}</span>
        <strong>${escapeHtml(details.display_name || workout.display_value || workout.metric_label || "Workout")}</strong>
      </div>
      <p>${facts.length ? facts.map(escapeHtml).join(" | ") : "Session details were not supplied by the source."}</p>
      <small>${escapeHtml(workout.source_device || providerLabel(workout.provider))}</small>
    </article>
  `;
}

function renderHealthSyncDebug(syncLog) {
  const failed = syncLog.find(
    (item) => item.status === "failed" && item.details?.google_health_debug,
  );
  if (!failed) return "";
  const debugText = JSON.stringify(failed.details.google_health_debug, null, 2);
  return `
    <details class="health-debug-panel">
      <summary>Latest Google Health sync debug</summary>
      <p>${escapeHtml(failed.message || "Google Health sync failed.")}</p>
      <pre>${escapeHtml(debugText)}</pre>
    </details>
  `;
}

function renderHealthStepDiagnostics(syncLog) {
  const latest = syncLog.find(
    (item) => item.provider === "google_health" && item.details?.step_diagnostics,
  );
  if (!latest) return "";
  const diagnostics = latest.details.step_diagnostics || {};
  const days = diagnostics.days || [];
  const fallbackTotal = days.reduce((sum, day) => sum + Number(day.steps || 0), 0);
  const total = Number(diagnostics.total_steps ?? fallbackTotal);
  const debugText = JSON.stringify(diagnostics, null, 2);
  return `
    <details class="health-debug-panel">
      <summary>Latest Google Health step import</summary>
      <p>${total.toLocaleString()} steps across ${days.length} day${days.length === 1 ? "" : "s"} from Google Health API.</p>
      <pre>${escapeHtml(debugText)}</pre>
    </details>
  `;
}

function renderHealthAutomationPanel(providers) {
  return `
    <section class="stats-section health-import-panel">
      <div class="section-heading">
        <div><div class="eyebrow">Automation</div><h2>Live connector status</h2></div>
      </div>
      <div class="health-provider-list">
        ${providers.map(renderHealthSyncSource).join("")}
      </div>
    </section>
  `;
}

function renderHealthSyncSource(provider) {
  const status = provider.connection_status || "needs_credentials";
  const statusLabel = {
    connected: "Connected",
    needs_credentials: "Needs credentials",
    ready_to_authorize: "Ready for login",
  }[status] || status.replaceAll("_", " ");
  return `
    <article>
      <div>
        <strong>${escapeHtml(provider.name)}</strong>
        <span>${escapeHtml(statusLabel)}</span>
      </div>
      <p>${escapeHtml(provider.next_step || provider.auth || "")}</p>
      ${provider.missing_env?.length ? `<small>${provider.missing_env.map(escapeHtml).join(" | ")}</small>` : `<small>${escapeHtml(provider.auth || "")}</small>`}
      <div class="operation-actions">
        ${renderHealthProviderAction(provider, status)}
      </div>
    </article>
  `;
}

function renderHealthProviderAction(provider, status) {
  if (provider.key === "withings" && status === "ready_to_authorize") {
    return `<button onclick="connectWithings()" ${healthBusy ? "disabled" : ""}>Connect</button>`;
  }
  if (provider.key === "google_health" && status === "ready_to_authorize") {
    return `<button onclick="connectGoogleHealth()" ${healthBusy ? "disabled" : ""}>Connect</button>`;
  }
  if (status === "connected") {
    return `<button onclick="syncHealthProvider('${escapeHtml(provider.key)}')" ${healthBusy ? "disabled" : ""}>Pull latest</button>`;
  }
  return `<button disabled>Connect</button>`;
}

function renderHealthTrendGrid(trends) {
  const visible = (trends || []).filter((series) => (series.points || []).length);
  if (!visible.length) {
    return `<p class="stats-footnote">No trend data yet. Connected sources will fill this automatically after sync.</p>`;
  }
  return `
    <div class="health-trend-grid">
      ${visible.map(renderHealthTrendCard).join("")}
    </div>
  `;
}

function renderHealthTrendCard(series) {
  const points = series.points || [];
  const latest = series.latest || points[points.length - 1] || {};
  const selectedDate = healthTrendSelection[series.key] || latest.date || "";
  const selected = points.find((point) => point.date === selectedDate) || latest;
  const selectedLabel = selected.date ? shortHealthDate(selected.date) : "No point";
  const selectedSamples = Number(selected.samples || 0);
  const rangeText = series.min === series.max
    ? healthValueLabel(series.min, series.unit)
    : `${healthValueLabel(series.min, series.unit)} to ${healthValueLabel(series.max, series.unit)}`;
  const dayCount = Number(series.days || points.length || 0);
  return `
    <article class="health-trend-card">
      <div>
        <strong>${escapeHtml(series.metric_label || series.metric_key || "Metric")}</strong>
        <span>${escapeHtml(providerLabel(series.provider))}</span>
      </div>
      ${renderHealthSparkline(series, selected.date)}
      <div class="health-trend-meta">
        <span>Latest ${latest.date ? escapeHtml(shortHealthDate(latest.date)) : ""} <strong>${healthValueLabel(latest.value, series.unit)}</strong></span>
        <span>${dayCount} data day${dayCount === 1 ? "" : "s"}</span>
        <span>Range ${rangeText}</span>
      </div>
      <div class="health-trend-detail">
        <span>${selected.date === latest.date ? "Selected latest" : "Selected"}</span>
        <strong>${escapeHtml(selectedLabel)} | ${healthValueLabel(selected.value, series.unit)}</strong>
        ${selectedSamples > 1 ? `<span>${selectedSamples} samples</span>` : ""}
      </div>
    </article>
  `;
}

function renderHealthSparkline(series, selectedDate) {
  const points = series.points || [];
  const numeric = points
    .map((point, index) => ({
      index,
      date: point.date,
      value: Number(point.value),
      samples: Number(point.samples || 0),
    }))
    .filter((point) => Number.isFinite(point.value));
  if (!numeric.length) return `<div class="health-sparkline-empty">No points</div>`;

  const width = 320;
  const height = 86;
  const pad = 10;
  const values = numeric.map((point) => point.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const step = numeric.length > 1 ? (width - pad * 2) / (numeric.length - 1) : 0;
  const coords = numeric.map((point, index) => {
    const x = numeric.length > 1 ? pad + index * step : width / 2;
    const y = pad + (height - pad * 2) - ((point.value - min) / range) * (height - pad * 2);
    return {
      point,
      x: Number(x.toFixed(2)),
      y: Number(y.toFixed(2)),
    };
  });
  const polyline = coords.map((point) => `${point.x},${point.y}`).join(" ");
  const selected = selectedDate || numeric[numeric.length - 1].date;
  const seriesKeyArg = escapeHtml(JSON.stringify(series.key || ""));
  const circles = coords.map((coord) => {
    const isSelected = coord.point.date === selected;
    const dateArg = escapeHtml(JSON.stringify(coord.point.date || ""));
    const label = `${series.metric_label || series.metric_key || "Metric"} ${shortHealthDate(coord.point.date)} ${healthValueLabel(coord.point.value, series.unit)}`;
    return `
      <circle
        cx="${coord.x}"
        cy="${coord.y}"
        r="${isSelected ? 4.8 : 3.6}"
        class="health-sparkline-point${isSelected ? " selected" : ""}"
        tabindex="0"
        role="button"
        aria-pressed="${isSelected ? "true" : "false"}"
        aria-label="${escapeHtml(label)}"
        onclick="event.stopPropagation(); selectHealthTrendPoint(${seriesKeyArg}, ${dateArg})"
        onkeydown="handleHealthTrendPointKey(event, ${seriesKeyArg}, ${dateArg})"
      ><title>${escapeHtml(label)}</title></circle>
    `;
  }).join("");
  return `
    <svg class="health-sparkline" viewBox="0 0 ${width} ${height}" role="img" aria-label="Health metric trend" onclick="selectNearestHealthTrendPoint(event, ${seriesKeyArg})">
      <line x1="${pad}" y1="${height - pad}" x2="${width - pad}" y2="${height - pad}" class="health-sparkline-axis"></line>
      <polyline points="${polyline}" class="health-sparkline-line"></polyline>
      ${circles}
    </svg>
  `;
}

function selectHealthTrendPoint(seriesKey, date) {
  if (!seriesKey || !date) return;
  healthTrendSelection[seriesKey] = date;
  renderHealthLabView();
}

function selectNearestHealthTrendPoint(event, seriesKey) {
  const trends = healthDashboard?.trends || [];
  const series = trends.find((item) => item.key === seriesKey);
  const points = (series?.points || []).filter((point) => Number.isFinite(Number(point.value)));
  if (!points.length) return;
  const rect = event.currentTarget.getBoundingClientRect();
  const ratio = rect.width ? Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1) : 1;
  const index = Math.round(ratio * (points.length - 1));
  selectHealthTrendPoint(seriesKey, points[index]?.date);
}

function handleHealthTrendPointKey(event, seriesKey, date) {
  if (!["Enter", " "].includes(event.key)) return;
  event.preventDefault();
  selectHealthTrendPoint(seriesKey, date);
}

function renderHealthCheck(check) {
  const evidence = check.evidence || [];
  const latest = evidence[0];
  const detail = latest
    ? `${escapeHtml(latest.metric_label)} | ${escapeHtml(latest.display_value || latest.provider)}`
    : escapeHtml(check.description || "");
  return `
    <article class="health-check${check.complete ? " complete" : ""}${check.required ? " required" : " optional"}">
      <div>
        <span>${check.required ? "Required" : "Optional"}</span>
        <h3>${escapeHtml(check.label)}</h3>
      </div>
      <strong>${check.complete ? "Found" : "Missing"}</strong>
      <p>${detail}</p>
      ${latest ? `<small>${escapeHtml(providerLabel(latest.provider))} ${formatDateTime(latest.observed_at)}</small>` : ""}
    </article>
  `;
}

function renderHealthObservation(item) {
  return `
    <article>
      <div>
        <strong>${escapeHtml(item.metric_label || item.metric_key)}</strong>
        <span>${escapeHtml(item.display_value || "")}</span>
      </div>
      <p>${escapeHtml(providerLabel(item.provider))}${item.source_device ? ` | ${escapeHtml(item.source_device)}` : ""}</p>
      <small>${escapeHtml(item.category)} | ${formatDateTime(item.observed_at)}</small>
    </article>
  `;
}

function renderHealthProvider(provider) {
  const metrics = provider.metrics || [];
  const statusLabel = provider.connection_status
    ? String(provider.connection_status).replaceAll("_", " ")
    : provider.status;
  return `
    <article>
      <div>
        <strong>${escapeHtml(provider.name)}</strong>
        <span>${escapeHtml(statusLabel)}</span>
      </div>
      <p>${escapeHtml(provider.device_scope || "")}</p>
      <small>${escapeHtml(provider.auth || "")}</small>
      <div class="health-provider-metrics">
        ${metrics.slice(0, 9).map((metric) => `<span>${escapeHtml(String(metric).replaceAll("_", " "))}</span>`).join("")}
      </div>
    </article>
  `;
}

function renderHealthDay(day) {
  return `
    <div>
      <span>${escapeHtml(day.local_date)}</span>
      <strong>${Number(day.observations || 0)}</strong>
      <small>${Number(day.metrics || 0)} metrics | ${Number(day.providers || 0)} sources</small>
    </div>
  `;
}

function renderHealthDayStatus(day) {
  const hasData = Boolean(day.has_data || Number(day.observations || 0) > 0);
  return `
    <div class="health-day-status${hasData ? " has-data" : " missing"}" title="${escapeHtml(day.local_date || "")}">
      <span>${escapeHtml(shortHealthDate(day.local_date))}</span>
      <i aria-hidden="true">${hasData ? "" : "X"}</i>
      <strong>${hasData ? `${Number(day.metrics || 0)} metrics` : "No data"}</strong>
    </div>
  `;
}

async function syncHealthProvider(provider) {
  healthBusy = true;
  healthMessage = `Checking ${providerLabel(provider)}...`;
  renderHealthLabView();
  try {
    const result = await api("/api/health/sync", { provider });
    healthDashboard = result.dashboard;
    healthMessage = result.message || "Health sync checked.";
  } catch (error) {
    healthMessage = error.message;
  } finally {
    healthBusy = false;
    renderHealthLabView();
  }
}

function connectWithings() {
  window.location.href = "/api/health/withings/connect";
}

function connectGoogleHealth() {
  window.location.href = "/api/health/google/connect";
}

function providerLabel(provider) {
  return {
    combined: "Combined",
    google_health: "Google Health",
    withings: "Withings",
  }[provider] || String(provider || "Unknown").replaceAll("_", " ");
}

function healthValueLabel(value, unit) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return "none";
  const decimals = Math.abs(numeric) >= 100 ? 0 : 1;
  const label = numeric.toLocaleString([], {
    maximumFractionDigits: decimals,
    minimumFractionDigits: Number.isInteger(numeric) ? 0 : Math.min(decimals, 1),
  });
  return `${label}${unit ? ` ${escapeHtml(unit)}` : ""}`;
}

function shortHealthDate(value) {
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return String(value || "");
  return parsed.toLocaleDateString([], { month: "short", day: "numeric" });
}

function renderReadingWorkspace(bundle, processor, options = {}) {
  const session = bundle.session || {};
  const details = session.details || {};
  const notes = bundle.notes || [];
  const sourceNotes = notes.filter((note) => note.note_type !== "summary");
  const summary = [...notes].reverse().find((note) => note.note_type === "summary");
  const active = session.status === "active";
  const embedded = Boolean(options.embedded);
  const recording = Boolean(dailyRecorder && dailyRecorder.state === "recording");
  const pendingAudio = sourceNotes.filter((note) => note.note_type === "audio" && !note.text).length;
  const canDirectRecord = window.isSecureContext && navigator.mediaDevices?.getUserMedia && ("MediaRecorder" in window);
  const captureLabel = recording
    ? "Stop & save note"
    : canDirectRecord
      ? "Start recording"
      : "Record or choose audio";
  return `
    <section id="reading-workspace" class="reading-workspace${embedded ? " reading-workspace-compact" : ""}">
      <div class="section-heading reading-notes-heading">
        <div><div class="eyebrow">Reading notes</div><h2>${escapeHtml(details.book_title || "Untitled book")}</h2></div>
        <span>${recording
          ? `<strong data-recording-start="${dailyRecordingWallStartedAt}">Recording 0:00</strong>`
          : active
            ? `Reading <strong data-session-start="${escapeHtml(session.started_at)}">${formatActiveSessionTime(session.started_at)}</strong>`
            : `Finished | ${Math.round(Number(session.duration_seconds || 0) / 60)} min`}</span>
      </div>
      ${active ? `
        <div class="reading-note-recorder${recording ? " is-recording" : ""}">
          <div>
            <strong>${recording ? "Listening for your reading notes" : "Voice capture"}</strong>
            <p>${recording
              ? "Keep reading or talking. Longer pauses are removed later without discarding what follows."
              : canDirectRecord
                ? "Save & close handles transcription, note organization, and export."
                : "This address uses your device recorder or audio picker; processing is still automatic."}</p>
          </div>
          <button class="${recording ? "reading-recording-action" : ""}" onclick="toggleReadingNotesCapture()" ${dailyBusy ? "disabled" : ""} aria-pressed="${recording ? "true" : "false"}">${captureLabel}</button>
          <input id="reading-audio-capture" class="reading-audio-capture" type="file" accept="audio/*" capture="user" hidden tabindex="-1" aria-hidden="true" onchange="uploadReadingAudioFile(this.files[0])">
        </div>
      ` : ""}
      ${sourceNotes.length ? `<div class="reading-note-list" aria-label="Reading notes">${sourceNotes.map(renderReadingNote).join("")}</div>` : ""}
      ${summary ? `<article class="reading-summary"><div class="eyebrow">Recall summary</div>${renderMarkdownText(summary.text)}</article>` : ""}
      ${dailyMessage ? `<div id="reading-action-status" class="operations-message">${escapeHtml(dailyMessage)}</div>` : ""}
      <details class="reading-note-options">
        <summary>Typed note and recovery</summary>
        <div class="reading-note-options-body">
          ${active ? `
            <div class="reading-note-entry">
              <label for="reading-quick-note">Typed note</label>
              <textarea id="reading-quick-note" rows="4" placeholder="Idea, question, correction, or connection"></textarea>
              <button onclick="saveReadingTextNote()" ${dailyBusy ? "disabled" : ""}>Save typed note</button>
            </div>
          ` : ""}
          <div class="reading-processing-actions">
            <button class="secondary" onclick="transcribeSavedReadingNotes()" ${dailyBusy || !pendingAudio ? "disabled" : ""}>Retry transcription</button>
            <button onclick="summarizeReadingNotes()" ${dailyBusy || !sourceNotes.length ? "disabled" : ""}>Rebuild organized notes</button>
            <button class="secondary" onclick="exportReadingNotes()" ${dailyBusy ? "disabled" : ""}>Export again</button>
            ${dailyExportMarkdown ? `<button class="secondary" onclick="downloadReadingMarkdown()">Download Markdown</button>` : ""}
          </div>
          <p class="operations-processor-status">Whisper: ${processor.whisper_installed ? "ready" : "not installed"} | FFmpeg: ${processor.silence_trim_enabled ? "pause trim on" : processor.ffmpeg_available ? "available" : "not found"} | LM Studio: local | Obsidian: ${processor.obsidian_configured ? "configured" : "Markdown fallback"}</p>
          ${active && !embedded ? `
            <div class="reading-finish">
              <label>Ending page or percent
                <input id="reading-end-position" maxlength="80" value="${escapeHtml(details.current_position || "")}" placeholder="Page 24 or 18%">
              </label>
              <label>Session note
                <input id="reading-session-note" maxlength="4000" placeholder="Optional">
              </label>
              <label>Sections or chapters completed
                <input id="reading-quantity" type="number" min="1" step="1" value="1">
              </label>
              <label>Next reading step
                <input id="reading-next-step" maxlength="1000" placeholder="Chapter 4, next section, or page 25">
              </label>
            </div>
          ` : ""}
        </div>
      </details>
      ${active && !embedded ? `<button class="reading-finish-primary" onclick="finishReadingSession()" ${dailyBusy ? "disabled" : ""}>Save & finish reading</button>` : ""}
    </section>
  `;
}

function renderReadingNote(note) {
  const transcriptionError = note.details?.transcription_error || "";
  const trimStatus = note.details?.ffmpeg_trim === "applied"
    ? " | silence trimmed"
    : note.details?.ffmpeg_trim === "failed"
      ? " | trim skipped"
      : "";
  const text = note.text
    ? escapeHtml(note.text)
    : note.has_audio
      ? transcriptionError
        ? `Transcription failed: ${escapeHtml(transcriptionError)}`
        : "Saved on the Hub computer. Transcription is still pending."
      : "Saved note";
  return `
    <article>
      <div><strong>${note.note_type === "audio" ? "Voice" : "Note"}</strong><span>${escapeHtml(note.created_at.slice(11, 16))}</span></div>
      <p>${text}</p>
      <small>${note.note_type === "audio" && note.details?.duration_seconds ? `${Math.round(Number(note.details.duration_seconds))} sec | ` : ""}${escapeHtml(note.status)}${trimStatus}</small>
      ${note.note_type === "audio" && !note.text ? `<button class="secondary note-retry" onclick="transcribeOneReadingNote('${escapeHtml(note.note_id)}')">${transcriptionError ? "Retry transcription" : "Transcribe this recording"}</button>` : ""}
    </article>
  `;
}

function renderMarkdownText(markdown) {
  return String(markdown || "")
    .split("\n")
    .filter((line) => line.trim())
    .map((line) => {
      const clean = escapeHtml(line.replace(/^#+\s*/, "").replace(/^[-*]\s*/, ""));
      if (/^#{1,3}\s/.test(line)) return `<h3>${clean}</h3>`;
      if (/^[-*]\s/.test(line)) return `<p class="reading-bullet">${clean}</p>`;
      return `<p>${clean}</p>`;
    })
    .join("");
}

async function startDailyRoutine(routineKey) {
  const details = dailyRoutineStartDetails(routineKey);
  await runDailyAction("Starting session...", "/api/daily/start", {
    routine_key: routineKey,
    details,
  });
}

function dailyRoutineStartDetails(routineKey) {
  const details = {};
  if (routineKey === "kindle") {
    details.book_title = document.querySelector("#reading-book-title")?.value.trim() || "Current book";
    details.start_position = document.querySelector("#reading-start-position")?.value.trim() || "";
    details.current_position = details.start_position;
  } else if (routineKey !== "rosetta_stone") {
    details.current_position = document.querySelector(`#routine-position-${routineKey}`)?.value.trim() || "";
    details.next_step = document.querySelector(`#routine-next-${routineKey}`)?.value.trim() || "";
  }
  return details;
}

async function openDailyRoutineSite(routineKey) {
  const routine = dailyOperations?.routines?.find((item) => item.key === routineKey);
  if (!routine?.external_url) return;
  if (routineKey === "rosetta_stone") {
    await openRosettaRoutine(routine);
    return;
  }
  window.open(routine.external_url, "_blank", "noopener");
  if (routine.active_session) {
    dailyMessage = `${routine.name} timer is already running.`;
    renderDailyOperationsSurface();
    return;
  }
  await runDailyAction(
    "Opening site and starting timer...",
    "/api/daily/start",
    { routine_key: routineKey, details: dailyRoutineStartDetails(routineKey) },
    `${routine.name} timer started.`,
  );
}

function openTrackedRosettaTab(url) {
  try {
    const studyTab = window.open("about:blank", "_blank");
    if (!studyTab) return null;
    try {
      studyTab.opener = null;
    } catch (_error) {
      // The parent still retains the close-only handle even if the browser
      // prevents clearing opener explicitly.
    }
    studyTab.location.href = url;
    return studyTab;
  } catch (_error) {
    return null;
  }
}

async function openRosettaRoutine(routine) {
  if (routine.today_complete) {
    window.open(routine.external_url, "_blank", "noopener");
    dailyMessage = "Rosetta is already complete today. Opening it without starting another session.";
    renderDailyOperationsSurface();
    return;
  }

  const studyTab = openTrackedRosettaTab(routine.external_url);
  if (!studyTab) {
    dailyMessage = "The browser blocked the Rosetta tab, so no timer was started. Allow popups and choose Start Rosetta again.";
    renderDailyOperationsSurface();
    return;
  }

  if (routine.active_session) {
    getRosettaSessionController()?.watch(studyTab, {
      sessionId: routine.active_session.session_id,
    });
    dailyMessage = "Rosetta reopened. Its existing session timer is still running.";
    renderDailyOperationsSurface();
    void getRosettaSessionController()?.check();
    return;
  }

  const result = await runDailyAction(
    "Opening Rosetta and starting its timer...",
    "/api/daily/start",
    { routine_key: "rosetta_stone", details: {} },
    "Rosetta timer started. Close its tab when you finish.",
  );
  const active = dailyOperations?.routines?.find(
    (item) => item.key === "rosetta_stone",
  )?.active_session;
  if (!result || !active) {
    dailyMessage = `${dailyMessage} Rosetta opened, but its timer is not running; return and choose Start Rosetta again.`;
    renderDailyOperationsSurface();
    return;
  }
  getRosettaSessionController()?.watch(studyTab, {
    sessionId: active.session_id,
  });
  void getRosettaSessionController()?.check();
}

async function quickCompleteDailyRoutine(routineKey) {
  await runDailyAction("Logging completion...", "/api/daily/complete", {
    routine_key: routineKey,
    quantity: 1,
    details: dailyRoutineStartDetails(routineKey),
  });
}

async function saveDailyRoutinePosition(routineKey) {
  await runDailyAction("Saving current position...", "/api/daily/profile", {
    routine_key: routineKey,
    current_position: document.querySelector(`#routine-position-${routineKey}`)?.value.trim() || "",
    next_step: document.querySelector(`#routine-next-${routineKey}`)?.value.trim() || "",
  }, "Position saved for next time.");
}

async function importKhanStats() {
  const statsText = document.querySelector("#khan-stats-import")?.value.trim() || "";
  if (!statsText) {
    dailyMessage = "Paste Khan stats rows first.";
    renderDailyOperationsSurface();
    return;
  }
  await runDailyAction("Importing Khan stats...", "/api/daily/khan/import", {
    stats_text: statsText,
  });
}

async function completeDailyRoutine(routineKey) {
  const routine = dailyOperations?.routines?.find((item) => item.key === routineKey);
  const active = routine?.active_session;
  if (!active) return;
  const isRosetta = routineKey === "rosetta_stone";
  if (isRosetta) getRosettaSessionController()?.stop();
  const quantity = isRosetta ? 1 : Number(document.querySelector(`#routine-quantity-${routineKey}`)?.value || 1);
  const note = isRosetta ? "" : document.querySelector(`#routine-note-${routineKey}`)?.value.trim() || "";
  const studyNotes = isRosetta ? "" : document.querySelector(`#routine-study-${routineKey}`)?.value.trim() || "";
  const details = isRosetta ? {} : {
    current_position: document.querySelector(`#routine-position-${routineKey}`)?.value.trim() || "",
    next_step: document.querySelector(`#routine-next-${routineKey}`)?.value.trim() || "",
    source_url: document.querySelector(`#routine-source-${routineKey}`)?.value.trim() || "",
  };
  await runDailyAction("Finishing session...", "/api/daily/complete", {
    routine_key: routineKey,
    session_id: active.session_id,
    quantity,
    note,
    study_notes: studyNotes,
    details,
  });
}

async function finishReadingSession(options = {}) {
  const session = dailyOperations?.reading_session?.session;
  if (!session || session.status !== "active") return false;
  if (dailyRecorder && dailyRecorder.state === "recording") {
    dailyMessage = "Stopping and saving the active voice note before finishing...";
    renderDailyOperationsSurface();
    const recordingSaved = await stopReadingRecording();
    if (!recordingSaved) {
      dailyMessage = `${dailyMessage || "The recording could not be saved."} Reading is still open.`;
      renderDailyOperationsSurface();
      return false;
    }
  }
  const sessionNote = document.querySelector("#reading-session-note")?.value.trim() || "";
  const readerPage = readingSelectedItemId ? currentReadingReaderPage(readingSelectedItemId) : 0;
  const endPosition = String(options.endPosition || "").trim()
    || document.querySelector("#reading-end-position")?.value.trim()
    || (readerPage ? `Page ${readerPage}` : "");
  const nextStep = document.querySelector("#reading-next-step")?.value.trim() || "";
  const quantity = Number(document.querySelector("#reading-quantity")?.value || 1);
  const closeReader = Boolean(options.closeReader);
  dailyBusy = true;
  dailyMessage = "Saving reading and organizing notes...";
  renderDailyOperationsSurface();
  const messages = [];
  let completedSession = false;
  try {
    const completed = await api("/api/daily/complete", {
      routine_key: "kindle",
      session_id: session.session_id,
      quantity,
      note: sessionNote,
      details: {
        end_position: endPosition,
        current_position: endPosition,
        next_step: nextStep,
      },
    });
    if (!completed.ok) throw new Error(completed.message || "Reading session could not be completed.");
    dailyOperations = completed.dashboard;
    if (completed.reading_item) updateReadingLibraryItem(completed.reading_item);
    completedSession = true;
    messages.push(endPosition ? `Saved ${endPosition}.` : "Reading saved.");

    const transcription = await api("/api/daily/reading/transcribe", {
      session_id: session.session_id,
    });
    if (transcription.ok && transcription.message && !/No untranscribed/.test(transcription.message)) {
      messages.push(transcription.message);
    } else if (!transcription.ok) {
      messages.push(`Transcription needs attention: ${transcription.message}`);
    }
    if (transcription.dashboard) dailyOperations = transcription.dashboard;

    const sourceNotes = dailyOperations?.reading_session?.notes || [];
    const hasTranscribedNotes = sourceNotes.some((note) => (
      (note.note_type === "audio" || note.note_type === "text") && String(note.text || "").trim()
    ));
    if (hasTranscribedNotes) {
      const summarized = await api("/api/daily/reading/summarize", {
        session_id: session.session_id,
      });
      if (summarized.ok) {
        messages.push("Notes organized.");
        if (summarized.dashboard) dailyOperations = summarized.dashboard;
      } else {
        messages.push(`Note organization needs attention: ${summarized.message}`);
      }
    }

    const exported = await api("/api/daily/reading/export", {
      session_id: session.session_id,
    });
    if (exported.ok) {
      dailyExportMarkdown = exported.markdown || "";
      messages.push(exported.obsidian_path
        ? `Saved to Obsidian: ${readingExportLabel(exported.obsidian_path)}.`
        : "Markdown is ready to download.");
      if (Array.isArray(exported.taxonomy_warnings) && exported.taxonomy_warnings.length) {
        messages.push(`Tag/index filing needs attention: ${exported.taxonomy_warnings.join(" ")}`);
      }
    } else {
      messages.push(`Export needs attention: ${exported.message}`);
    }
    if (closeReader) {
      readingSelectedItemId = "";
      readingReaderMessage = "";
      readingMessage = messages.join(" ");
    }
    dailyMessage = messages.join(" ");
  } catch (error) {
    dailyMessage = error.message;
    if (closeReader && completedSession) {
      readingSelectedItemId = "";
      readingReaderMessage = "";
      readingMessage = `${endPosition ? `Saved ${endPosition}. ` : ""}${error.message}`;
    }
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
  return completedSession;
}

async function cancelDailyRoutine(sessionId) {
  await runDailyAction("Cancelling session...", "/api/daily/cancel", { session_id: sessionId });
}

async function saveReadingTextNote() {
  const sessionId = dailyOperations?.reading_session?.session?.session_id;
  const text = document.querySelector("#reading-quick-note")?.value.trim() || "";
  if (!sessionId || !text) {
    dailyMessage = "Enter a reading note first.";
    renderDailyOperationsSurface();
    return;
  }
  await runDailyAction("Saving note...", "/api/daily/reading/note", {
    session_id: sessionId,
    text,
  });
}

async function toggleReadingNotesCapture() {
  if (dailyRecorder && dailyRecorder.state === "recording") {
    await stopReadingRecording();
    return;
  }
  if (window.isSecureContext && navigator.mediaDevices?.getUserMedia && ("MediaRecorder" in window)) {
    await startReadingRecording();
    return;
  }
  const capture = document.querySelector("#reading-audio-capture");
  if (capture) {
    capture.value = "";
    capture.click();
    return;
  }
  dailyMessage = "Audio capture is unavailable on this browser.";
  renderDailyOperationsSurface();
}

async function startReadingRecording() {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !("MediaRecorder" in window)) {
    dailyMessage = "Direct recording is blocked on this HTTP address. Use Record or choose audio; HTTPS will unlock the one-button recorder.";
    renderDailyOperationsSurface();
    return;
  }
  try {
    dailyRecorderStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const preferred = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "";
    dailyRecordingChunks = [];
    const recorderOptions = { audioBitsPerSecond: READING_RECORDING_BITS_PER_SECOND };
    if (preferred) recorderOptions.mimeType = preferred;
    try {
      dailyRecorder = new MediaRecorder(dailyRecorderStream, recorderOptions);
    } catch (_error) {
      dailyRecorder = new MediaRecorder(dailyRecorderStream, preferred ? { mimeType: preferred } : undefined);
    }
    dailyRecorder.addEventListener("dataavailable", (event) => {
      if (event.data?.size) dailyRecordingChunks.push(event.data);
    });
    dailyRecordingStartedAt = performance.now();
    dailyRecordingWallStartedAt = Date.now();
    dailyRecorder.start();
    dailyMessage = "Recording voice note...";
    renderDailyOperationsSurface();
  } catch (error) {
    dailyMessage = `Microphone unavailable: ${error.message}`;
    cleanupDailyRecorder();
    renderDailyOperationsSurface();
  }
}

async function stopReadingRecording() {
  if (!dailyRecorder || dailyRecorder.state !== "recording") return true;
  const recorder = dailyRecorder;
  const durationSeconds = Math.max(0, (performance.now() - dailyRecordingStartedAt) / 1000);
  const stopped = new Promise((resolve) => recorder.addEventListener("stop", resolve, { once: true }));
  recorder.stop();
  await stopped;
  const blob = new Blob(dailyRecordingChunks, { type: recorder.mimeType || "audio/webm" });
  cleanupDailyRecorder();
  return uploadReadingAudioBlob(blob, durationSeconds);
}

async function uploadReadingAudioFile(file) {
  if (!file) return false;
  return uploadReadingAudioBlob(file, 0);
}

async function uploadReadingAudioBlob(blob, durationSeconds) {
  const sessionId = dailyOperations?.reading_session?.session?.session_id;
  if (!sessionId) return;
  const uploadLimitMb = Number(dailyOperations?.processor?.upload_limit_mb || dailyOperations?.voice?.upload_limit_mb || 32);
  if (blob.size > uploadLimitMb * 1024 * 1024) {
    dailyMessage = `That voice note is over ${uploadLimitMb} MB. Split long recordings into smaller notes.`;
    renderDailyOperationsSurface();
    return false;
  }
  dailyBusy = true;
  dailyMessage = "Uploading voice note to the Hub computer...";
  renderDailyOperationsSurface();
  try {
    const audio = await fileToDataUrl(blob);
    const result = await api("/api/daily/reading/audio", {
      session_id: sessionId,
      audio,
      duration_seconds: durationSeconds,
    });
    if (!result.ok) throw new Error(result.message || "Voice note upload failed.");
    dailyOperations = result.dashboard;
    dailyMessage = result.message || "Voice note saved.";
    return true;
  } catch (error) {
    dailyMessage = error.message;
    return false;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

async function transcribeSavedReadingNotes() {
  const sessionId = dailyOperations?.reading_session?.session?.session_id;
  if (!sessionId) return;
  await runDailyAction("Transcribing saved audio on the Hub computer...", "/api/daily/reading/transcribe", {
    session_id: sessionId,
  });
  scrollToReadingStatus();
}

async function transcribeOneReadingNote(noteId) {
  await runDailyAction("Transcribing that saved recording on the Hub computer...", "/api/daily/reading/transcribe-note", {
    note_id: noteId,
  });
  scrollToReadingStatus();
}

async function summarizeReadingNotes() {
  const sessionId = dailyOperations?.reading_session?.session?.session_id;
  if (!sessionId) return;
  if (dailyRecorder && dailyRecorder.state === "recording") {
    dailyMessage = "Stopping and saving the active voice note before summarizing...";
    renderDailyOperationsSurface();
    await stopReadingRecording();
  }
  await runDailyAction("Building recall summary with LM Studio...", "/api/daily/reading/summarize", {
    session_id: sessionId,
  });
}

async function exportReadingNotes() {
  const sessionId = dailyOperations?.reading_session?.session?.session_id;
  if (!sessionId) return;
  if (dailyRecorder && dailyRecorder.state === "recording") {
    dailyMessage = "Stopping and saving the active voice note before exporting...";
    renderDailyOperationsSurface();
    await stopReadingRecording();
  }
  dailyBusy = true;
  dailyMessage = "Preparing Markdown note...";
  renderDailyOperationsSurface();
  try {
    const result = await api("/api/daily/reading/export", { session_id: sessionId });
    if (!result.ok) throw new Error(result.message || "Export failed.");
    dailyExportMarkdown = result.markdown || "";
    dailyMessage = result.obsidian_path
      ? `Saved to Obsidian: ${readingExportLabel(result.obsidian_path)}.`
      : "Markdown prepared. Use Download Markdown, or configure the Obsidian vault on the Hub computer.";
    if (Array.isArray(result.taxonomy_warnings) && result.taxonomy_warnings.length) {
      dailyMessage += ` Tag/index filing needs attention: ${result.taxonomy_warnings.join(" ")}`;
    }
  } catch (error) {
    dailyMessage = error.message;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
}

function readingExportLabel(path) {
  const parts = String(path || "").split(/[\\/]/).filter(Boolean);
  return parts.slice(-2).join(" / ") || "reading note";
}

function downloadReadingMarkdown() {
  if (!dailyExportMarkdown) return;
  const title = dailyOperations?.reading_session?.session?.details?.book_title || "Reading Notes";
  const blob = new Blob([dailyExportMarkdown], { type: "text/markdown;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${title.replace(/[^A-Za-z0-9 _-]/g, "").trim() || "Reading Notes"}.md`;
  link.click();
  URL.revokeObjectURL(link.href);
}

async function runDailyAction(message, endpoint, body, successMessage = "") {
  dailyBusy = true;
  dailyMessage = message;
  renderDailyOperationsSurface();
  let result = null;
  try {
    result = await api(endpoint, body);
    if (result.dashboard) dailyOperations = result.dashboard;
    if (!result.ok) throw new Error(result.message || "Daily operation failed.");
    dailyOperations = result.dashboard || await api("/api/daily");
    dailyMessage = result.message || successMessage || "Daily operations updated.";
  } catch (error) {
    dailyMessage = error.message;
    result = null;
  } finally {
    dailyBusy = false;
    renderDailyOperationsSurface();
  }
  return result;
}

function startDailyClock() {
  const update = () => {
    document.querySelectorAll("[data-session-start]").forEach((element) => {
      element.textContent = formatActiveSessionTime(element.dataset.sessionStart);
    });
    document.querySelectorAll("[data-recording-start]").forEach((element) => {
      const elapsed = Math.max(0, Date.now() - Number(element.dataset.recordingStart || Date.now()));
      const seconds = Math.floor(elapsed / 1000);
      element.textContent = `Recording ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    });
  };
  update();
  dailyClockId = window.setInterval(update, 1000);
}

function cleanupDailyClock() {
  if (dailyClockId) window.clearInterval(dailyClockId);
  dailyClockId = null;
}

function cleanupDailyRecorder() {
  dailyRecorderStream?.getTracks().forEach((track) => track.stop());
  dailyRecorderStream = null;
  dailyRecorder = null;
  dailyRecordingChunks = [];
  dailyRecordingStartedAt = 0;
  dailyRecordingWallStartedAt = 0;
}

function scrollToReadingStatus() {
  window.setTimeout(() => {
    document.querySelector("#reading-action-status")?.scrollIntoView({behavior: "smooth", block: "center"});
  }, 60);
}

function cleanupDailyOperations() {
  cleanupDailyClock();
  if (dailyRecorder?.state === "recording") dailyRecorder.stop();
  cleanupDailyRecorder();
}

async function renderReadingLibrary() {
  try {
    const [library, daily] = await Promise.all([
      api("/api/reading/library"),
      api("/api/daily").catch(() => null),
    ]);
    readingLibraryData = library;
    if (daily) dailyOperations = daily;
    readingMessage = "";
    renderReadingLibraryView();
  } catch (error) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">Local library</div>
        <h1>Reading Workspace</h1>
      </header>
      <section class="placeholder-panel"><h2>Library unavailable</h2><p>${escapeHtml(error.message)}</p></section>
    `, true);
  }
}

function renderReadingLibraryShell() {
  const data = readingLibraryData || {};
  const counts = data.counts || {};
  const roots = data.configured_roots || [];
  const latest = data.latest_scan || {};
  const statusText = readingScanBusy
    ? "Scanning configured folders..."
    : readingMessage || latest.message || "Ready for a metadata scan.";
  const lastScan = latest.finished_at ? formatDateTime(latest.finished_at) : "Not scanned";
  return `
    <header class="module-heading reading-library-heading">
      <div class="eyebrow">Local library</div>
      <h1>Reading Workspace</h1>
      <p>Open indexed PDFs, track your place, and attach notes without leaving the Hub.</p>
    </header>
    <section class="stats-overview reading-library-overview" aria-label="Reading library totals">
      ${metricCard("Indexed items", Number(counts.total || 0), `${Number(counts.books || 0)} books/docs`)}
      ${metricCard("Conversion needed", Number(counts.conversion_needed || 0), "MOBI/AZW metadata-only")}
      ${metricCard("Last scan", lastScan, readingStatusLabel(latest.status || "not_scanned"))}
    </section>
    <section class="reading-config-panel">
      <div class="section-heading">
        <div><div class="eyebrow">Library roots</div><h2>Configured folders</h2></div>
        <button onclick="scanReadingLibrary()" ${readingScanBusy ? "disabled" : ""}>${readingScanBusy ? "Scanning..." : "Scan library"}</button>
      </div>
      ${roots.length ? renderReadingRoots(roots) : renderReadingNoRoots()}
      <p class="reading-scan-status">${escapeHtml(statusText)}</p>
      ${renderReadingScanIssues(latest)}
    </section>
    ${renderReadingReaderPanel()}
    <section class="reading-library-panel">
      <div class="reading-library-controls">
        <label>Search
          <input id="reading-search" value="${escapeHtml(readingSearch)}" maxlength="200" placeholder="Title, filename, author, or path" oninput="readingSearch = this.value; renderReadingLibraryList()">
        </label>
        <label>Type
          <select id="reading-type-filter" onchange="readingTypeFilter = this.value; renderReadingLibraryList()">
            ${readingSelectOption("all", "All types", readingTypeFilter)}
            ${readingSelectOption("pdf", "PDF", readingTypeFilter)}
            ${readingSelectOption("epub", "EPUB", readingTypeFilter)}
            ${readingSelectOption("conversion", "MOBI/AZW", readingTypeFilter)}
          </select>
        </label>
        <label>Status
          <select id="reading-status-filter" onchange="readingStatusFilter = this.value; renderReadingLibraryList()">
            ${readingSelectOption("all", "All statuses", readingStatusFilter)}
            ${readingSelectOption("ready", "Metadata ready", readingStatusFilter)}
            ${readingSelectOption("conversion_needed", "Conversion needed", readingStatusFilter)}
            ${readingSelectOption("missing", "Missing", readingStatusFilter)}
          </select>
        </label>
        <label>View
          <select id="reading-view-filter" onchange="setReadingLibraryView(this.value)">
            ${readingSelectOption("shelf", "Shelf", readingLibraryView)}
            ${readingSelectOption("list", "Details", readingLibraryView)}
          </select>
        </label>
      </div>
      <div id="reading-filter-summary" class="reading-filter-summary">${readingFilterSummaryText(readingFilteredItems())}</div>
      <div id="reading-library-list" class="reading-library-list reading-library-${escapeHtml(readingLibraryView)}">
        ${renderReadingLibraryItems(readingFilteredItems())}
      </div>
    </section>
  `;
}

function renderReadingRoots(roots) {
  return `
    <div class="reading-root-list">
      ${roots.map((root) => `
        <article class="${root.exists ? "" : "warning"}">
          <strong>${escapeHtml(root.label || "Library root")}</strong>
          <span>${root.exists ? "available" : "not found"}</span>
          <code>${escapeHtml(root.path || "")}</code>
        </article>
      `).join("")}
    </div>
  `;
}

function renderReadingNoRoots() {
  return `
    <article class="reading-empty-state">
      <strong>No library roots configured</strong>
      <p>Set <code>CODEX_READING_LIBRARY_DIRS</code> before starting <code>python web_app.py</code>.</p>
      <code>$env:CODEX_READING_LIBRARY_DIRS = "C:\\Path\\To\\Books;D:\\Downloads"</code>
    </article>
  `;
}

function renderReadingScanIssues(latest) {
  const errors = latest?.details?.errors || [];
  if (!errors.length) return "";
  const count = Number(latest.error_count || errors.length);
  return `
    <details class="reading-scan-issues">
      <summary>${count} scan issue${count === 1 ? "" : "s"}</summary>
      ${errors.slice(0, 8).map((error) => `
        <p><strong>${escapeHtml(error.root || error.path || "Path")}</strong><br>${escapeHtml(error.message || "Scan issue")}</p>
      `).join("")}
    </details>
  `;
}

function readingSelectOption(value, label, selected) {
  return `<option value="${escapeHtml(value)}" ${selected === value ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function setReadingLibraryView(view) {
  readingLibraryView = view === "list" ? "list" : "shelf";
  renderReadingLibraryList();
}

async function scanReadingLibrary() {
  if (readingScanBusy) return;
  readingScanBusy = true;
  readingMessage = "Scanning configured folders...";
  renderReadingLibraryView();
  try {
    const result = await api("/api/reading/scan", {});
    readingLibraryData = result;
    readingMessage = result.latest_scan?.message || "Library scan complete.";
  } catch (error) {
    readingMessage = error.message;
  } finally {
    readingScanBusy = false;
    renderReadingLibraryView();
  }
}

function renderReadingLibraryList() {
  const items = readingFilteredItems();
  const summary = document.querySelector("#reading-filter-summary");
  const list = document.querySelector("#reading-library-list");
  if (summary) summary.textContent = readingFilterSummaryText(items);
  if (list) {
    list.className = `reading-library-list reading-library-${readingLibraryView}`;
    list.innerHTML = renderReadingLibraryItems(items);
  }
}

function readingFilteredItems() {
  const items = readingLibraryData?.items || [];
  const query = readingSearch.trim().toLowerCase();
  return items.filter((item) => {
    if (readingTypeFilter !== "all" && item.type_bucket !== readingTypeFilter) return false;
    if (readingStatusFilter !== "all" && item.scan_status !== readingStatusFilter) return false;
    if (!query) return true;
    return [
      item.display_title,
      item.collection_title,
      item.section_title,
      item.relative_path,
      item.file_name,
      item.author,
      item.extension,
      item.type_bucket,
      item.scan_status,
      item.path,
      item.root_label,
    ].some((value) => String(value || "").toLowerCase().includes(query));
  });
}

function readingFilterSummaryText(items) {
  const total = Number(readingLibraryData?.counts?.total || 0);
  return `${items.length}/${total} item${total === 1 ? "" : "s"} shown`;
}

function renderReadingLibraryItems(items) {
  if (!items.length) {
    return `<article class="reading-empty-state"><strong>No matching library items</strong><p>Adjust the filters or scan configured roots.</p></article>`;
  }
  if (readingLibraryView === "shelf") {
    return items.map((item) => renderReadingShelfItem(item)).join("");
  }
  return readingLibraryBlocks(items).map((block) => {
    if (block.type === "group") return renderReadingLibraryGroup(block);
    return renderReadingLibraryItem(block.item);
  }).join("");
}

function renderReadingReaderPanel() {
  const item = readingSelectedItem();
  if (!item) return "";
  const canRead = readingCanReadPdf(item);
  const position = item.position || {};
  const info = readingPdfInfo(item);
  const renderedReader = canRead && info?.renderer_available && Number(info.page_count || 0) > 0;
  const pageCount = Number(info?.page_count || 0);
  const page = readingClampedPage(item, readingReaderPage(item), pageCount);
  const pageValue = page ? String(page) : "";
  const readerUrl = canRead ? readingPdfUrl(item, page) : "";
  const itemId = item.item_id || "";
  if (renderedReader) {
    return `
      <section id="reading-reader" class="reading-reader-panel reading-reader-immersive">
        ${renderReadingPdfReader(item, page, pageCount)}
        ${position.last_completed_range ? `<p class="reading-reader-context">Last completed: ${escapeHtml(position.last_completed_range)}</p>` : ""}
        ${renderReadingInlineNotes(item)}
      </section>
    `;
  }
  return `
    <section id="reading-reader" class="reading-reader-panel">
      <div class="section-heading">
        <div>
          <div class="eyebrow">${canRead ? "Reader" : "Reading tracker"}</div>
          <h2>${escapeHtml(item.display_title || item.file_name || "Selected item")}</h2>
        </div>
        <button class="secondary" onclick="${canRead ? `saveAndCloseReadingReader('${escapeHtml(itemId)}')` : "closeReadingReader()"}">${canRead ? "Save & close" : "Close"}</button>
      </div>
      ${readingReaderMessage ? `<p class="reading-reader-message">${escapeHtml(readingReaderMessage)}</p>` : ""}
      <div class="reading-reader-toolbar">
        ${renderedReader ? `<div class="reading-page-readout">Page <strong id="reading-current-page">${escapeHtml(pageValue || "1")}</strong>${pageCount ? ` / ${pageCount}` : ""}</div>` : ""}
        <button class="secondary" onclick="stepReadingPdfPage('${escapeHtml(itemId)}', -1)" ${renderedReader ? "" : "disabled"}>Previous</button>
        <button class="secondary" onclick="stepReadingPdfPage('${escapeHtml(itemId)}', 1)" ${renderedReader ? "" : "disabled"}>Next</button>
        <label>Page
          <input id="reading-reader-page" type="number" min="1" step="1" value="${escapeHtml(pageValue)}" placeholder="Page">
        </label>
        <button onclick="goToReadingPdfPage('${escapeHtml(itemId)}')" ${canRead ? "" : "disabled"}>Go</button>
        <button class="secondary" onclick="toggleReadingNotesCapture()" ${canRead ? "" : "disabled"}>Notes</button>
      </div>
      ${canRead && info && !renderedReader ? `<p class="reading-reader-context">${escapeHtml(info.message || "Page-aware reader is unavailable, so this fallback can only save the Jump field.")}</p>` : ""}
      ${position.last_completed_range ? `<p class="reading-reader-context">Last completed: ${escapeHtml(position.last_completed_range)}</p>` : ""}
      ${renderedReader ? renderReadingPdfReader(item, page, pageCount) : canRead ? `
        <iframe id="reading-pdf-frame" class="reading-pdf-frame" src="${escapeHtml(readerUrl)}" title="${escapeHtml(item.display_title || item.file_name || "PDF reader")}"></iframe>
      ` : `
        <article class="reading-empty-state">
          <strong>${escapeHtml(readingUnsupportedMessage(item))}</strong>
          <p>You can still save a manual locator and use the Daily notes workflow, but in-Hub reading currently opens PDF files only.</p>
        </article>
      `}
      ${renderReadingInlineNotes(item)}
    </section>
  `;
}

function renderReadingPdfReader(item, currentPage, pageCount) {
  return renderReadingPdfSinglePage(item, currentPage, pageCount);
}

function renderReadingPdfSinglePage(item, currentPage, pageCount) {
  const itemId = item.item_id || "";
  const pageValue = String(currentPage || 1);
  const recording = Boolean(dailyRecorder && dailyRecorder.state === "recording");
  return `
    <div id="reading-pdf-single" class="reading-pdf-single reading-pdf-fit-width" data-page="${currentPage}" tabindex="0" role="button" onclick="handleReadingPageTap(event, '${escapeHtml(itemId)}')" onkeydown="handleReadingPageKey(event, '${escapeHtml(itemId)}')">
      <div class="reading-pdf-reader-bar" onclick="event.stopPropagation()" onkeydown="event.stopPropagation()">
        <div class="reading-page-readout">Page <strong id="reading-current-page">${escapeHtml(pageValue)}</strong>${pageCount ? ` / ${pageCount}` : ""}</div>
        <div class="reading-pdf-reader-actions">
          <label>Page
            <input id="reading-reader-page" type="number" min="1" step="1" value="${escapeHtml(pageValue)}" placeholder="Page">
          </label>
          <button onclick="goToReadingPdfPage('${escapeHtml(itemId)}')">Go</button>
          <button class="${recording ? "reading-recording-action" : "secondary"}" onclick="toggleReadingNotesCapture()" ${dailyBusy ? "disabled" : ""} aria-pressed="${recording ? "true" : "false"}">${recording ? "Stop note" : "Notes"}</button>
          <button class="secondary" onclick="saveAndCloseReadingReader('${escapeHtml(itemId)}')" ${dailyBusy ? "disabled" : ""}>${dailyBusy ? "Finishing..." : "Save & close"}</button>
        </div>
      </div>
      <article class="reading-pdf-single-page">
        <img src="${escapeHtml(readingPdfPageImageUrl(item, currentPage))}" alt="${escapeHtml((item.display_title || item.file_name || "PDF") + " page " + currentPage)}" onload="setReadingReaderPage('${escapeHtml(itemId)}', ${currentPage})">
      </article>
    </div>
  `;
}

function readingSessionBundleForItem(item) {
  const bundle = dailyOperations?.reading_session;
  const session = bundle?.session || {};
  const details = session.details || {};
  if (!bundle || !session.session_id) return null;
  return String(details.reading_item_id || "") === String(item?.item_id || "") ? bundle : null;
}

function renderReadingInlineNotes(item) {
  if (!readingCanReadPdf(item)) return "";
  const bundle = dailyOperations?.reading_session;
  const session = bundle?.session || {};
  const details = session.details || {};
  const attached = readingSessionBundleForItem(item);
  if (attached) {
    return `
      <div id="reading-reader-notes" class="reading-reader-notes">
        ${renderReadingWorkspace(attached, dailyOperations?.processor || {}, {embedded: true})}
      </div>
    `;
  }
  if (session?.status === "active") {
    return `
      <section id="reading-reader-notes" class="reading-reader-notes reading-reader-notes-empty">
        <div class="eyebrow">Notes</div>
        <h2>Notes are switching</h2>
        <p>Open this file again if the note controls do not appear after the session refresh.</p>
      </section>
    `;
  }
  return `
    <section id="reading-reader-notes" class="reading-reader-notes reading-reader-notes-empty">
      <div class="eyebrow">Notes</div>
      <h2>No active notes for this file</h2>
      <p>Open the reader from this card to start a Reading session, then notes and finish controls will stay here under the page.</p>
    </section>
  `;
}

function handleReadingPageTap(event, itemId) {
  const target = event.currentTarget;
  if (!target) return;
  const rect = target.getBoundingClientRect();
  const x = event.clientX - rect.left;
  stepReadingPdfPage(itemId, x < rect.width / 2 ? -1 : 1);
}

function handleReadingPageKey(event, itemId) {
  if (event.key === "ArrowLeft" || event.key === "PageUp") {
    event.preventDefault();
    stepReadingPdfPage(itemId, -1);
  }
  if (event.key === "ArrowRight" || event.key === "PageDown" || event.key === " ") {
    event.preventDefault();
    stepReadingPdfPage(itemId, 1);
  }
}

function readingSelectedItem() {
  const items = readingLibraryData?.items || [];
  return items.find((item) => item.item_id === readingSelectedItemId) || null;
}

function readingPdfInfo(item) {
  return readingPdfInfos[item?.item_id || ""] || null;
}

function readingCanReadPdf(item) {
  return item?.scan_status === "ready" && item?.type_bucket === "pdf" && item?.extension === "pdf";
}

function readingUnsupportedMessage(item) {
  if (item?.scan_status === "missing") return "This item is missing from disk.";
  if (item?.scan_status === "conversion_needed") return "This file needs conversion before the Hub can read it.";
  if (item?.type_bucket === "epub") return "EPUB files are indexed, but the EPUB reader is not built yet.";
  return "This file type is not readable in the Hub yet.";
}

function readingPdfUrl(item, page = 0) {
  const base = `/api/reading/file/${encodeURIComponent(item.item_id || "")}`;
  const cleanPage = Math.max(0, Math.floor(Number(page || 0)));
  return cleanPage ? `${base}#page=${cleanPage}` : base;
}

function readingPdfPageImageUrl(item, page) {
  return `/api/reading/pdf-page/${encodeURIComponent(item.item_id || "")}/${Math.max(1, Math.floor(Number(page || 1)))}.png`;
}

function readingPdfThumbnailUrl(item) {
  return `/api/reading/pdf-thumb/${encodeURIComponent(item.item_id || "")}.png`;
}

async function loadReadingPdfInfo(itemId, force = false) {
  if (!itemId) return null;
  if (!force && readingPdfInfos[itemId]) return readingPdfInfos[itemId];
  try {
    const info = await api(`/api/reading/pdf-info/${encodeURIComponent(itemId)}`);
    readingPdfInfos[itemId] = info;
  } catch (error) {
    readingPdfInfos[itemId] = {
      ok: false,
      renderer_available: false,
      page_count: 0,
      message: error.message,
    };
  }
  return readingPdfInfos[itemId];
}

function readingClampedPage(item, page, pageCount = 0) {
  const fallback = Number(readingReaderPages[item?.item_id] || 0) || 1;
  const raw = Number(page || fallback || 1);
  const clean = Math.max(1, Math.floor(raw));
  return pageCount ? Math.min(clean, pageCount) : clean;
}

function readingLocatorPage(locator) {
  const match = String(locator || "").match(/\bpage\s*(\d+)\b/i) || String(locator || "").match(/^\s*(\d+)\s*$/);
  return match ? Math.max(1, Math.floor(Number(match[1]))) : 0;
}

function readingReaderPage(item) {
  const itemId = item?.item_id || "";
  const override = Number(readingReaderPages[itemId] || 0);
  if (itemId && itemId === readingSelectedItemId && override > 0) return override;
  const savedPage = readingLocatorPage(item?.position?.locator_value || "");
  if (savedPage > 0) return savedPage;
  return override > 0 ? override : 0;
}

function syncReadingReaderPageFromItem(item) {
  const itemId = item?.item_id || "";
  if (!itemId) return 0;
  const savedPage = readingLocatorPage(item?.position?.locator_value || "");
  if (savedPage > 0) {
    readingReaderPages[itemId] = savedPage;
    return savedPage;
  }
  delete readingReaderPages[itemId];
  return 0;
}

function setReadingReaderPage(itemId, page) {
  const cleanPage = Math.max(1, Math.floor(Number(page || 1)));
  readingReaderPages[itemId] = cleanPage;
  const readout = document.querySelector("#reading-current-page");
  if (readout) readout.textContent = String(cleanPage);
  const input = document.querySelector("#reading-reader-page");
  if (input && document.activeElement !== input) input.value = String(cleanPage);
  return cleanPage;
}

function closeReadingReader() {
  readingSelectedItemId = "";
  readingReaderMessage = "";
  renderReadingLibraryView();
}

function afterRenderReadingReader(itemId, page = 0) {
  requestAnimationFrame(() => {
    const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
    const info = readingPdfInfo(item);
    const desiredPage = readingClampedPage(item, page || readingReaderPage(item), Number(info?.page_count || 0));
    if (info?.renderer_available) setReadingReaderPage(itemId, desiredPage);
    document.querySelector("#reading-reader")?.scrollIntoView({behavior: "smooth", block: "start"});
  });
}

function stepReadingPdfPage(itemId, delta) {
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  const info = readingPdfInfo(item);
  const current = currentReadingReaderPage(itemId) || readingReaderPage(item);
  const next = readingClampedPage(item, current + Number(delta || 0), Number(info?.page_count || 0));
  setReadingReaderPage(itemId, next);
  renderReadingLibraryView();
  afterRenderReadingReader(itemId, next);
}

function goToReadingPdfPage(itemId) {
  const page = Math.max(1, Math.floor(Number(document.querySelector("#reading-reader-page")?.value || 1)));
  readingReaderPages[itemId] = page;
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  if (document.querySelector("#reading-pdf-single")) {
    const info = readingPdfInfo(item);
    const next = readingClampedPage(item, page, Number(info?.page_count || 0));
    setReadingReaderPage(itemId, next);
    renderReadingLibraryView();
    afterRenderReadingReader(itemId, next);
    return;
  }
  const frame = document.querySelector("#reading-pdf-frame");
  if (item && frame) frame.src = readingPdfUrl(item, page);
}

function currentReadingReaderPage(itemId) {
  const single = document.querySelector("#reading-pdf-single");
  if (single) return Math.max(1, Math.floor(Number(single.dataset.page || readingReaderPages[itemId] || 1)));
  return Math.max(1, Math.floor(Number(document.querySelector("#reading-reader-page")?.value || readingReaderPages[itemId] || 1)));
}

function forceReadingLibraryItemSavedPage(itemId, page) {
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  if (!item) return;
  item.position = {
    ...(item.position || {}),
    locator_type: "page",
    locator_value: `Page ${page}`,
  };
}

async function saveAndCloseReadingReader(itemId) {
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  const page = currentReadingReaderPage(itemId);
  const attached = readingSessionBundleForItem(item);
  setReadingReaderPage(itemId, page);
  if (attached?.session?.status === "active") {
    return finishReadingSession({
      endPosition: `Page ${page}`,
      closeReader: true,
    });
  }
  return saveReadingReaderPage(itemId, true);
}

async function saveReadingReaderPage(itemId, closeAfter = false) {
  const page = currentReadingReaderPage(itemId);
  const locator = `Page ${page}`;
  setReadingReaderPage(itemId, page);
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  const position = item?.position || {};
  readingPositionBusy = itemId;
  readingReaderMessage = closeAfter ? "Saving reader page and closing..." : "Saving reader page...";
  renderReadingLibraryView();
  try {
    const result = await api("/api/reading/position", {
      item_id: itemId,
      locator_type: "page",
      locator_value: locator,
      percent: position.percent || 0,
      section_label: position.section_label || "",
      note: position.note || "",
    });
    if (!result.ok) throw new Error(result.message || "Reader page could not be saved.");
    if (result.library) readingLibraryData = result.library;
    else updateReadingLibraryItem(result.item);
    if (result.item) updateReadingLibraryItem(result.item);
    if (result.dashboard) dailyOperations = result.dashboard;
    forceReadingLibraryItemSavedPage(itemId, page);
    setReadingReaderPage(itemId, page);
    if (closeAfter) {
      readingSelectedItemId = "";
      readingReaderMessage = "";
      readingMessage = `Saved ${locator}.`;
      return;
    }
    readingReaderMessage = `Saved ${locator}.`;
  } catch (error) {
    readingReaderMessage = error.message;
  } finally {
    readingPositionBusy = "";
    renderReadingLibraryView();
    if (!closeAfter) afterRenderReadingReader(itemId, page);
  }
}

function readingLibraryBlocks(items) {
  const counts = new Map();
  items.forEach((item) => {
    const collection = readingCollectionTitle(item);
    if (!collection) return;
    counts.set(collection, (counts.get(collection) || 0) + 1);
  });
  const grouped = new Map();
  const blocks = [];
  items.forEach((item) => {
    const collection = readingCollectionTitle(item);
    if (collection && counts.get(collection) > 1) {
      if (!grouped.has(collection)) grouped.set(collection, []);
      grouped.get(collection).push(item);
      return;
    }
    blocks.push({ type: "item", item });
  });
  grouped.forEach((groupItems, collection) => {
    blocks.push({ type: "group", collection, items: groupItems });
  });
  return blocks.sort((a, b) => readingBlockLabel(a).localeCompare(readingBlockLabel(b), undefined, { numeric: true, sensitivity: "base" }));
}

function readingBlockLabel(block) {
  return block.type === "group"
    ? block.collection
    : (block.item.display_title || block.item.file_name || "");
}

function renderReadingLibraryGroup(block) {
  const open = readingSearch.trim() ? " open" : "";
  const conversionCount = block.items.filter((item) => item.scan_status === "conversion_needed").length;
  const status = conversionCount ? `${conversionCount} conversion needed` : "metadata ready";
  return `
    <details class="reading-library-group"${open}>
      <summary>
        <span><strong>${escapeHtml(block.collection)}</strong><small>${block.items.length} file${block.items.length === 1 ? "" : "s"} | ${escapeHtml(status)}</small></span>
      </summary>
      <div class="reading-library-group-items">
        ${block.items.map((item) => renderReadingLibraryItem(item, true)).join("")}
      </div>
    </details>
  `;
}

function renderReadingShelfItem(item) {
  const status = item.scan_status || "ready";
  const statusClass = status.replaceAll("_", "-");
  const itemId = item.item_id || "";
  const position = item.position || {};
  const savedPage = readingLocatorPage(position.locator_value || "");
  const disabled = status === "missing" || readingPositionBusy === itemId;
  const progressLabel = savedPage
    ? `Page ${savedPage}`
    : position.locator_value || position.section_label || readingTypeLabel(item.type_bucket);
  return `
    <article class="reading-shelf-item ${statusClass}">
      ${renderReadingShelfCover(item, itemId, disabled)}
      <div class="reading-shelf-body">
        <span class="reading-type-chip">${escapeHtml(readingTypeLabel(item.type_bucket))}</span>
        <h2 title="${escapeHtml(item.display_title || item.file_name || "Untitled")}">${escapeHtml(item.display_title || item.file_name || "Untitled")}</h2>
        <p>${escapeHtml(item.author || item.collection_title || "Unknown")}</p>
        <small>${escapeHtml(progressLabel || readingStatusLabel(status))}</small>
      </div>
    </article>
  `;
}

function renderReadingShelfCover(item, itemId = "", disabled = false) {
  const type = readingTypeLabel(item.type_bucket);
  const openAttrs = disabled
    ? ""
    : ` onclick="startReadingLibraryItem('${escapeHtml(itemId)}')" tabindex="0" role="button" onkeydown="if(event.key === 'Enter' || event.key === ' '){ event.preventDefault(); startReadingLibraryItem('${escapeHtml(itemId)}'); }"`;
  if (readingCanReadPdf(item)) {
    return `
      <figure class="reading-cover reading-cover-pdf"${openAttrs}>
        <img src="${escapeHtml(readingPdfThumbnailUrl(item))}" loading="lazy" alt="${escapeHtml((item.display_title || item.file_name || "PDF") + " cover preview")}" onerror="this.closest('.reading-cover')?.classList.add('image-failed'); this.remove();">
        <figcaption>${escapeHtml((item.extension || "PDF").toUpperCase())}</figcaption>
      </figure>
    `;
  }
  return `
    <figure class="reading-cover reading-cover-generic"${openAttrs}>
      <div>
        <strong>${escapeHtml((item.extension || type || "DOC").toUpperCase())}</strong>
        <span></span><span></span><span></span><span></span>
      </div>
      <figcaption>${escapeHtml(type)}</figcaption>
    </figure>
  `;
}

function renderReadingLibraryItem(item, insideGroup = false) {
  const status = item.scan_status || "ready";
  const statusClass = status.replaceAll("_", "-");
  const canReadPdf = readingCanReadPdf(item);
  const metadataNote = canReadPdf
    ? "Ready for the Hub PDF reader."
    : status === "conversion_needed"
      ? "Metadata only. Calibre conversion belongs to a later slice."
      : item.type_bucket === "epub"
        ? "Metadata indexed. EPUB reader is not built yet; Calibre is for MOBI/AZW conversion."
        : "Metadata indexed.";
  return `
    <article class="reading-library-item ${statusClass}">
      <div class="reading-item-main">
        <div>
          <span class="reading-type-chip">${escapeHtml(readingTypeLabel(item.type_bucket))}</span>
          <h2>${escapeHtml(item.display_title || item.file_name || "Untitled")}</h2>
          ${item.author ? `<p>${escapeHtml(item.author)}</p>` : ""}
          ${renderReadingItemContext(item, insideGroup)}
        </div>
        <strong>${escapeHtml(readingStatusLabel(status))}</strong>
      </div>
      <div class="reading-item-meta">
        <span>${escapeHtml((item.extension || "").toUpperCase())}</span>
        <span>${formatFileSize(item.file_size)}</span>
        <span>${formatDateTime(item.modified_at)}</span>
        <span>${escapeHtml(item.root_label || "root")}</span>
      </div>
      <p>${escapeHtml(metadataNote)}</p>
      <code title="${escapeHtml(item.path || "")}">${escapeHtml(item.relative_path || item.path || "")}</code>
      ${renderReadingPositionPanel(item)}
    </article>
  `;
}

function renderReadingPositionPanel(item) {
  const status = item.scan_status || "ready";
  const position = item.position || {};
  const itemId = item.item_id || "";
  const canReadPdf = readingCanReadPdf(item);
  const disabled = status === "missing" || readingPositionBusy === itemId;
  const locatorId = readingFieldId("reading-locator", itemId);
  const percentId = readingFieldId("reading-percent", itemId);
  const sectionId = readingFieldId("reading-section", itemId);
  const noteId = readingFieldId("reading-note", itemId);
  const updated = position.updated_at ? `Saved ${formatDateTime(position.updated_at)}` : "No saved position";
  const savedPage = readingLocatorPage(position.locator_value || "");
  const current = canReadPdf
    ? (savedPage ? `Saved page ${savedPage}` : "")
    : (position.locator_value || position.section_label || "");
  const lastRange = position.last_completed_range ? `Last completed: ${position.last_completed_range}` : "";
  const lastOpened = position.last_opened_at ? `Opened ${formatDateTime(position.last_opened_at)}` : "";
  return `
    <div class="reading-position-panel">
      <div class="reading-position-summary">
        <strong>${escapeHtml(current || "Position not set")}</strong>
        <span>${escapeHtml([updated, lastOpened, lastRange].filter(Boolean).join(" | "))}</span>
      </div>
      <div class="reading-position-fields">
        ${canReadPdf ? `
          <div class="reading-saved-page">
            <span>Saved page</span>
            <strong>${savedPage ? escapeHtml(String(savedPage)) : "Not set"}</strong>
          </div>
          <input id="${locatorId}" type="hidden" value="${escapeHtml(position.locator_value || "")}">
        ` : `
          <label>Locator
            <input id="${locatorId}" maxlength="200" value="${escapeHtml(position.locator_value || "")}" placeholder="Page, chapter, section, or percent">
          </label>
        `}
        <label>Percent
          <input id="${percentId}" type="number" min="0" max="100" step="0.1" value="${Number(position.percent || 0) || ""}">
        </label>
        <label>Next section
          <input id="${sectionId}" maxlength="300" value="${escapeHtml(position.section_label || "")}" placeholder="Chapter, section, or range">
        </label>
        <label>Note
          <input id="${noteId}" maxlength="1000" value="${escapeHtml(position.note || "")}" placeholder="Optional">
        </label>
      </div>
      <div class="reading-position-actions">
        <button onclick="startReadingLibraryItem('${escapeHtml(itemId)}')" ${disabled ? "disabled" : ""}>${readingPositionBusy === itemId ? "Opening..." : canReadPdf ? "Read" : "Track notes"}</button>
        <button class="secondary" onclick="saveReadingItemPosition('${escapeHtml(itemId)}')" ${disabled ? "disabled" : ""}>${readingPositionBusy === itemId ? "Saving..." : canReadPdf ? "Save details" : "Save position"}</button>
      </div>
    </div>
  `;
}

function readingFieldId(prefix, itemId) {
  return `${prefix}-${String(itemId || "").replace(/[^A-Za-z0-9_-]/g, "")}`;
}

function readingFieldValue(prefix, itemId) {
  return document.getElementById(readingFieldId(prefix, itemId))?.value.trim() || "";
}

function updateReadingLibraryItem(item) {
  if (!item || !readingLibraryData?.items) return;
  let replaced = false;
  readingLibraryData.items = readingLibraryData.items.map((existing) => {
    if (existing.item_id !== item.item_id) return existing;
    replaced = true;
    return item;
  });
  if (!replaced) readingLibraryData.items.push(item);
}

async function saveReadingItemPosition(itemId) {
  if (readingPositionBusy) return;
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  const locatorValue = readingFieldValue("reading-locator", itemId);
  const payload = {
    item_id: itemId,
    locator_type: readingCanReadPdf(item) && readingLocatorPage(locatorValue) ? "page" : "manual",
    locator_value: locatorValue,
    percent: readingFieldValue("reading-percent", itemId),
    section_label: readingFieldValue("reading-section", itemId),
    note: readingFieldValue("reading-note", itemId),
  };
  readingPositionBusy = itemId;
  readingMessage = "Saving reading position...";
  renderReadingLibraryList();
  try {
    const result = await api("/api/reading/position", payload);
    if (!result.ok) throw new Error(result.message || "Reading position could not be saved.");
    if (result.library) readingLibraryData = result.library;
    else updateReadingLibraryItem(result.item);
    readingMessage = result.message || "Reading position saved.";
  } catch (error) {
    readingMessage = error.message;
  } finally {
    readingPositionBusy = "";
    renderReadingLibraryView();
  }
}

async function startReadingLibraryItem(itemId) {
  if (readingPositionBusy) return;
  const activeItemId = String(
    dailyOperations?.reading_session?.session?.details?.reading_item_id || "",
  );
  if (dailyRecorder?.state === "recording" && activeItemId && activeItemId !== itemId) {
    readingMessage = "Save & close the current reading before opening another file.";
    renderReadingLibraryView();
    return;
  }
  const item = (readingLibraryData?.items || []).find((candidate) => candidate.item_id === itemId);
  const canReadPdf = readingCanReadPdf(item);
  const startPosition = canReadPdf
    ? (item?.position?.locator_value || "")
    : readingFieldValue("reading-locator", itemId);
  if (canReadPdf) syncReadingReaderPageFromItem(item);
  readingPositionBusy = itemId;
  readingMessage = canReadPdf ? "Opening PDF reader..." : "Starting reading notes...";
  renderReadingLibraryList();
  try {
    const result = await api("/api/reading/start", {
      item_id: itemId,
      start_position: startPosition,
    });
    if (!result.ok) throw new Error(result.message || "Reading session could not be started.");
    updateReadingLibraryItem(result.item);
    if (result.dashboard) dailyOperations = result.dashboard;
    if (canReadPdf) await loadReadingPdfInfo(itemId);
    dailyMessage = result.message || "Reading session started.";
    readingSelectedItemId = itemId;
    if (canReadPdf) syncReadingReaderPageFromItem(result.item || item);
    readingReaderMessage = canReadPdf
      ? (result.notes_attached === false
        ? result.message
        : "PDF opened. Notes captures voice; Save & close files the page and notes.")
      : (result.message || "Reading notes started. Save a manual position here, then use Daily for notes and finish.");
    readingPositionBusy = "";
    renderReadingLibraryView();
    afterRenderReadingReader(itemId, readingReaderPage(result.item || item));
  } catch (error) {
    if (canReadPdf) {
      await loadReadingPdfInfo(itemId);
      readingSelectedItemId = itemId;
      readingReaderMessage = `PDF opened, but Daily notes were not changed: ${error.message}`;
      readingPositionBusy = "";
      syncReadingReaderPageFromItem(item);
      renderReadingLibraryView();
      afterRenderReadingReader(itemId, readingReaderPage(item));
      return;
    }
    readingMessage = error.message;
    readingPositionBusy = "";
    renderReadingLibraryView();
  }
}

function renderReadingItemContext(item, insideGroup = false) {
  const pieces = [];
  const collection = readingCollectionTitle(item);
  const section = readingSectionTitle(item);
  if (collection && !insideGroup) pieces.push(collection);
  if (section && section !== collection) pieces.push(section);
  if (!pieces.length) return "";
  return `<p class="reading-item-context">${pieces.map(escapeHtml).join(" / ")}</p>`;
}

function readingCollectionTitle(item) {
  return item.collection_title || item.metadata?.collection_title || "";
}

function readingSectionTitle(item) {
  return item.section_title || item.metadata?.section_title || "";
}

function readingTypeLabel(value) {
  return {
    pdf: "PDF",
    epub: "EPUB",
    conversion: "MOBI/AZW",
  }[value] || "File";
}

function readingStatusLabel(value) {
  return {
    ready: "Metadata ready",
    conversion_needed: "Conversion needed",
    missing: "Missing",
    partial: "Partial",
    ok: "OK",
    not_configured: "Not configured",
    not_scanned: "Not scanned",
  }[value] || String(value || "Unknown").replaceAll("_", " ");
}

function formatFileSize(value) {
  const bytes = Number(value || 0);
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

function formatActiveSessionTime(startedAt) {
  const elapsed = Math.max(0, Date.now() - new Date(startedAt).getTime());
  const totalSeconds = Math.floor(elapsed / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return hours
    ? `${hours}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`
    : `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function formatDurationSeconds(value) {
  const totalSeconds = Math.max(0, Math.round(Number(value || 0)));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours) return minutes ? `${hours}h ${minutes}m` : `${hours}h`;
  if (minutes) return seconds ? `${minutes}m ${String(seconds).padStart(2, "0")}s` : `${minutes}m`;
  return `${seconds}s`;
}

function formatRoutineNumber(value) {
  const number = Number(value || 0);
  return Number.isInteger(number) ? String(number) : number.toFixed(1);
}

async function renderAvalonDashboard() {
  if (!avalonDashboard) {
    shell(`
      <header class="stats-heading">
        <div class="eyebrow">Miner Console</div>
        <h1>Avalon status</h1>
        <p>Reading scheduler files...</p>
      </header>
    `, true);
  }
  if (!avalonRefreshId) {
    avalonRefreshId = window.setInterval(() => refreshAvalonDashboard(true), 15000);
  }
  await refreshAvalonDashboard();
}

async function refreshAvalonDashboard(silent = false) {
  if (avalonBusy) return;
  avalonBusy = true;
  if (!silent) avalonMessage = "Refreshing local Avalon files...";
  try {
    avalonDashboard = await api("/api/avalon/dashboard");
    avalonMessage = avalonDashboard.ok
      ? `Updated ${formatDateTime(avalonDashboard.generated_at)}`
      : avalonDashboard.message || "Avalon dashboard is not configured.";
  } catch (error) {
    avalonMessage = error.message || "Avalon dashboard failed to load.";
  } finally {
    avalonBusy = false;
    if (currentPath() === "/miner") renderAvalonDashboardView();
  }
}

function cleanupAvalonDashboard() {
  if (avalonRefreshId) window.clearInterval(avalonRefreshId);
  avalonRefreshId = null;
}

function renderAvalonDashboardView() {
  const data = avalonDashboard;
  if (!data) {
    shell(`<section class="placeholder-panel"><h2>Miner dashboard loading</h2><p>${escapeHtml(avalonMessage || "Reading local Avalon files.")}</p></section>`, true);
    return;
  }
  if (!data.configured) {
    shell(`
      <header class="stats-heading">
        <div class="eyebrow">Miner Console</div>
        <h1>Avalon folder needed</h1>
        <p>${escapeHtml(data.message || "Set CODEX_AVALON_SCHEDULER_DIR to the Avalon Q Scheduler project folder.")}</p>
      </header>
      <section class="placeholder-panel">
        <h2>Read-only bridge</h2>
        <p>The Hub searched the usual Codex and Downloads folders for <strong>avalon_q_scheduler/main.py</strong>. If your Avalon checkout lives somewhere else, set <strong>${escapeHtml(data.env_var || "CODEX_AVALON_SCHEDULER_DIR")}</strong> before starting <strong>python web_app.py</strong>.</p>
        ${(data.candidate_paths || []).length ? `<p>${(data.candidate_paths || []).map(escapeHtml).join("<br>")}</p>` : ""}
      </section>
    `, true);
    return;
  }

  const scheduler = data.scheduler || {};
  const f2pool = data.f2pool || {};
  const mining = f2pool.summary || {};
  const baselines = f2pool.baselines || {};
  const baselineAudit = f2pool.baseline_audit || {};
  const modeChanges = f2pool.mode_changes || [];
  const poolDayPayouts = f2pool.pool_day_payouts || [];
  const nest = data.nest || {};
  const nestSummary = nest.summary || {};
  const tesla = data.tesla || {};
  const monthly = tesla.monthly_energy || {};
  const weather = data.weather || {};
  const config = data.config || {};
  const f2poolConfig = config.f2pool || {};
  const activeBaseline = getActiveAvalonBaseline(mining, baselines);
  const historyTitle = `Profitability samples since ${formatTimeOnly(f2pool.history_window_start)}`;
  shell(`
    <header class="stats-heading miner-heading">
      <div>
        <div class="eyebrow">Miner Console</div>
        <h1>Avalon Q Scheduler</h1>
        <p>Read-only status from Avalon state, F2Pool profitability snapshots, Powerwall policy data, and Nest AC readings.</p>
      </div>
      <div class="miner-refresh">
        <button onclick="refreshAvalonDashboard()" ${avalonBusy ? "disabled" : ""}>${avalonBusy ? "Refreshing..." : "Refresh"}</button>
        <span>${escapeHtml(avalonMessage || "")}</span>
      </div>
    </header>

    <section class="stats-overview miner-overview" aria-label="Miner status">
      ${metricCard("Mode", formatMinerMode(scheduler.effective_mode), scheduler.automation_paused ? "automation paused" : (scheduler.last_reason || "waiting for scheduler state"))}
      ${metricCard("Hashrate", formatHashrate(mining.hashrate_th_s), `${formatWorkerCount(mining.worker_length_online, mining.worker_length)} workers online`)}
      ${metricCard("Est. today", `F2Pool ${formatSats(mining.estimated_today_sats)}`, formatPoolDayProjection(mining))}
      ${metricCard("Current rate", formatSatsPerHour(mining.sats_per_hour), formatSatsPerThDay(mining.sats_per_th_day))}
      ${metricCard("Balance", formatYesterdayBitcoin(mining), `${formatBitcoin(mining.balance_btc)} total`)}
      ${metricCard("Our baseline", formatBaselineCardValue(activeBaseline), formatBaselineCardDetail(activeBaseline, mining, f2poolConfig))}
      ${metricCard("Profit signal", avalonSignalLabel(mining.shadow_signal), formatProfitSignalDetail(mining, f2poolConfig))}
      ${metricCard("AC today", `${formatRuntimeMinutes(nestSummary.today_cooling_minutes)} cool`, `${formatRuntimeMinutes(nestSummary.today_heating_minutes)} heat | ${Number(nestSummary.today_readings || 0)} readings`)}
    </section>

    <section class="miner-payout-chart-panel" aria-label="F2Pool paid trend">
      <div class="section-heading">
        <div><div class="eyebrow">F2Pool paid trend</div><h2>Last pool-day payouts</h2></div>
        <span>${formatPoolDayPayoutSummary(poolDayPayouts, 8)}</span>
      </div>
      ${renderAvalonPayoutLineGraph(poolDayPayouts, 8)}
    </section>

    <section class="miner-layout">
      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">F2Pool</div><h2>Mining economics</h2></div>
          <span>${f2pool.records_total || 0} snapshots</span>
        </div>
        <div class="miner-kv-grid">
          ${minerKv("Today estimate", `F2Pool ${formatSats(mining.estimated_today_sats)} | ${formatPoolDayProjection(mining)}`)}
          ${minerKv("Current rate", `${formatSatsPerHour(mining.sats_per_hour)} / ${formatBitcoin(mining.btc_per_hour)} per hour`)}
          ${minerKv("Eco baseline", formatPoolBaseline(baselines.eco))}
          ${minerKv("High/Super baseline", formatPoolBaseline(baselines.super || baselines.high))}
          ${minerKv("Eco latest accepted", formatPoolBaselineSample(baselines.eco))}
          ${minerKv("Super latest accepted", formatPoolBaselineSample(baselines.super || baselines.high))}
          ${minerKv("Profit trigger", formatProfitThresholds(f2poolConfig))}
          ${minerKv("Profit reason", `${formatRatio(mining.profitability_ratio)} | ${mining.shadow_reason || "No profitability signal yet"}`)}
        </div>
      </article>

      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">Avalon baseline</div><h2>Baseline audit</h2></div>
          <span>${formatBaselineAuditStatus(baselineAudit)}</span>
        </div>
        <div class="miner-kv-grid">
          ${minerKv("Current mode", formatMinerMode(baselineAudit.current_mode || mining.miner_mode))}
          ${minerKv("Current TH-day rate", formatSatsPerThDay(baselineAudit.current_sats_per_th_day))}
          ${minerKv("Active baseline", formatBaselineAuditBaseline(baselineAudit))}
          ${minerKv("Shadow trigger", formatBaselineAuditTrigger(baselineAudit))}
          ${minerKv("Shadow trigger gap", formatBaselineAuditGap(baselineAudit))}
          ${minerKv("Baseline samples", formatBaselineAuditSamples(baselineAudit))}
          ${minerKv("Profit ratio", formatRatio(baselineAudit.current_ratio))}
          ${minerKv("Scheduler reason", baselineAudit.reason || mining.shadow_reason || "No profitability reason yet")}
        </div>
      </article>

      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">Scheduler</div><h2>Decision state</h2></div>
          <span>${config.dry_run ? "dry run" : "live commands"}</span>
        </div>
        <div class="miner-kv-grid">
          ${minerKv("Effective mode", formatMinerMode(scheduler.effective_mode))}
          ${minerKv("Last command", scheduler.last_commanded_mode ? `${formatMinerMode(scheduler.last_commanded_mode)} at ${formatDateTime(scheduler.last_commanded_at)}` : "No successful command time recorded")}
          ${minerKv("Previous mode", scheduler.previous_mode || "unknown")}
          ${minerKv("Softoff", scheduler.softoff_active === true ? "active" : scheduler.softoff_active === false ? "not active" : "unknown")}
          ${minerKvDetail("Last response", scheduler.last_response_summary || "No command response recorded", scheduler.last_api_response || scheduler.last_raw_command || "")}
          ${minerKv("Raw command", scheduler.last_raw_command || "No raw TCP command recorded")}
          ${minerKv("Weather decision", `${formatMinerMode(weather.target_mode)} | ${weather.reason || "none"}`)}
          ${minerKv("Solar forecast", `${formatCompactNumber(weather.avg_shortwave_radiation_w_m2)} W/m2 avg | ${formatCompactNumber(weather.avg_cloud_cover_percent)}% cloud`)}
          ${minerKv("Schedule", `${config.schedule?.peak_solar_high || "11:30"}-${config.schedule?.peak_solar_low || "14:30"} peak | ${config.schedule?.cheap_power_high || "00:00"}-${config.schedule?.cheap_power_low || "04:00"} wind`)}
        </div>
      </article>

      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">Snapshot mode history</div><h2>Mode-change history</h2></div>
          <span>${formatModeChangeSummary(modeChanges)}</span>
        </div>
        ${renderAvalonModeChanges(modeChanges, 6)}
      </article>

      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">Nest</div><h2>AC runtime</h2></div>
          <span>${nest.records_total || 0} readings</span>
        </div>
        <div class="miner-kv-grid">
          ${minerKv("Thermostat", `${nest.latest?.custom_name || "Thermostat"} | ${nest.latest?.room || "room unknown"}`)}
          ${minerKv("Current", `${nestSummary.hvac_status || "unknown"} | ${nestSummary.thermostat_mode || "mode unknown"}`)}
          ${minerKv("Indoor", `${formatTemperature(nestSummary.ambient_temp_f)} | ${formatPercent(nestSummary.ambient_humidity_pct)} humidity`)}
          ${minerKv("Today runtime", formatHvacRuntime(nestSummary.today_cooling_minutes, nestSummary.today_heating_minutes, nestSummary.today_readings))}
          ${minerKv("Recent runtime", `${formatRuntimeMinutes(nestSummary.recent_cooling_minutes)} cool | ${formatRuntimeMinutes(nestSummary.recent_heating_minutes)} heat`)}
          ${minerKv("Recent cooling share", formatRecentCoolingShare(nestSummary))}
          ${minerKv("Temp/humidity avg", `${formatTemperature(nestSummary.average_temp_f_recent)} | ${formatPercent(nestSummary.average_humidity_recent)} humidity`)}
          ${minerKv("Connectivity", nestSummary.connectivity_status || "unknown")}
        </div>
      </article>

      <article class="miner-panel">
        <div class="section-heading">
          <div><div class="eyebrow">Tesla / Powerwall</div><h2>Energy guardrails</h2></div>
          <span>${Number(tesla.api_requests_today || 0)} API calls today</span>
        </div>
        <div class="miner-kv-grid">
          ${minerKv("Monthly net", monthly.net_exported_kwh == null ? "No monthly snapshot" : `${formatCompactNumber(monthly.net_exported_kwh)} kWh`)}
          ${minerKv("Imported", monthly.imported_kwh == null ? "unknown" : `${formatCompactNumber(monthly.imported_kwh)} kWh`)}
          ${minerKv("Exported", monthly.exported_kwh == null ? "unknown" : `${formatCompactNumber(monthly.exported_kwh)} kWh`)}
          ${minerKv("Snapshot", monthly.captured_at ? formatDateTime(monthly.captured_at) : "not captured")}
          ${minerKv("Usage date", tesla.api_usage_date || "not recorded")}
          ${minerKv("Policy", config.powerwall_policy_enabled ? "Powerwall policy enabled" : "Powerwall policy disabled")}
        </div>
      </article>

      <article class="miner-panel miner-wide-panel">
        <div class="section-heading">
          <div><div class="eyebrow">${escapeHtml(formatPoolContextEyebrow(mining))}</div><h2>Pool context</h2></div>
          <span>${formatPoolContextStatus(mining)}</span>
        </div>
        <div class="miner-kv-grid">
          ${renderAvalonPoolContextRows(mining)}
        </div>
      </article>
    </section>

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Snapshot history</div><h2>${escapeHtml(historyTitle)}</h2></div>
        <span>${(f2pool.history || []).length} shown | ${f2pool.records_loaded || 0} loaded</span>
      </div>
      ${renderAvalonF2PoolHistory(f2pool.history || [])}
    </section>

    <details class="stats-section miner-collapsible">
      <summary>
        <span><span class="eyebrow">Local logs</span><strong>Recent scheduler messages</strong></span>
        <small>expand</small>
      </summary>
      ${renderAvalonLogLines(data.logs?.recent || [])}
    </details>
  `, true);
}

function minerKv(label, value) {
  return `
    <div>
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value == null || value === "" ? "unknown" : value)}</strong>
    </div>
  `;
}

function renderAvalonPoolContextRows(mining) {
  const isF2Pool = mining?.network_context_is_f2pool === true;
  const poolHashrateIsF2Pool = mining?.pool_hashrate_is_f2pool === true;
  const poolHashrateSource = mining?.pool_hashrate_label || mining?.pool_hashrate_source || "";
  const poolHashrateValue = formatPendingNetworkValue(mining.pool_hashrate_th_s, formatLargeHashrate);
  const sourceRow = isF2Pool
    ? []
    : [minerKv("Source", mining?.network_context_label || "waiting for Avalon capture")];
  return [
    ...sourceRow,
    minerKv("Stale rejected", formatStaleRejected(mining)),
    minerKv(
      poolHashrateIsF2Pool ? "Pool hashrate" : "Pool hashrate est.",
      poolHashrateSource && poolHashrateValue !== "waiting for Avalon capture"
        ? `${poolHashrateValue} | ${poolHashrateSource}`
        : poolHashrateValue
    ),
    minerKv(isF2Pool ? "Network hashrate" : "Global hashrate est.", formatPendingNetworkValue(mining.network_hashrate_th_s, formatLargeHashrate)),
    minerKv("Current difficulty", formatPendingNetworkValue(mining.current_difficulty, formatDifficulty)),
    minerKv(
      isF2Pool ? "Next diff. estimate" : "Est. diff. change",
      hasNumericValue(mining.difficulty_change_percent)
        ? formatDifficultyChange(mining)
        : "waiting for Avalon capture"
    ),
    minerKv("Next difficulty", formatPendingNetworkValue(mining.next_difficulty, formatDifficulty)),
  ].join("");
}

function minerKvDetail(label, value, detail) {
  return `
    <div class="miner-kv-wide miner-kv-detail">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value == null || value === "" ? "unknown" : value)}</strong>
      ${detail ? `<small>${escapeHtml(detail)}</small>` : ""}
    </div>
  `;
}

function renderAvalonF2PoolHistory(history) {
  if (!history.length) return `<p class="stats-footnote">No F2Pool profitability samples have landed in this window yet.</p>`;
  return `
    <div class="miner-history-list">
      ${history.slice().reverse().map((row) => `
        <article>
          <div>
            <strong>${formatDateTime(row.captured_at)}</strong>
            <span>${formatMinerMode(row.miner_mode)} | ${avalonSignalLabel(row.shadow_signal)}</span>
          </div>
          <div>
            <span>${formatHashrate(row.hashrate_th_s)}</span>
            <span>${formatSatsPerHour(row.sats_per_hour)}</span>
            <span>${formatSatsPerThDay(row.sats_per_th_day)}</span>
            <span>${row.sample_usable_for_baseline ? "baseline sample" : escapeHtml(row.sample_rejection_reason || "not baseline")}</span>
          </div>
        </article>
      `).join("")}
    </div>
  `;
}

function renderAvalonModeChanges(changes, limit = 6) {
  if (!changes.length) return `<p class="stats-footnote">No Eco/Super mode changes were found in the loaded F2Pool snapshots.</p>`;
  const shownChanges = changes.slice(-limit);
  return `
    <div class="miner-history-list">
      ${shownChanges.slice().reverse().map((row) => `
        <article>
          <div>
            <strong>${escapeHtml(`${formatMinerMode(row.from_mode)} -> ${formatMinerMode(row.to_mode)}`)}</strong>
            <span>${escapeHtml(formatModeChangeDetail(row))}</span>
          </div>
          <div>
            <span>${escapeHtml(formatHashrate(row.hashrate_th_s))}</span>
            <span>${escapeHtml(formatSatsPerHour(row.sats_per_hour))}</span>
            <span>${escapeHtml(formatSatsPerThDay(row.sats_per_th_day))}</span>
            <span>${escapeHtml(formatMultiplier(row.profitability_ratio))}</span>
          </div>
        </article>
      `).join("")}
    </div>
  `;
}

function renderAvalonPayoutLineGraph(payouts, limit = 8) {
  const rows = poolDayPayoutRows(payouts, limit);
  if (!rows.length) {
    return `<p class="stats-footnote">No settled pool-day payout values were found in the loaded F2Pool files.</p>`;
  }
  const width = 800;
  const height = 64;
  const left = 40;
  const right = 18;
  const top = 8;
  const bottom = 10;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;
  const values = rows.map((row) => Number(row.payout_sats));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min;
  const xFor = (index) => rows.length === 1
    ? left + chartWidth / 2
    : left + (chartWidth * index / (rows.length - 1));
  const yFor = (value) => range
    ? top + chartHeight - ((value - min) / range * chartHeight)
    : top + chartHeight / 2;
  const points = rows.map((row, index) => `${xFor(index).toFixed(1)},${yFor(Number(row.payout_sats)).toFixed(1)}`).join(" ");
  const baselineY = top + chartHeight;
  const latest = rows[rows.length - 1];
  const selectedDay = rows.some((row) => row.pool_day === avalonPayoutSelection)
    ? avalonPayoutSelection
    : latest.pool_day;
  const selected = rows.find((row) => row.pool_day === selectedDay) || latest;
  const selectedIndex = Math.max(0, rows.findIndex((row) => row.pool_day === selected.pool_day));
  return `
    <div class="miner-payout-chart">
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(formatPayoutTrendSummary(rows))}" preserveAspectRatio="none" onclick="selectNearestAvalonPayoutPoint(event)">
        <line class="miner-payout-grid-line" x1="${left}" y1="${top}" x2="${width - right}" y2="${top}"></line>
        <line class="miner-payout-grid-line" x1="${left}" y1="${baselineY}" x2="${width - right}" y2="${baselineY}"></line>
        <text class="miner-payout-axis-label" x="4" y="${top + 5}">${escapeHtml(formatCompactNumber(max))}</text>
        <text class="miner-payout-axis-label" x="4" y="${baselineY + 5}">${escapeHtml(formatCompactNumber(min))}</text>
        <polyline class="miner-payout-line" points="${points}"></polyline>
        ${rows.map((row, index) => {
          const x = xFor(index).toFixed(1);
          const y = yFor(Number(row.payout_sats)).toFixed(1);
          const isSelected = row.pool_day === selected.pool_day;
          const dayArg = escapeHtml(JSON.stringify(row.pool_day || ""));
          const label = formatPayoutPointLabel(row);
          return `<circle class="miner-payout-dot${isSelected ? " selected" : ""}" cx="${x}" cy="${y}" r="${isSelected ? "5" : "4"}" tabindex="0" role="button" aria-pressed="${isSelected ? "true" : "false"}" aria-label="${escapeHtml(label)}" onclick="event.stopPropagation(); selectAvalonPayoutPoint(${dayArg})" onkeydown="handleAvalonPayoutPointKey(event, ${dayArg})"><title>${escapeHtml(label)}</title></circle>`;
        }).join("")}
      </svg>
      <div class="miner-payout-chart-detail">
        <span>${selected.pool_day === latest.pool_day ? "Selected latest" : `Selected point ${selectedIndex + 1}/${rows.length}`}</span>
        <strong>${escapeHtml(formatPayoutPointLabel(selected))}</strong>
        <span>${escapeHtml(formatPayoutSource(selected.source))}</span>
      </div>
    </div>
  `;
}

function selectAvalonPayoutPoint(poolDay) {
  if (!poolDay) return;
  avalonPayoutSelection = poolDay;
  if (currentPath() === "/miner") renderAvalonDashboardView();
}

function selectNearestAvalonPayoutPoint(event) {
  const payouts = avalonDashboard?.f2pool?.pool_day_payouts || [];
  const rows = poolDayPayoutRows(payouts, 8);
  if (!rows.length) return;
  const rect = event.currentTarget.getBoundingClientRect();
  const ratio = rect.width ? Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1) : 1;
  const index = Math.round(ratio * (rows.length - 1));
  selectAvalonPayoutPoint(rows[index]?.pool_day);
}

function handleAvalonPayoutPointKey(event, poolDay) {
  if (event.key !== "Enter" && event.key !== " ") return;
  event.preventDefault();
  selectAvalonPayoutPoint(poolDay);
}

function renderAvalonLogLines(lines) {
  if (!lines.length) return `<p class="stats-footnote">No scheduler log lines were available.</p>`;
  return `
    <div class="miner-log-list">
      ${lines.slice().reverse().map((line) => `<code>${escapeHtml(line)}</code>`).join("")}
    </div>
  `;
}

function formatHashrate(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return "No hashrate";
  return `${number.toFixed(number >= 100 ? 0 : 1)} TH/s`;
}

function formatSats(value) {
  if (value == null || !Number.isFinite(Number(value))) return "unknown";
  return `${Math.round(Number(value)).toLocaleString()} sats`;
}

function formatSatsPerHour(value) {
  if (value == null || !Number.isFinite(Number(value))) return "unknown/hr";
  return `${Math.round(Number(value)).toLocaleString()} sats/hr`;
}

function formatSatsPerThDay(value) {
  if (value == null || !Number.isFinite(Number(value))) return "unknown sats/TH-day";
  return `${formatCompactNumber(value)} sats/TH-day`;
}

function formatBitcoin(value) {
  if (value == null || !Number.isFinite(Number(value))) return "unknown BTC";
  return `${Number(value).toFixed(8)} BTC`;
}

function formatYesterdayBitcoin(mining) {
  const value = mining?.yesterday_btc;
  if (value == null || !Number.isFinite(Number(value))) return "no settled payout";
  const label = mining?.yesterday_source === "settlement_csv" ? "settled day" : "yesterday";
  return `${formatBitcoin(value)} ${label}`;
}

function formatMinerMode(value) {
  const normalized = String(value || "unknown").toLowerCase();
  return {
    eco: "Eco",
    super: "Super",
    off: "Off",
    standard: "Standard",
    unknown: "Unknown",
  }[normalized] || normalized.replaceAll("_", " ");
}

function formatWorkerCount(online, total) {
  const onlineNumber = Number(online);
  const totalNumber = Number(total);
  if (!Number.isFinite(onlineNumber) && !Number.isFinite(totalNumber)) return "workers unknown";
  if (!Number.isFinite(totalNumber)) return `${onlineNumber} online`;
  return `${Number.isFinite(onlineNumber) ? onlineNumber : 0}/${totalNumber}`;
}

function avalonSignalLabel(value) {
  return {
    collecting_rate: "Collecting rate",
    collecting_baseline: "Collecting baseline",
    normal: "Normal",
    would_enter_super: "Would enter Super",
    would_hold_super: "Would hold Super",
    watching_super: "Watching Super",
    would_return_to_eco: "Would return Eco",
    historical_seed: "Historical seed",
  }[value] || formatMinerMode(value || "unknown");
}

function formatRatio(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "ratio unavailable";
  return `${number.toFixed(2)}x baseline`;
}

function formatBaselineAuditBaseline(audit) {
  const baseline = audit?.active_baseline;
  if (!baseline) return "No active baseline yet";
  const mode = formatMinerMode(baseline.mode || audit.baseline_mode || audit.current_mode);
  return `${mode} ${formatSatsPerThDay(baseline.sats_per_th_day)}`;
}

function formatBaselineAuditTrigger(audit) {
  const ratio = Number(audit?.trigger_ratio);
  if (!Number.isFinite(ratio)) return "No trigger yet";
  const label = audit.trigger_label || "Trigger";
  const triggerRate = audit.trigger_sats_per_th_day == null
    ? ""
    : ` at ${formatSatsPerThDay(audit.trigger_sats_per_th_day)}`;
  const secondaryRatio = Number(audit.secondary_trigger_ratio);
  const secondary = Number.isFinite(secondaryRatio)
    ? ` | ${audit.secondary_trigger_label || "Secondary"} ${formatMultiplier(secondaryRatio)}`
    : "";
  return `${label} ${formatMultiplier(ratio)}${triggerRate}${secondary}`;
}

function formatBaselineAuditGap(audit) {
  const gap = Number(audit?.gap_sats_per_th_day);
  if (!Number.isFinite(gap)) return "Gap unavailable";
  const sign = gap > 0 ? "+" : "";
  const ratioToTrigger = Number(audit?.ratio_to_trigger);
  const ratioText = Number.isFinite(ratioToTrigger)
    ? ` | ${Math.round(ratioToTrigger * 100)}% of trigger`
    : "";
  return `${sign}${formatCompactNumber(gap)} sats/TH-day${ratioText}`;
}

function formatBaselineAuditSamples(audit) {
  const samples = Number(audit?.sample_count);
  const minimum = Number(audit?.min_samples_per_mode);
  if (!Number.isFinite(samples) && !Number.isFinite(minimum)) return "No baseline sample count yet";
  if (!Number.isFinite(samples)) return `collecting toward ${minimum} baseline samples`;
  if (!Number.isFinite(minimum)) return `${samples} accepted baseline samples`;
  return `${samples}/${minimum} accepted baseline samples`;
}

function formatBaselineAuditStatus(audit) {
  return {
    above_enter_super_trigger: "above Super trigger",
    below_enter_super_trigger: "below Super trigger",
    above_hold_super_trigger: "holding Super",
    below_return_eco_trigger: "return Eco trigger",
    between_super_thresholds: "watching Super",
    collecting_samples: "collecting samples",
    no_baseline: "no baseline",
    waiting_for_rate: "waiting for rate",
    tracking: "tracking",
  }[audit?.status] || "tracking";
}

function formatModeChangeDetail(row) {
  const reason = row.reason ? ` | ${row.reason}` : "";
  return `${formatDateTime(row.captured_at)} | ${avalonSignalLabel(row.shadow_signal)}${reason}`;
}

function formatModeChangeSummary(changes, limit = 6) {
  const total = Number(changes?.length || 0);
  if (!total) return "none";
  return `last ${Math.min(limit, total)} of ${total}`;
}

function formatPoolDayPayoutSummary(payouts, limit = 8) {
  const total = poolDayPayoutRows(payouts, limit).length;
  if (!total) return "none";
  return `last ${total} paid day${total === 1 ? "" : "s"}`;
}

function formatMultiplier(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unknown";
  return `${number.toFixed(2)}x`;
}

function baselineModeKey(value) {
  const normalized = String(value || "").toLowerCase().trim();
  return { high: "super", boost: "super", performance: "super", economy: "eco" }[normalized] || normalized;
}

function getActiveAvalonBaseline(mining, baselines) {
  const preferred = baselineModeKey(mining.baseline_mode || mining.miner_mode || "eco");
  return baselines[preferred] || baselines.eco || baselines.super || null;
}

function formatBaselineCardValue(baseline) {
  if (!baseline) return "No baseline";
  return `${formatMinerMode(baseline.mode)} ${formatSatsPerThDay(baseline.sats_per_th_day)}`;
}

function formatBaselineCardDetail(baseline, mining, config) {
  const samples = Number(baseline?.sample_count || baseline?.scheduler_sample_count || mining.baseline_samples || 0);
  const sampleText = samples ? `${samples} samples` : "collecting samples";
  return `${sampleText} | Super trigger ${formatMultiplier(config.shadow_enter_super_ratio || 2)}`;
}

function formatProfitSignalDetail(mining, config) {
  const ratio = formatMultiplier(mining.profitability_ratio);
  const mode = formatMinerMode(mining.baseline_mode || mining.miner_mode || "baseline");
  return `${ratio} ${mode} baseline | Super at ${formatMultiplier(config.shadow_enter_super_ratio || 2)}`;
}

function formatProfitThresholds(config) {
  return `Eco -> Super at ${formatMultiplier(config.shadow_enter_super_ratio || 2)} | hold Super above ${formatMultiplier(config.shadow_hold_super_ratio || 1.4)} | return below ${formatMultiplier(config.shadow_exit_super_ratio || 1.3)}`;
}

function formatPoolDayProjection(mining) {
  const projected = mining?.pool_day_projected_sats;
  if (projected == null || !Number.isFinite(Number(projected))) return "pool reset projection unavailable";
  const resetText = mining.pool_day_reset_at ? ` by ${formatTimeOnly(mining.pool_day_reset_at)}` : "";
  const hoursText = formatHoursRemaining(mining.pool_day_hours_remaining);
  return `to pool reset ${formatSats(projected)}${resetText}${hoursText ? ` | ${hoursText}` : ""}`;
}

function formatPoolDayDate(value) {
  const text = String(value || "").trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (match) {
    const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
    return date.toLocaleDateString([], { month: "short", day: "numeric" });
  }
  return text || "unknown day";
}

function poolDayPayoutRows(payouts, limit = 8) {
  return (Array.isArray(payouts) ? payouts : [])
    .slice(-limit)
    .filter((row) => Number.isFinite(Number(row?.payout_sats)));
}

function formatPayoutPointLabel(row) {
  if (!row) return "unknown payout";
  return `${formatPoolDayDate(row.pool_day)} | ${formatSats(row.payout_sats)} | ${formatBitcoin(row.payout_btc)}`;
}

function formatPayoutSource(value) {
  return {
    settlement_csv: "settled F2Pool reward row",
  }[value] || "settled F2Pool value";
}

function formatPayoutTrendSummary(rows) {
  if (!rows.length) return "no paid days";
  if (rows.length === 1) return "one paid day";
  const first = Number(rows[0].payout_sats);
  const latest = Number(rows[rows.length - 1].payout_sats);
  const delta = Math.round(latest - first);
  if (!delta) return `flat over ${rows.length} paid days`;
  const sign = delta > 0 ? "+" : "-";
  return `${sign}${Math.abs(delta).toLocaleString()} sats over ${rows.length} paid days`;
}

function formatHoursRemaining(hours) {
  const number = Number(hours);
  if (!Number.isFinite(number)) return "";
  if (number < 1) return `${Math.max(0, Math.round(number * 60))}m left`;
  return `${number.toFixed(number < 10 ? 1 : 0)}h left`;
}

function formatPoolBaseline(baseline) {
  if (!baseline) return "No baseline yet";
  const samples = Number(baseline.sample_count || baseline.scheduler_sample_count || baseline.recent_sample_count || 0);
  const sampleText = samples ? ` (${samples} samples)` : "";
  return `${formatSatsPerThDay(baseline.sats_per_th_day)}${sampleText}`;
}

function formatPoolBaselineSample(baseline) {
  if (!baseline) return "No accepted sample yet";
  const sample = baseline.latest_accepted_sample || {};
  const capturedAt = baseline.latest_accepted_at || sample.captured_at;
  if (!capturedAt) return "No accepted sample yet";
  const satsPerThDay = baseline.latest_accepted_sats_per_th_day ?? sample.sats_per_th_day;
  const acceptedCount = Number(baseline.accepted_sample_count || baseline.recent_sample_count || 0);
  const countText = Number.isFinite(acceptedCount) && acceptedCount > 0
    ? ` | ${acceptedCount.toLocaleString()} loaded samples`
    : "";
  const source = formatBaselineSampleSource(baseline.latest_accepted_sample_source || sample.sample_source);
  const sourceText = source ? ` | ${source}` : "";
  return `${formatDateTime(capturedAt)} | ${formatSatsPerThDay(satsPerThDay)}${countText}${sourceText}`;
}

function formatBaselineSampleSource(value) {
  const source = String(value || "").toLowerCase();
  if (!source) return "";
  if (source.includes("settlement") || source.includes("historical")) return "seed";
  if (source.includes("live") || source.includes("poll")) return "live";
  return source.replaceAll("_", " ");
}

function formatStaleRejected(mining) {
  const status = String(mining.stale_status || "unknown").replaceAll("_", " ");
  const hour = formatPercent(mining.stale_rejected_last_hour_percent);
  const day = formatPercent(mining.stale_rejected_last_day_percent);
  const hourCount = formatHashCount(mining.stale_rejected_last_hour);
  const dayCount = formatHashCount(mining.stale_rejected_last_day);
  return `${hour} last hour (${hourCount} rejected) | ${day} last day (${dayCount} rejected) | ${status}`;
}

function formatPoolContextStatus(mining) {
  const captured = [
    mining.pool_hashrate_th_s,
    mining.network_hashrate_th_s,
    mining.current_difficulty,
    mining.next_difficulty,
    mining.difficulty_change_percent,
  ].filter((value) => hasNumericValue(value)).length;
  if (!captured) return "waiting for Avalon capture";
  if (mining?.network_context_is_f2pool === true) {
    return captured >= 4 ? "F2Pool network status captured" : "partial F2Pool context";
  }
  return captured >= 4 ? "public estimate; may differ from F2Pool" : "partial public estimate";
}

function formatPoolContextEyebrow(mining) {
  return mining?.network_context_is_f2pool === true ? "F2Pool / network" : "Network estimate";
}

function hasNumericValue(value) {
  return value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
}

function formatPendingNetworkValue(value, formatter) {
  return hasNumericValue(value) ? formatter(value) : "waiting for Avalon capture";
}

function formatHashCount(value) {
  if (!hasNumericValue(value)) return "unknown";
  const number = Number(value);
  if (number < 0) return "unknown";
  const units = [
    [1e18, "E"],
    [1e15, "P"],
    [1e12, "T"],
    [1e9, "B"],
    [1e6, "M"],
  ];
  for (const [scale, suffix] of units) {
    if (number >= scale) return `${formatCompactNumber(number / scale)}${suffix}`;
  }
  return formatCompactNumber(number);
}

function formatLargeHashrate(thPerSecond) {
  const number = Number(thPerSecond);
  if (!Number.isFinite(number) || number <= 0) return "not captured";
  if (number >= 1_000_000) return `${formatCompactNumber(number / 1_000_000)} EH/s`;
  if (number >= 1_000) return `${formatCompactNumber(number / 1_000)} PH/s`;
  return formatHashrate(number);
}

function formatDifficulty(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return "not captured";
  const units = [
    [1e18, "E"],
    [1e15, "P"],
    [1e12, "T"],
    [1e9, "B"],
    [1e6, "M"],
  ];
  for (const [scale, suffix] of units) {
    if (number >= scale) return `${formatCompactNumber(number / scale)}${suffix}`;
  }
  return formatCompactNumber(number);
}

function formatDifficultyChange(mining) {
  const updateText = mining.difficulty_adjustment_at ? ` | ${formatDateTime(mining.difficulty_adjustment_at)}` : "";
  if (!hasNumericValue(mining.difficulty_change_percent)) return `not captured${updateText}`;
  const change = Number(mining.difficulty_change_percent);
  const sign = change > 0 ? "+" : "";
  return `${sign}${formatPercent(change)}${updateText}`;
}

function formatSettlementSeed(settlements = {}) {
  const rows = Number(settlements.rows || 0);
  if (!rows) return "No settlement seed rows";
  const newest = settlements.latest?.settlement_time || "unknown date";
  const fileLast = settlements.file_last?.settlement_time;
  const orderNote = fileLast && fileLast !== newest ? ` | file last line ${fileLast}` : "";
  return `${rows.toLocaleString()} rows; newest dated ${newest}${orderNote}`;
}

function formatRuntimeMinutes(minutes) {
  const number = Number(minutes);
  if (!Number.isFinite(number)) return "unknown";
  return `${Math.round(number).toLocaleString()} min`;
}

function formatHvacRuntime(coolingMinutes, heatingMinutes, readings) {
  return `${formatRuntimeMinutes(coolingMinutes)} cool | ${formatRuntimeMinutes(heatingMinutes)} heat across ${Number(readings || 0)} readings`;
}

function formatRecentCoolingShare(summary) {
  const measured = Number(summary.recent_measured_minutes);
  const measuredText = Number.isFinite(measured) && measured > 0
    ? ` of ${formatRuntimeMinutes(measured)} measured`
    : "";
  return `${formatPercent(summary.cooling_percent_recent)}${measuredText}`;
}

function formatTimeOnly(value) {
  if (!value) return "2 AM";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "2 AM";
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function formatTemperature(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unknown temp";
  return `${number.toFixed(1)} F`;
}

function formatPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unknown";
  return `${number.toFixed(number % 1 ? 1 : 0)}%`;
}

function formatCompactNumber(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unknown";
  return Math.abs(number) >= 1000
    ? Math.round(number).toLocaleString()
    : number.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result || "")), { once: true });
    reader.addEventListener("error", () => reject(new Error("The selected audio could not be read.")), { once: true });
    reader.readAsDataURL(file);
  });
}

async function renderStats() {
  const [stats, hubStats] = await Promise.all([api("/api/stats"), api("/api/hub/stats")]);
  wordStatRows = stats.rows || [];
  const daily = stats.daily || {};
  const statuses = daily.statuses || {};
  const totalWords = Number(daily.total_words || wordStatRows.length || 0);
  const seenWords = Number(daily.seen_words || 0);
  const unseenWords = Number(statuses.new || Math.max(0, totalWords - seenWords));
  const today = hubStats.today || {};
  const wordGameToday = hubStats.today_by_module?.vocab || {};
  const dailyModeToday = hubStats.vocab_today_by_mode?.daily || {};
  const dailyGoal = Number(daily.daily_goal || daily.recommended_goal || 120);
  const dailyAnswered = Number(daily.today_answered || 0);
  const dailyRemaining = Math.max(0, dailyGoal - dailyAnswered);
  const dailySeconds = Math.max(
    Number(daily.today_active_seconds || 0),
    Number(dailyModeToday.active_seconds || 0),
  );
  const dailyAverage = Number(daily.average_daily_response_seconds || 0);
  const wordGameSeconds = Math.max(Number(wordGameToday.active_seconds || 0), dailySeconds);
  const coverage = totalWords ? Math.round(seenWords / totalWords * 100) : 0;
  const logActivity = hubStats.by_module?.logs || {};
  const factorActivity = hubStats.by_module?.factorization || {};
  const transformationActivity = hubStats.by_module?.transformations || {};
  const analogyActivity = hubStats.by_section?.["afoqt:verbal_analogies"] || {};
  const wordKnowledgeActivity = hubStats.by_section?.["afoqt:word_knowledge"] || {};
  const readingActivity = hubStats.by_section?.["afoqt:reading_comprehension"] || {};
  const afoqtVocabEncounters = hubStats.afoqt_vocab_encounters || {};
  const readingDiagnostic = hubStats.afoqt_reading_diagnostics || {};
  const weakestReadingSkill = (readingDiagnostic.by_skill || [])[0];
  const operations = hubStats.daily_operations || {};
  const routineMinutes = Math.round(Number(operations.today?.duration_seconds || 0) / 60);
  shell(`
    ${topbar("Study Stats")}
    <header class="stats-heading">
      <div class="eyebrow">Operational view</div>
      <h1>What your work is doing</h1>
      <p>The word ledger remains available below. This view leads with the queues and trends that change what you should study next.</p>
    </header>

    <section class="stats-overview" aria-label="Study totals">
      ${metricCard("Vocabulary lifetime", stats.total, `${stats.accuracy}% correct`)}
      ${metricCard("Daily minimum", `${dailyAnswered}/${dailyGoal}`, daily.completed_today ? `${formatDurationSeconds(daily.today_completion_active_seconds || dailySeconds)} to finish` : `${dailyRemaining} questions left`)}
      ${metricCard("Daily time", formatDurationSeconds(dailySeconds), dailyAverage ? `${dailyAverage}s average` : "starts with today's answers")}
      ${metricCard("Word Game today", Number(wordGameToday.answered || daily.activity_today_answered || 0), `${formatDurationSeconds(wordGameSeconds)} active`)}
      ${metricCard("All activity today", today.answered || 0, `${today.correct || 0} correct`)}
      ${metricCard("Vocabulary coverage", `${seenWords}/${totalWords}`, `${coverage}% encountered`)}
      ${metricCard("Daily routines", `${Number(operations.today?.completed || 0)}/${Number(operations.today?.total || 5)}`, `${routineMinutes} min logged`)}
    </section>

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Priority queues</div><h2>What to do next</h2></div>
        <span>${stats.review_count} in the missed-word review list</span>
      </div>
      <div class="action-grid">
        ${actionCard("Unseen exposure", unseenWords, "Sort untouched words into learning or weak queues.", "unseen", "Start unseen")}
        ${actionCard("Due review", Number(daily.due_today || 0), "Revisit words whose spacing interval has arrived.", "backlog", "Work due")}
        ${actionCard("Weak and leech", Number(daily.weak_words || 0), "Repair words with repeated misses or low mastery.", "backlog", "Repair weak")}
        ${actionCard("Learning", Number(statuses.learning || 0), "Words encountered but not yet stable or due.", "daily", "Continue plan")}
      </div>
    </section>

    ${renderReviewQueuePreview(wordStatRows)}

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Retention map</div><h2>Vocabulary state</h2></div>
        <span>${coverage}% of the deck encountered</span>
      </div>
      <div class="coverage-track" aria-label="${coverage}% vocabulary coverage"><span style="width:${coverage}%"></span></div>
      <div class="status-grid">
        ${statusMetric("New", unseenWords)}
        ${statusMetric("Learning", statuses.learning || 0)}
        ${statusMetric("Due", statuses.review || 0)}
        ${statusMetric("Weak", statuses.weak || 0)}
        ${statusMetric("Leech", statuses.leech || 0)}
        ${statusMetric("Mastered", statuses.mastered || 0)}
      </div>
    </section>

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Shared activity</div><h2>Workload across the hub</h2></div>
        <span>One local event stream</span>
      </div>
      <div class="module-activity">
        ${moduleMetric("Vocabulary", hubStats.by_module?.vocab, "Active")}
        ${moduleMetric("GRE", hubStats.by_module?.gre, "No attempts")}
        ${moduleMetric("AFOQT", hubStats.by_module?.afoqt, "Active: Analogies + Word Knowledge + Reading")}
        ${moduleMetric("Log Practice", logActivity, "Active")}
        ${moduleMetric("Factorization", factorActivity, "Active")}
        ${moduleMetric("Function Transformations", transformationActivity, "Active")}
      </div>
      ${renderRecentActivity(hubStats.recent_days || [])}
      <div class="fatigue-signal ${escapeHtml(hubStats.fatigue?.status || "building_baseline")}">
        <strong>Vocabulary pace check</strong>
        <span>${escapeHtml(hubStats.fatigue?.message || "Activity tracking is building its baseline.")}</span>
      </div>
      ${renderFatigueComparison(hubStats.fatigue)}
      <p class="stats-footnote">This compares the previous 20 vocabulary answers with the latest 20. It suggests a break or domain switch when accuracy drops by at least 10 points or response time rises by at least 50%. It is a study prompt, not a diagnosis. Idle gaps over five minutes do not count as active study time.</p>
    </section>

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Daily operations</div><h2>Monthly adherence</h2></div>
        <a class="text-command" href="/daily">Open tracker</a>
      </div>
      <div class="module-activity">
        ${(operations.routines || []).map(renderRoutineAdherence).join("") || `<p class="stats-footnote">Routine tracking begins after the Daily Operations page is opened.</p>`}
      </div>
    </section>

    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Exam transfer</div><h2>Where vocabulary work carries over</h2></div>
      </div>
      <div class="transfer-list">
        ${transferRow("GRE Verbal", `${seenWords} words encountered`, "Vocabulary supports Text Completion, Sentence Equivalence, and passage comprehension. Reading performance will be measured separately once GRE practice is active.")}
        ${transferRow("AFOQT linked words", `${Number(afoqtVocabEncounters.unique_words || 0)} words encountered`, "Analogies, Word Knowledge, and explicit reading-context items share vocabulary credit or exposure evidence while keeping AFOQT section accuracy separate.")}
        ${transferRow("AFOQT Analogies", `${Number(analogyActivity.answered || 0)} tracked answers`, "Correct analogies give conservative partial credit to matching Word Game terms. Relationship-family accuracy remains separate for targeted practice.")}
        ${transferRow("AFOQT Word Knowledge", `${Number(wordKnowledgeActivity.answered || 0)} tracked answers`, "Each direct meaning question is a full retrieval attempt: correct raises shared mastery; wrong lowers mastery and schedules earlier review.")}
        ${transferRow("AFOQT Reading", `${Number(readingActivity.answered || 0)} tracked answers`, weakestReadingSkill
          ? `${afoqtReadingSkillLabel(weakestReadingSkill.question_type)} is currently the lowest recorded reading skill at ${weakestReadingSkill.accuracy}% accuracy. Reading remains separate from word mastery except explicit context questions.`
          : "Reading tracks main idea, detail, inference, vocabulary in context, and purpose or structure separately. Skill evidence appears after the first answer.")}
        ${transferRow("Logarithm Practice", `${Number(logActivity.answered || 0)} tracked answers`, "Logarithm accuracy contributes to shared workload totals while remaining separate from vocabulary mastery and pace comparisons.")}
        ${transferRow("Polynomial Factorization", `${Number(factorActivity.answered || 0)} tracked answers`, "Factorization accuracy contributes to shared workload totals while remaining separate from vocabulary mastery and logarithm accuracy.")}
        ${transferRow("Function Transformations", `${Number(transformationActivity.answered || 0)} tracked answers`, "Horizontal scaling, notation rewrites, and related Algebra 2 skills are diagnosed separately and never alter vocabulary mastery.")}
      </div>
    </section>

    <section class="stats-section word-ledger-section">
      <div class="section-heading">
        <div><div class="eyebrow">Complete evidence</div><h2>Per-word ledger</h2></div>
        <span id="word-stat-count"></span>
      </div>
      <div class="ledger-controls">
        <input id="word-stat-search" type="search" placeholder="Search word" oninput="filterWordStats()" />
        <select id="word-stat-status" onchange="filterWordStats()">
          <option value="all">All statuses</option>
          <option value="new">New</option>
          <option value="learning">Learning</option>
          <option value="review">Due review</option>
          <option value="weak">Weak</option>
          <option value="leech">Leech</option>
          <option value="mastered">Mastered</option>
        </select>
        <select id="word-stat-sort" onchange="filterWordStats()">
          <option value="priority">Priority order</option>
          <option value="due">Next due soonest</option>
          <option value="weak">Weakest first</option>
          <option value="mastery">Lowest mastery</option>
          <option value="recent">Recently seen</option>
          <option value="word">A to Z</option>
        </select>
      </div>
      <div id="word-stats-list" class="stats-list"></div>
    </section>
  `, true);
  updateWordStats();
}

function metricCard(label, value, detail) {
  return `<article class="metric-card"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong><small>${escapeHtml(detail)}</small></article>`;
}

function actionCard(label, count, description, mode, command) {
  return `
    <article class="action-card">
      <div><span>${escapeHtml(label)}</span><strong>${Number(count || 0)}</strong></div>
      <p>${escapeHtml(description)}</p>
      <button onclick="startRunFromStats('${mode}')">${escapeHtml(command)}</button>
    </article>
  `;
}

function renderReviewQueuePreview(rows) {
  const dueRows = sortWordRows(rows.filter((row) => row.status === "review"), "due").slice(0, 6);
  const weakRows = sortWordRows(rows.filter((row) => ["weak", "leech"].includes(row.status)), "weak").slice(0, 6);
  const upcomingRows = sortWordRows(
    rows.filter((row) => Number.isFinite(Number(row.days_until_due)) && Number(row.days_until_due) > 0 && Number(row.seen || 0) > 0),
    "due",
  ).slice(0, 6);
  return `
    <section class="stats-section">
      <div class="section-heading">
        <div><div class="eyebrow">Review queue</div><h2>Words closest to the surface</h2></div>
        <span>Tap Speak for pronunciation</span>
      </div>
      <div class="queue-preview-grid">
        ${renderQueueColumn("Due now", dueRows, "No scheduled review words are due.")}
        ${renderQueueColumn("Weak / leech", weakRows, "No weak or leech words are currently tracked.")}
        ${renderQueueColumn("Upcoming", upcomingRows, "Upcoming review dates appear after more correct retrievals.")}
      </div>
    </section>
  `;
}

function renderQueueColumn(title, rows, emptyText) {
  return `
    <article class="queue-column">
      <h3>${escapeHtml(title)}</h3>
      <div>
        ${rows.length ? rows.map(renderQueueWord).join("") : `<p class="stats-footnote">${escapeHtml(emptyText)}</p>`}
      </div>
    </article>
  `;
}

function renderQueueWord(row) {
  return `
    <div class="queue-word">
      <div>
        <strong>${escapeHtml(row.word)}</strong>
        <span>${escapeHtml(row.status)} | ${formatDueText(row)}</span>
      </div>
      <button type="button" class="inline-speak" onclick='speakWord(${JSON.stringify(row.word)})'>Speak</button>
    </div>
  `;
}

async function startRunFromStats(mode) {
  window.history.pushState({}, "", "/vocab");
  await startRun(mode);
}

function statusMetric(label, count) {
  return `<div><span>${escapeHtml(label)}</span><strong>${Number(count || 0)}</strong></div>`;
}

function moduleMetric(label, values, state) {
  const answered = Number(values?.answered || 0);
  const accuracy = answered ? Math.round(Number(values.correct || 0) / answered * 100) : 0;
  return `
    <article>
      <div><strong>${escapeHtml(label)}</strong><span>${escapeHtml(state)}</span></div>
      <p>${answered ? `${answered} tracked answers | ${accuracy}% correct` : "No activity recorded"}</p>
    </article>
  `;
}

function renderRoutineAdherence(routine) {
  return `
    <article>
      <div><strong>${escapeHtml(routine.name)}</strong><span>${routine.today_complete ? "Complete" : "Pending"}</span></div>
      <p>${Number(routine.month_days_met || 0)} days met | ${Number(routine.month_days_missed || 0)} prior days missed</p>
    </article>
  `;
}

function renderRecentActivity(days) {
  if (!days.length) return `<p class="stats-footnote">No dated activity has been recorded yet.</p>`;
  return `
    <div class="activity-history" aria-label="Recent activity">
      ${days.map((day) => {
        const accuracy = day.answered ? Math.round(day.correct / day.answered * 100) : 0;
        const dailySeconds = Number(day.daily_active_seconds || 0);
        const dailyDuration = dailySeconds > 0
          ? `<small>${formatDurationSeconds(dailySeconds)} Daily</small>`
          : "";
        return `<div><span>${escapeHtml(day.date)}</span><strong>${day.answered}</strong><small>${accuracy}%</small>${dailyDuration}</div>`;
      }).join("")}
    </div>
  `;
}

function renderFatigueComparison(fatigue) {
  if (!fatigue || fatigue.status === "building_baseline") return "";
  return `
    <div class="fatigue-comparison">
      <div><span>Previous 20 accuracy</span><strong>${fatigue.prior_accuracy}%</strong></div>
      <div><span>Latest 20 accuracy</span><strong>${fatigue.recent_accuracy}%</strong></div>
      <div><span>Previous response</span><strong>${fatigue.prior_response_seconds}s</strong></div>
      <div><span>Latest response</span><strong>${fatigue.recent_response_seconds}s</strong></div>
    </div>
  `;
}

async function renderMathPractice(topicKey) {
  activeMathTopic = mathPracticeTopics[topicKey];
  const [data, reviewData] = await Promise.all([
    api(`${activeMathTopic.apiBase}/problems`),
    api("/api/math/review").catch(() => null),
  ]);
  mathReviewData = reviewData;
  if (data.ok === false) {
    shell(`
      <header class="module-heading">
        <div class="eyebrow">Math Practice</div>
        <h1>${escapeHtml(activeMathTopic.missingTitle)}</h1>
      </header>
      <section class="placeholder-panel">
        <p>${escapeHtml(data.message || "Restore the verified problem bank and restart the server.")}</p>
        <a class="text-command" href="/math">Return to Math Practice</a>
      </section>
    `);
    return;
  }
  logProblems = data.problems || [];
  logProgress = data.progress || {};
  logStreak = 0;
  logFeedback = null;
  logDraft = "";
  logImageData = "";
  logImageName = "";
  logOcrResult = null;
  logOcrBusy = false;
  try {
    logScratch = JSON.parse(window.localStorage.getItem(activeMathTopic.storageKey) || "{}") || {};
  } catch (_err) {
    logScratch = {};
  }
  const requestedId = requestedProblemIdFromHash();
  const requestedIndex = logProblems.findIndex((problem) => problem.id === requestedId);
  const unresolved = logProblems.findIndex((problem) => !logProgress[problem.id]?.last_correct);
  logIndex = requestedIndex >= 0 ? requestedIndex : unresolved >= 0 ? unresolved : 0;
  logQuestionStartedAt = performance.now();
  renderLogQuestion();
}

function renderLogQuestion() {
  const problem = logProblems[logIndex];
  if (!problem) {
    shell(`<section class="placeholder-panel"><h2>${escapeHtml(activeMathTopic.missingTitle)}</h2><p>Restore the verified problem bank and restart the server.</p></section>`);
    return;
  }
  const attempted = Object.keys(logProgress).length;
  const correctNow = Object.values(logProgress).filter((item) => item.last_correct).length;
  const attempts = Object.values(logProgress).reduce((total, item) => total + Number(item.attempts || 0), 0);
  const feedbackClass = logFeedback?.message ? "" : logFeedback?.correct ? "good" : logFeedback ? "bad" : "";
  const feedbackText = logFeedback?.message
    ? logFeedback.message
    : logFeedback
    ? logFeedback.correct
      ? `Correct: ${logFeedback.correct_answer}`
      : `${logFeedback.revealed ? "Revealed and marked missed" : "Not quite"}. Exact answer: ${logFeedback.correct_answer}`
    : activeMathTopic.answerHelp;
  shell(`
    <header class="module-heading log-heading">
      <div class="eyebrow">Codex Study Hub</div>
      <h1>${escapeHtml(activeMathTopic.title)}</h1>
      <p>${escapeHtml(activeMathTopic.description)}</p>
    </header>
    <section class="stats-overview log-overview" aria-label="${escapeHtml(activeMathTopic.title)} progress">
      ${metricCard("Currently correct", `${correctNow}/${logProblems.length}`, "latest result per problem")}
      ${metricCard("Encountered", `${attempted}/${logProblems.length}`, "problems attempted")}
      ${metricCard("Total attempts", attempts, "including retries")}
      ${metricCard("Session streak", logStreak, "consecutive correct")}
    </section>
    <section class="log-layout">
      <article class="log-practice-panel">
        <div class="log-problem-head">
          <div><span>Problem</span><strong>${logIndex + 1}/${logProblems.length}</strong></div>
          <div><span>${escapeHtml(problem.action)}</span><strong>${escapeHtml(problem.level)}</strong></div>
        </div>
        <div class="log-expression"><span>${formatLogMath(problem.expression)}</span></div>
        <form class="log-answer-form" onsubmit="submitLogAnswer(event)">
          <input id="log-answer" value="${escapeHtml(logDraft)}" autocomplete="off" autocapitalize="none" spellcheck="false" inputmode="text" placeholder="${escapeHtml(activeMathTopic.answerPlaceholder)}" />
          <button type="submit">Check answer</button>
        </form>
        <div class="log-feedback ${feedbackClass}">${escapeHtml(feedbackText)}</div>
        <label class="log-scratch-label" for="log-scratch">Scratch work</label>
        <textarea id="log-scratch" class="log-scratch" spellcheck="false" oninput="saveLogScratch()" placeholder="${escapeHtml(activeMathTopic.scratchPlaceholder)}">${escapeHtml(logScratch[problem.id] || "")}</textarea>
        ${renderLogHandwriting()}
      </article>
      <aside class="log-side-panel">
        <div class="log-controls">
          <button onclick="moveLogProblem(-1)" ${logIndex === 0 ? "disabled" : ""}>Previous</button>
          <button onclick="moveLogProblem(1)" ${logIndex === logProblems.length - 1 ? "disabled" : ""}>Next</button>
          <button onclick="revealLogAnswer()" ${logFeedback && !logFeedback.message ? "disabled" : ""}>Reveal and mark missed</button>
        </div>
        <div class="log-history" aria-label="Problem navigation">
          ${logProblems.map((item, index) => logHistoryButton(item, index)).join("")}
        </div>
        <div class="log-reasoning">
          <h2>Reasoning</h2>
          ${logFeedback?.steps?.length
            ? `<ol>${logFeedback.steps.map((step) => `<li>${formatLogMath(step)}</li>`).join("")}</ol>`
            : `<p>Reasoning appears after you check or reveal the answer.</p>`}
        </div>
        ${renderTopicAfterAction(activeMathTopic.key)}
      </aside>
    </section>
  `, true);
}

function renderLogHandwriting() {
  const status = logOcrBusy
    ? "Reading handwriting with LM Studio..."
    : logOcrResult?.message
    ? escapeHtml(logOcrResult.message)
    : logImageData
    ? `${escapeHtml(logImageName || "Handwritten work")} is ready to read.`
    : "Paste a screenshot, upload an image, or take a phone photo.";
  const preview = logImageData
    ? `<img src="${logImageData}" alt="Handwritten work selected for recognition" />`
    : `<div><strong>Handwritten work</strong><span>On desktop, copy an Obsidian screenshot and press Ctrl+V on this page.</span></div>`;
  return `
    <section class="log-handwriting-panel" aria-label="Handwriting recognition">
      <div class="log-handwriting-head">
        <div>
          <h2>Check handwritten work</h2>
          <p>${status}</p>
        </div>
        <span>Optional</span>
      </div>
      <input id="log-image-input" class="visually-hidden" type="file" accept="image/*" onchange="loadLogImage(event)" />
      <button class="log-image-preview${logOcrResult?.ok ? " compact" : ""}" type="button" onclick="document.querySelector('#log-image-input')?.click()">
        ${preview}
      </button>
      <div class="log-image-controls">
        <button type="button" onclick="document.querySelector('#log-image-input')?.click()">Upload or take photo</button>
        <button type="button" onclick="readLogWork()" ${!logImageData || logOcrBusy ? "disabled" : ""}>${logOcrBusy ? "Reading..." : "Read work"}</button>
        <button type="button" class="secondary" onclick="clearLogImage()" ${!logImageData ? "disabled" : ""}>Clear</button>
      </div>
    </section>
  `;
}

function logHistoryButton(problem, index) {
  const progress = logProgress[problem.id];
  const state = progress ? (progress.last_correct ? "correct" : "wrong") : "";
  return `<button class="${state}${index === logIndex ? " current" : ""}" onclick="jumpLogProblem(${index})" title="Problem ${index + 1}${progress ? `, ${progress.attempts} attempt${progress.attempts === 1 ? "" : "s"}` : ""}">${index + 1}</button>`;
}

async function submitLogAnswer(event) {
  event.preventDefault();
  const input = document.querySelector("#log-answer");
  const answer = (input?.value || "").trim();
  await submitLogAnswerValue(answer);
}

async function submitLogAnswerValue(answer) {
  if (!answer) {
    logFeedback = { message: "Enter an answer first.", steps: [] };
    renderLogQuestion();
    return;
  }
  saveLogScratch();
  const problem = logProblems[logIndex];
  const result = await api(`${activeMathTopic.apiBase}/answer`, {
    problem_id: problem.id,
    answer,
    response_seconds: Math.max(0, (performance.now() - logQuestionStartedAt) / 1000),
  });
  logProgress = result.progress || logProgress;
  logStreak = result.correct ? logStreak + 1 : 0;
  logFeedback = result;
  logDraft = answer;
  await refreshMathReviewData();
  renderLogQuestion();
}

async function revealLogAnswer() {
  saveLogScratch();
  const problem = logProblems[logIndex];
  const result = await api(`${activeMathTopic.apiBase}/reveal`, {
    problem_id: problem.id,
    response_seconds: Math.max(0, (performance.now() - logQuestionStartedAt) / 1000),
  });
  logProgress = result.progress || logProgress;
  logStreak = 0;
  logFeedback = result;
  logDraft = "";
  await refreshMathReviewData();
  renderLogQuestion();
}

function moveLogProblem(delta) {
  jumpLogProblem(Math.max(0, Math.min(logProblems.length - 1, logIndex + delta)));
}

function jumpLogProblem(index) {
  saveLogScratch();
  logIndex = index;
  logFeedback = null;
  logDraft = "";
  logImageData = "";
  logImageName = "";
  logOcrResult = null;
  logOcrBusy = false;
  logQuestionStartedAt = performance.now();
  renderLogQuestion();
}

function saveLogScratch() {
  const problem = logProblems[logIndex];
  const scratch = document.querySelector("#log-scratch");
  if (!problem || !scratch) return;
  logScratch[problem.id] = scratch.value;
  persistLogScratch();
}

function persistLogScratch() {
  try {
    window.localStorage.setItem(activeMathTopic.storageKey, JSON.stringify(logScratch));
  } catch (_err) {}
}

async function loadLogImage(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  await setLogImage(file);
}

async function setLogImage(file) {
  if (!String(file.type || "").startsWith("image/")) {
    logOcrResult = { message: "Choose an image file." };
    renderLogQuestion();
    return;
  }
  try {
    logImageData = await normalizeLogImage(file);
    logImageName = file.name || "Pasted image";
    logOcrResult = null;
  } catch (error) {
    logImageData = "";
    logImageName = "";
    logOcrResult = { message: error.message || "The image could not be opened." };
  }
  renderLogQuestion();
}

function normalizeLogImage(file) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      try {
        const maxDimension = 1800;
        const scale = Math.min(1, maxDimension / Math.max(image.naturalWidth, image.naturalHeight));
        const width = Math.max(1, Math.round(image.naturalWidth * scale));
        const height = Math.max(1, Math.round(image.naturalHeight * scale));
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const context = canvas.getContext("2d");
        context.fillStyle = "#ffffff";
        context.fillRect(0, 0, width, height);
        context.drawImage(image, 0, 0, width, height);
        resolve(canvas.toDataURL("image/jpeg", 0.9));
      } catch (error) {
        reject(error);
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
    };
    image.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      reject(new Error("That image format could not be opened. Try a screenshot or JPEG."));
    };
    image.src = objectUrl;
  });
}

async function readLogWork() {
  if (!logImageData || logOcrBusy) return;
  const problem = logProblems[logIndex];
  logDraft = document.querySelector("#log-answer")?.value || logDraft;
  saveLogScratch();
  logOcrBusy = true;
  logOcrResult = null;
  renderLogQuestion();
  try {
    const result = await api(`${activeMathTopic.apiBase}/ocr`, {
      problem_id: problem.id,
      image: logImageData,
    });
    if (result.ok) {
      const confidence = result.confidence || "low";
      const transcription = (result.transcription || "No written steps were recognized.").trim();
      logScratch[problem.id] = `Recognized work (${confidence} confidence):\n${transcription}`;
      persistLogScratch();
      logDraft = (result.final_answer || "").trim();
      logOcrResult = {
        ...result,
        message: logDraft
          ? `Scratch work and Exact answer were filled (${confidence} confidence). Review them, then press Check answer.`
          : `Scratch work was filled (${confidence} confidence), but no final answer was found.`,
      };
    } else {
      logOcrResult = { message: result.message || "Handwriting recognition failed." };
    }
  } catch (error) {
    logOcrResult = { message: error.message || "Handwriting recognition failed." };
  } finally {
    logOcrBusy = false;
    renderLogQuestion();
  }
}

function clearLogImage() {
  logImageData = "";
  logImageName = "";
  logOcrResult = null;
  logOcrBusy = false;
  renderLogQuestion();
}

function formatLogMath(value) {
  return escapeHtml(value)
    .replace(/sqrt\(([^)]+)\)/g, "&radic;($1)")
    .replace(/log_([a-z0-9]+)\(([^)]+)\)/gi, "log<sub>$1</sub>($2)")
    .replace(/\^\((-?\d+\/\d+)\)/g, "<sup>$1</sup>")
    .replace(/\^(-?\d+(?:\/\d+)?)/g, "<sup>$1</sup>");
}

function transferRow(label, metric, description) {
  return `
    <article>
      <div><strong>${escapeHtml(label)}</strong><span>${escapeHtml(metric)}</span></div>
      <p>${escapeHtml(description)}</p>
    </article>
  `;
}

function filterWordStats() {
  updateWordStats();
}

function updateWordStats() {
  const list = document.querySelector("#word-stats-list");
  if (!list) return;
  const search = (document.querySelector("#word-stat-search")?.value || "").trim().toLowerCase();
  const status = document.querySelector("#word-stat-status")?.value || "all";
  wordStatSort = document.querySelector("#word-stat-sort")?.value || wordStatSort || "priority";
  const filtered = wordStatRows.filter((row) => {
    const searchText = [
      row.word,
      row.definition,
      row.part_of_speech,
      row.difficulty,
      ...(row.source_tags || []),
    ].join(" ").toLowerCase();
    const matchesWord = !search || searchText.includes(search);
    return matchesWord && (status === "all" || row.status === status);
  });
  const sorted = sortWordRows(filtered, wordStatSort);
  list.innerHTML = sorted.length
    ? sorted.map(renderStatRow).join("")
    : `<p class="subtitle">No words match this filter.</p>`;
  const count = document.querySelector("#word-stat-count");
  if (count) count.textContent = `${sorted.length} word${sorted.length === 1 ? "" : "s"}`;
}

function renderDailyBanner(daily) {
  if (!daily) return "";
  const dailyGoal = Number(daily.daily_goal || daily.recommended_goal || 120);
  const todayAnswered = Number(daily.today_answered || 0);
  const carryover = Number(daily.carryover_questions || 0);
  const backlogBoost = Number(daily.backlog_boost || 0);
  const dailySeconds = Number(daily.today_active_seconds || 0);
  const completionSeconds = Number(daily.today_completion_active_seconds || 0);
  const averageSeconds = Number(daily.average_daily_response_seconds || 0);
  const remaining = Math.max(0, dailyGoal - todayAnswered);
  const status = daily.completed_today ? "Daily minimum complete" : "Daily minimum in progress";
  const section = daily.current_section || { label: "Daily Plan", answered: 0, target: 0 };
  return `
    <article class="daily-card">
      <h2>${status}</h2>
      <div class="daily-grid">
        <div>Daily minimum<br><strong>${todayAnswered}/${dailyGoal}</strong></div>
        <div>${daily.completed_today ? "Completion time" : "Remaining"}<br><strong>${daily.completed_today ? formatDurationSeconds(completionSeconds || dailySeconds) : remaining}</strong></div>
        <div>Word Game time<br><strong>${formatDurationSeconds(dailySeconds)}</strong></div>
        <div>Average pace<br><strong>${averageSeconds ? `${averageSeconds}s` : "new"}</strong></div>
        <div>Plan day<br><strong>${daily.day_index}/${daily.target_days}</strong></div>
        <div>Completed days<br><strong>${daily.completed_days}</strong></div>
        <div>Section<br><strong>${escapeHtml(section.label)}</strong></div>
        <div>Section reps<br><strong>${section.target ? `${section.answered}/${section.target}` : "open"}</strong></div>
        <div>Due today<br><strong>${daily.due_today}</strong></div>
        <div>Weak/leech<br><strong>${daily.weak_words}</strong></div>
        <div>Streak<br><strong>${daily.streak_days}</strong></div>
        <div>Mastered<br><strong>${daily.mastered_words}/${daily.total_words}</strong></div>
      </div>
      <p>${dailyRecommendationText(daily, dailyGoal, carryover, backlogBoost)}</p>
    </article>
  `;
}

function dailyRecommendationText(daily, recommendedGoal, carryover, backlogBoost) {
  const baseGoal = Number(daily.base_daily_goal || 120);
  const parts = [`Today's minimum is ${recommendedGoal}: ${baseGoal} base`];
  if (Number(daily.carryover_goal || carryover) > 0) parts.push(`+${Number(daily.carryover_goal || carryover)} carryover`);
  if (backlogBoost > 0) parts.push(`+${backlogBoost} due/weak boost`);
  if (!daily.completed_today) parts.push(`${Math.max(0, recommendedGoal - Number(daily.today_answered || 0))} left`);
  if (daily.completed_today) parts.push(`done in ${formatDurationSeconds(daily.today_completion_active_seconds || daily.today_active_seconds || 0)}`);
  return parts.join(" ");
}

function renderStatRow(row) {
  const tags = (row.source_tags || []).slice(0, 5);
  const tagMarkup = tags.length
    ? `<div class="stat-tags">${tags.map((tag) => `<span>${escapeHtml(tag)}</span>`).join("")}</div>`
    : "";
  const interval = Number(row.interval_days || 0);
  const streak = Number(row.consecutive_correct || 0) > 0
    ? `${row.consecutive_correct} correct`
    : Number(row.consecutive_wrong || 0) > 0
      ? `${row.consecutive_wrong} wrong`
      : "none";
  return `
    <article class="stat-row">
      <div class="stat-row-head">
        <div>
          <h3>${escapeHtml(row.word)} <small>${escapeHtml(row.part_of_speech || "")}</small></h3>
          <span class="status-pill ${escapeHtml(row.status)}">${escapeHtml(row.status)}</span>
        </div>
        <button type="button" class="inline-speak" onclick='speakWord(${JSON.stringify(row.word)})'>Speak</button>
      </div>
      <p>${escapeHtml(row.definition || "No definition available.")}</p>
      ${tagMarkup}
      <div class="stat-row-metrics">
        <span>Seen <strong>${row.seen}</strong></span>
        <span>Correct <strong>${row.correct}</strong></span>
        <span>Missed <strong>${row.missed}</strong></span>
        <span>Accuracy <strong>${row.accuracy}%</strong></span>
        <span>Mastery <strong>${row.mastery}</strong></span>
        <span>Next <strong>${escapeHtml(formatDueText(row))}</strong></span>
        <span>Interval <strong>${interval}d</strong></span>
        <span>Streak <strong>${escapeHtml(streak)}</strong></span>
        <span>Lapses <strong>${row.lapse_count || 0}</strong></span>
        <span>Avg <strong>${row.avg_response || 0}s</strong></span>
      </div>
      <p class="stat-evidence">Exam exposure ${row.exam_exposures || 0} | Partial correct ${row.exam_partial || 0} | Full correct ${row.exam_full_correct || 0} | Full missed ${row.exam_full_wrong || 0} | Marked unknown ${row.exam_unknown || 0}</p>
    </article>
  `;
}

function sortWordRows(rows, sort) {
  const copy = [...rows];
  const dueDays = (row) => Number.isFinite(Number(row.days_until_due)) ? Number(row.days_until_due) : 99999;
  const recent = (row) => row.last_seen || row.last_wrong || row.last_correct || "";
  const priorityRank = (row) => ({
    leech: 0,
    weak: 1,
    review: 2,
    learning: 3,
    new: 4,
    mastered: 5,
  }[row.status] ?? 6);
  const wordCompare = (left, right) => String(left.word || "").localeCompare(String(right.word || ""));
  copy.sort((left, right) => {
    if (sort === "word") return wordCompare(left, right);
    if (sort === "recent") return recent(right).localeCompare(recent(left)) || wordCompare(left, right);
    if (sort === "mastery") {
      return Number(left.mastery || 0) - Number(right.mastery || 0)
        || Number(right.missed || 0) - Number(left.missed || 0)
        || wordCompare(left, right);
    }
    if (sort === "weak") {
      return priorityRank(left) - priorityRank(right)
        || Number(right.missed || 0) - Number(left.missed || 0)
        || Number(left.mastery || 0) - Number(right.mastery || 0)
        || wordCompare(left, right);
    }
    if (sort === "due") {
      return dueDays(left) - dueDays(right)
        || priorityRank(left) - priorityRank(right)
        || wordCompare(left, right);
    }
    return priorityRank(left) - priorityRank(right)
      || dueDays(left) - dueDays(right)
      || Number(right.missed || 0) - Number(left.missed || 0)
      || Number(left.mastery || 0) - Number(right.mastery || 0)
      || wordCompare(left, right);
  });
  return copy;
}

function formatDueText(row) {
  if (Number(row.seen || 0) === 0) return "unseen";
  if (!row.next_due) return Number(row.seen || 0) ? "not scheduled" : "unseen";
  const days = Number(row.days_until_due);
  if (!Number.isFinite(days)) return row.next_due;
  if (days <= 0) return "due now";
  if (days === 1) return "tomorrow";
  return `${days} days`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderBacklogBanner(daily) {
  if (!daily) return "";
  const due = Number(daily.due_today || 0);
  const weak = Number(daily.weak_words || 0);
  const total = due + weak;
  const dailyGoal = Number(daily.daily_goal || daily.recommended_goal || 120);
  const message = total > 0
    ? "Focused reps for words due today plus weak/leech words. Correct answers schedule them forward; wrong answers keep them active."
    : "Backlog is clear. This mode may fall back to normal mixed practice until more words become due.";
  return `
    <article class="daily-card">
      <h2>Backlog drill</h2>
      <div class="daily-grid">
        <div>Due today<br><strong>${due}</strong></div>
        <div>Weak/leech<br><strong>${weak}</strong></div>
        <div>Total backlog<br><strong>${total}</strong></div>
        <div>Mastered<br><strong>${daily.mastered_words}/${daily.total_words}</strong></div>
        <div>Daily minimum<br><strong>${daily.today_answered}/${dailyGoal}</strong></div>
        <div>Word Game time<br><strong>${formatDurationSeconds(daily.today_active_seconds || 0)}</strong></div>
      </div>
      <p>${message}</p>
    </article>
  `;
}

function renderUnseenBanner(daily) {
  if (!daily) return "";
  const unseen = Number(daily.statuses?.new || 0);
  const dailyGoal = Number(daily.daily_goal || daily.recommended_goal || 120);
  return `
    <article class="daily-card">
      <h2>Unseen word sort</h2>
      <div class="daily-grid">
        <div>Unseen remaining<br><strong>${unseen}</strong></div>
        <div>Words encountered<br><strong>${daily.seen_words}/${daily.total_words}</strong></div>
        <div>Daily minimum<br><strong>${daily.today_answered}/${dailyGoal}</strong></div>
        <div>Word Game time<br><strong>${formatDurationSeconds(daily.today_active_seconds || 0)}</strong></div>
      </div>
      <p>Every question introduces an untouched word. Correct answers enter normal spaced review; wrong answers enter the weak-word backlog.</p>
    </article>
  `;
}

async function renderRoute() {
  const path = currentPath();
  if (!["/afoqt/verbal-analogies", "/afoqt/word-knowledge", "/afoqt/reading-comprehension", "/afoqt/official-samples"].includes(path)) cleanupAfoqtTimer();
  if (path !== "/daily") cleanupDailyOperations();
  if (path !== "/miner") cleanupAvalonDashboard();
  if (path !== "/gre/writing") cleanupGreWritingTimer();
  if (!path.startsWith("/certifications/") && !["/gre/text-completion", "/gre/quant"].includes(path)) cleanupImportedPracticeTimer();
  if (path === "/") return renderHubDashboard();
  if (path === "/vocab") return renderMenu();
  if (path === "/stats") return renderStats();
  if (path === "/gre") return renderGreHub();
  if (path === "/gre/writing") return renderGreWriting();
  if (path === "/certifications") return renderCertificationsHub();
  const importedRoute = await resolveImportedPracticeRoute(path);
  if (importedRoute) return renderImportedPractice(importedRoute);
  if (path === "/afoqt") return renderAfoqtHub();
  if (path === "/afoqt/verbal-analogies") return renderAfoqtVerbalAnalogies();
  if (path === "/afoqt/word-knowledge") return renderAfoqtWordKnowledge();
  if (path === "/afoqt/reading-comprehension") return renderAfoqtReading();
  if (path === "/afoqt/official-samples") return renderAfoqtOfficialSamples();
  if (path === "/math") return renderMathMenu();
  if (path === "/logs") return renderMathPractice("logs");
  if (path === "/factorization") return renderMathPractice("factorization");
  if (path === "/transformations") return renderFunctionTransformations();
  if (path === "/roots") return renderRoots();
  if (path === "/daily") return renderDailyOperations();
  if (path === "/health") return renderHealthLab();
  if (path === "/reading") return renderReadingLibrary();
  if (path === "/miner") return renderAvalonDashboard();
  window.history.replaceState({}, "", "/");
  return renderHubDashboard();
}

window.addEventListener("popstate", () => renderRoute());
document.addEventListener("paste", async (event) => {
  if (!["/logs", "/factorization"].includes(currentPath())) return;
  const imageItem = Array.from(event.clipboardData?.items || []).find((item) =>
    String(item.type || "").startsWith("image/")
  );
  if (!imageItem) return;
  const file = imageItem.getAsFile();
  if (!file) return;
  event.preventDefault();
  await setLogImage(file);
});
document.addEventListener("keydown", (event) => {
  const choice = String(event.key || "").toUpperCase();
  if (!"ABCDE".includes(choice)) return;
  if (currentPath() === "/transformations") {
    if (transformationFeedback || !"ABCD".includes(choice)) return;
    event.preventDefault();
    answerTransformation(choice);
    return;
  }
  if (currentPath() === "/roots") {
    if (!rootRun || rootRun.complete || rootRun.locked || !"ABCD".includes(choice)) return;
    event.preventDefault();
    submitRootChoice(choice);
    return;
  }
  if (importedPracticeRoutes[currentPath()] || importedPracticeData?.routeConfig?.path === currentPath()) {
    if (!importedPracticeRun || importedPracticeRun.locked || importedPracticeRun.index >= importedPracticeRun.questions.length) return;
    const question = importedPracticeRun.questions[importedPracticeRun.index];
    if (!question.choices.some((item) => item.label === choice)) return;
    event.preventDefault();
    chooseImportedPracticeAnswer(choice);
    return;
  }
  if (currentPath() === "/afoqt/word-knowledge") {
    if (!afoqtWordKnowledgeRun || afoqtWordKnowledgeRun.complete || afoqtWordKnowledgeRun.locked) return;
    event.preventDefault();
    submitAfoqtWordKnowledgeChoice(choice);
    return;
  }
  if (currentPath() === "/afoqt/reading-comprehension") {
    if (!afoqtReadingRun || afoqtReadingRun.complete || afoqtReadingRun.locked) return;
    event.preventDefault();
    submitAfoqtReadingChoice(choice);
    return;
  }
  if (currentPath() === "/afoqt/official-samples") {
    if (!afoqtOfficialRun || afoqtOfficialRun.complete || afoqtOfficialRun.locked) return;
    const question = afoqtOfficialRun.questions[afoqtOfficialRun.index];
    if (!Object.prototype.hasOwnProperty.call(question.choices, choice)) return;
    event.preventDefault();
    submitAfoqtOfficialChoice(choice);
    return;
  }
  if (currentPath() !== "/afoqt/verbal-analogies") return;
  if (!afoqtRun || afoqtRun.complete || afoqtRun.locked || afoqtRun.feedback) return;
  event.preventDefault();
  submitAfoqtChoice(choice);
});
renderRoute();
