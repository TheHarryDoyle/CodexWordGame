WIDTH = 1100
HEIGHT = 720
FPS = 60

TITLE = "Grimdark Vocab Defense"

DATA_DIR = "data"
VOCAB_FILE = "data/vocab.json"
VOCAB_SUPPLEMENT_FILES = [
    "data/vocab_builder_entries.json",
]
PROGRESS_FILE = "data/progress.json"
HUB_ACTIVITY_FILE = "data/study_hub.db"
LOG_PROBLEMS_FILE = "data/log_problems.json"
FACTORIZATION_PROBLEMS_FILE = "data/factorization_problems.json"
AFOQT_VERBAL_ANALOGIES_FILE = "data/afoqt_verbal_analogies.json"
AFOQT_READING_COMPREHENSION_FILE = "data/afoqt_reading_comprehension.json"
VOCAB_ANALOGY_CANDIDATES_FILE = "data/vocab_analogy_candidates.json"
GRE_PDF_QUESTIONS_FILE = "data/gre_pdf_questions.json"
CERTIFICATION_PDF_QUESTIONS_FILE = "data/certification_pdf_questions.json"
VOCAB_BUILDER_ROOTS_FILE = "data/vocab_builder_roots.json"

ARENA_LEFT = 34
ARENA_TOP = 86
ARENA_WIDTH = 670
ARENA_HEIGHT = 574
ARENA_RIGHT = ARENA_LEFT + ARENA_WIDTH
ARENA_BOTTOM = ARENA_TOP + ARENA_HEIGHT

BASE_WIDTH = 330
BASE_HEIGHT = 58
BASE_X = ARENA_LEFT + ARENA_WIDTH // 2 - BASE_WIDTH // 2
BASE_Y = ARENA_BOTTOM - BASE_HEIGHT - 10

COMMAND_X = ARENA_RIGHT + 18
COMMAND_Y = 92
COMMAND_WIDTH = WIDTH - COMMAND_X - 28
COMMAND_HEIGHT = HEIGHT - COMMAND_Y - 34

STARTING_HEALTH = 10
STARTING_ENEMY_SPEED = 0.55
ROUND_LENGTH = 8
DAILY_PLAN_DAYS = 30
DAILY_QUESTION_GOAL = 120
DAILY_SECTION_PLAN = [
    ("new", "New Word Assault", 30),
    ("review", "Due Review", 40),
    ("weak", "Weak Word Purge", 25),
    ("exam", "Mixed Exam Drill", 15),
    ("reinforce", "Final Review Drill", 10),
]
BOSS_READ_SECONDS = 5
BOSS_KEY_SCORE_INTERVAL = 1000
BOSS_CLEAR_BONUS = 500
MAX_ACTIVE_ENEMIES = 4
ENABLE_WORD_SPEECH = True
SPEECH_RATE = -2
SPEECH_VOLUME = 90

CORRECT_SCORE = 100
STREAK_BONUS = 12
WRONG_SCORE_PENALTY = 35

MASTERY_MIN = -5
MASTERY_MAX = 10
MASTERY_FOR_REDUCED_WEIGHT = 5

WHITE = (235, 236, 232)
BLACK = (8, 8, 12)
BG = (15, 16, 24)
PANEL = (34, 34, 46)
PANEL_DARK = (23, 23, 32)
INK = (10, 10, 16)
GOLD = (201, 170, 82)
BRASS = (139, 106, 50)
RED = (203, 64, 72)
GREEN = (91, 188, 129)
YELLOW = (224, 196, 102)
BLUE = (96, 147, 212)
PURPLE = (151, 104, 196)
GRAY = (136, 137, 146)
DARK_RED = (106, 39, 45)
CYAN = (105, 204, 210)

QUESTION_TYPES = [
    "definition",
    "reverse",
    "synonym",
    "antonym",
    "sentence",
]

DAILY_QUESTION_TYPES = [
    "definition",
    "definition",
    "reverse",
    "sentence",
    "synonym",
    "antonym",
]

MODE_LABELS = {
    "daily": "Daily Month Plan",
    "unseen": "Unseen Word Sort",
    "backlog": "Due + Weak Drill",
    "precision": "Precision Drill",
    "mixed": "Mixed Mode",
    "definition": "Definition Mode",
    "reverse": "Reverse Definition Mode",
    "synonym": "Synonym Mode",
    "antonym": "Antonym Mode",
    "sentence": "Sentence Completion Mode",
    "review": "Review Missed Words",
    "stats": "View Stats",
}
