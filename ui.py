import pygame

from settings import (
    ARENA_BOTTOM,
    ARENA_HEIGHT,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    ARENA_WIDTH,
    BASE_HEIGHT,
    BASE_WIDTH,
    BASE_X,
    BASE_Y,
    BG,
    BRASS,
    COMMAND_HEIGHT,
    COMMAND_WIDTH,
    COMMAND_X,
    COMMAND_Y,
    GOLD,
    BLUE,
    CYAN,
    DARK_RED,
    GRAY,
    GREEN,
    HEIGHT,
    PANEL,
    PANEL_DARK,
    RED,
    WHITE,
    WIDTH,
    YELLOW,
)


class UI:
    def __init__(self):
        pygame.font.init()
        self.big = pygame.font.SysFont("georgia", 40, bold=True)
        self.title = pygame.font.SysFont("georgia", 54, bold=True)
        self.medium = pygame.font.SysFont("arial", 28, bold=True)
        self.font = pygame.font.SysFont("arial", 22)
        self.small = pygame.font.SysFont("arial", 17)
        self.tiny = pygame.font.SysFont("arial", 14)
        self.menu_rects = []
        self.choice_rects = []
        self.review_next_rect = None
        self.review_clear_rect = None
        self.confirm_yes_rect = None
        self.confirm_no_rect = None

    def wrap_text(self, text, font, max_width):
        words = text.split()
        lines = []
        current = ""
        for word in words:
            test = f"{current} {word}".strip()
            if font.size(test)[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def draw_text(self, screen, text, font, color, x, y, max_width=None, center=False):
        lines = self.wrap_text(text, font, max_width) if max_width else text.split("\n")
        for i, line in enumerate(lines):
            surf = font.render(line, True, color)
            rect = surf.get_rect()
            if center:
                rect.centerx = x
                rect.y = y + i * (font.get_height() + 4)
            else:
                rect.topleft = (x, y + i * (font.get_height() + 4))
            screen.blit(surf, rect)
        return y + len(lines) * (font.get_height() + 4)

    def draw_base(self, screen):
        pygame.draw.rect(screen, DARK_RED, (BASE_X, BASE_Y, BASE_WIDTH, BASE_HEIGHT), border_radius=3)
        pygame.draw.rect(screen, GOLD, (BASE_X + 8, BASE_Y + 8, BASE_WIDTH - 16, BASE_HEIGHT - 16), 2)
        for i in range(6):
            x = BASE_X + 28 + i * 54
            pygame.draw.line(screen, BRASS, (x, BASE_Y + 12), (x, BASE_Y + BASE_HEIGHT - 12), 2)
        self.draw_text(screen, "IRON CATHEDRAL FIRING ALTAR", self.small, WHITE, BASE_X + 46, BASE_Y + 19)

    def draw_arena(self, screen):
        pygame.draw.rect(screen, (9, 9, 15), (ARENA_LEFT, ARENA_TOP, ARENA_WIDTH, ARENA_HEIGHT))
        pygame.draw.rect(screen, DARK_RED, (ARENA_LEFT, ARENA_TOP, ARENA_WIDTH, ARENA_HEIGHT), 2)
        for i in range(6):
            x = ARENA_LEFT + i * (ARENA_WIDTH // 5)
            pygame.draw.line(screen, (33, 28, 38), (x, ARENA_TOP), (x, ARENA_BOTTOM), 1)
        for i in range(7):
            y = ARENA_TOP + i * (ARENA_HEIGHT // 6)
            pygame.draw.line(screen, (28, 24, 34), (ARENA_LEFT, y), (ARENA_RIGHT, y), 1)
        for y in range(ARENA_TOP + 26, ARENA_BOTTOM - 70, 76):
            pygame.draw.circle(screen, (48, 39, 45), (ARENA_LEFT + 24, y), 8, 1)
            pygame.draw.circle(screen, (48, 39, 45), (ARENA_RIGHT - 24, y), 8, 1)
        self.draw_text(screen, "ASCENT KILL-LANE", self.tiny, GRAY, ARENA_LEFT + 16, ARENA_TOP + 10)
        self.draw_text(screen, "HOSTILES DESCEND", self.tiny, RED, ARENA_RIGHT - 158, ARENA_TOP + 10)

    def draw_hud(self, screen, score, health, round_number, streak, answered, correct, boss_keys=0):
        pygame.draw.rect(screen, PANEL_DARK, (0, 0, WIDTH, 74))
        accuracy = 0 if answered == 0 else correct / answered * 100
        hud = f"Health {health}   Score {score}   Round {round_number}   Streak {streak}   Accuracy {accuracy:.0f}%   Keys {boss_keys}"
        hud_font = self.medium if self.medium.size(hud)[0] <= 760 else self.font
        self.draw_text(screen, hud, hud_font, WHITE, 14, 18)
        self.draw_text(screen, "Click or A-D answer   Esc pause   Enter continue", self.tiny, GRAY, 14, 52)
        self.draw_text(screen, "F optional boss recall   Boss: type word + Enter", self.tiny, GRAY, 300, 52)

    def draw_question_panel(self, screen, question, feedback="", boss_input="", boss=False, boss_read_remaining=0):
        self.choice_rects = []
        pygame.draw.rect(screen, PANEL_DARK, (COMMAND_X - 8, COMMAND_Y - 8, COMMAND_WIDTH + 16, COMMAND_HEIGHT + 16), border_radius=2)
        pygame.draw.rect(screen, PANEL, (COMMAND_X, COMMAND_Y, COMMAND_WIDTH, COMMAND_HEIGHT), border_radius=2)
        pygame.draw.rect(screen, DARK_RED, (COMMAND_X, COMMAND_Y, COMMAND_WIDTH, COMMAND_HEIGHT), 2)
        pygame.draw.line(screen, GOLD, (COMMAND_X + 16, COMMAND_Y + 48), (COMMAND_X + COMMAND_WIDTH - 16, COMMAND_Y + 48), 2)
        header = "BOSS RECALL" if boss else "LEXICON TARGET"
        self.draw_text(screen, header, self.small, GOLD, COMMAND_X + 20, COMMAND_Y + 16)
        prompt_width = COMMAND_WIDTH - 40
        prompt_font = self.font
        if len(self.wrap_text(question.prompt, prompt_font, prompt_width)) > 5:
            prompt_font = self.small
        if len(self.wrap_text(question.prompt, prompt_font, prompt_width)) > 6:
            prompt_font = self.tiny
        prompt_end = self.draw_text(
            screen,
            question.prompt,
            prompt_font,
            WHITE,
            COMMAND_X + 20,
            COMMAND_Y + 70,
            max_width=prompt_width,
        )

        if boss:
            if boss_read_remaining > 0:
                self.draw_text(screen, f"Read window: {boss_read_remaining}s", self.small, YELLOW, COMMAND_X + 20, max(COMMAND_Y + 184, prompt_end + 12))
            else:
                self.draw_text(screen, "Type the vocabulary word from memory.", self.small, CYAN, COMMAND_X + 20, max(COMMAND_Y + 184, prompt_end + 12))
            y = max(COMMAND_Y + 250, prompt_end + 72)
            answer = question.typing_answer or question.correct_answer
            typed = boss_input
            x = COMMAND_X + 20
            for i, char in enumerate(answer):
                color = GRAY
                display_char = "_" if char != " " else " "
                if i < len(typed):
                    color = GREEN if typed[i].lower() == char.lower() else RED
                    display_char = typed[i]
                surf = self.medium.render(display_char, True, color)
                screen.blit(surf, (x, y))
                x += max(surf.get_width() + 4, 18)
            typed_surf = self.font.render(f"Typed: {typed}", True, CYAN)
            screen.blit(typed_surf, (COMMAND_X + 20, y + 48))
        else:
            y = max(COMMAND_Y + 220, prompt_end + 16)
            letters = ["A", "B", "C", "D"]
            choice_gap = 8
            choice_bottom = COMMAND_Y + COMMAND_HEIGHT - 72
            available_height = max(232, choice_bottom - y)
            choice_height = min(74, max(56, (available_height - choice_gap * 3) // 4))
            for i, choice in enumerate(question.choices):
                box_y = y + i * (choice_height + choice_gap)
                choice_rect = pygame.Rect(COMMAND_X + 18, box_y, COMMAND_WIDTH - 36, choice_height)
                self.choice_rects.append((choice_rect, i))
                pygame.draw.rect(screen, (22, 22, 31), choice_rect, border_radius=2)
                pygame.draw.rect(screen, BRASS, choice_rect, 1)
                pygame.draw.rect(screen, DARK_RED, (COMMAND_X + 30, box_y + 11, 34, 34), border_radius=2)
                self.draw_text(screen, letters[i], self.font, GOLD, COMMAND_X + 41, box_y + 14)
                choice_font = self.small
                wrapped = self.wrap_text(choice, choice_font, COMMAND_WIDTH - 118)
                if len(wrapped) > 2:
                    choice_font = self.tiny
                    wrapped = self.wrap_text(choice, choice_font, COMMAND_WIDTH - 118)
                line_height = choice_font.get_height() + 3
                visible_lines = wrapped[:3]
                text_y = box_y + max(8, (choice_rect.height - len(visible_lines) * line_height) // 2)
                for line in visible_lines:
                    self.draw_text(screen, line, choice_font, WHITE, COMMAND_X + 76, text_y, max_width=COMMAND_WIDTH - 118)
                    text_y += line_height

        if feedback:
            self.draw_text(screen, feedback, self.small, YELLOW, COMMAND_X + 20, COMMAND_Y + COMMAND_HEIGHT - 42, max_width=COMMAND_WIDTH - 40)

    def menu(self, screen, selected, items):
        self.menu_rects = []
        screen.fill(BG)
        self.draw_text(screen, "GRIMDARK VOCAB DEFENSE", self.title, WHITE, WIDTH // 2, 68, center=True)
        self.draw_text(screen, "Void Knights hold the Iron Cathedral by mastering mortal language.", self.font, GRAY, WIDTH // 2, 135, center=True)
        y = 205
        for i, label in enumerate(items):
            color = YELLOW if i == selected else WHITE
            prefix = "> " if i == selected else "  "
            item_y = y + i * 42
            self.draw_text(screen, prefix + label, self.medium, color, WIDTH // 2, item_y, center=True)
            text_width = self.medium.size(prefix + label)[0]
            self.menu_rects.append((pygame.Rect(WIDTH // 2 - text_width // 2 - 18, item_y - 4, text_width + 36, self.medium.get_height() + 10), i))
        self.draw_text(screen, "Use Up/Down, click, or Enter. Escape pauses during battle.", self.small, GRAY, WIDTH // 2, HEIGHT - 44, center=True)

    def overlay_center(self, screen, title, lines):
        pygame.draw.rect(screen, (0, 0, 0), (0, 0, WIDTH, HEIGHT))
        self.draw_text(screen, title, self.big, YELLOW, WIDTH // 2, 120, center=True)
        y = 205
        for line in lines:
            y = self.draw_text(screen, line, self.font, WHITE, WIDTH // 2, y, max_width=760, center=True) + 12

    def draw_stats_screen(self, screen, progress, vocab_entries=None, scroll=0, daily_status=None):
        screen.fill(BG)
        self.draw_text(screen, "ARCHIVE SERVITOR STATS", self.big, YELLOW, WIDTH // 2, 42, center=True)
        total = progress.get("total_questions_answered", 0)
        correct = progress.get("total_correct", 0)
        wrong = progress.get("total_wrong", 0)
        accuracy = 0 if total == 0 else correct / total * 100
        lines = [
            f"Answered {total}   Correct {correct}   Wrong {wrong}   Accuracy {accuracy:.1f}%",
            f"Best score {progress.get('best_score', 0)}   Best streak {progress.get('best_streak', 0)}   Review queue {len(progress.get('missed_words', []))}",
        ]
        y = 98
        for line in lines:
            y = self.draw_text(screen, line, self.font, WHITE, 58, y) + 4

        if daily_status:
            daily_line = (
                f"Daily plan: Day {daily_status['day_index']}/{daily_status['target_days']}   "
                f"Plan reps {daily_status['today_answered']}/{daily_status['daily_goal']} rec {daily_status['recommended_goal']}   "
                f"All activity {daily_status['activity_today_answered']}/{daily_status['personal_target']}   "
                f"Carry {daily_status['carryover_questions']}   "
                f"{daily_status['current_section']['label']}   "
                f"Due {daily_status['due_today']}   Weak {daily_status['weak_words']}   "
                f"Completed {daily_status['completed_days']}   Streak {daily_status['streak_days']}   "
                f"Mastered {daily_status['mastered_words']}/{daily_status['total_words']}"
            )
            y = self.draw_text(screen, daily_line, self.small, YELLOW, 58, y + 4, max_width=980) + 4

        self.draw_text(screen, "Mouse wheel or Up/Down scroll   PageUp/PageDown jump   Enter/Escape return", self.small, GRAY, 58, 172)
        rows = self.word_stat_rows(progress, vocab_entries or [])
        if not rows:
            self.draw_text(screen, "No word stats yet. Play a few rounds and this table will fill in.", self.font, WHITE, 58, 250)
            return

        max_scroll = max(0, len(rows) - 14)
        scroll = max(0, min(scroll, max_scroll))
        visible = rows[scroll : scroll + 14]

        table_y = 212
        pygame.draw.rect(screen, PANEL_DARK, (42, table_y - 12, WIDTH - 84, 420), border_radius=2)
        pygame.draw.rect(screen, BRASS, (42, table_y - 12, WIDTH - 84, 420), 1)
        headers = [
            ("Word", 58),
            ("Seen", 250),
            ("OK", 312),
            ("Miss", 368),
            ("Acc", 430),
            ("Mastery", 492),
            ("Due", 586),
            ("Last", 650),
            ("Avg", 718),
            ("Status", 786),
        ]
        for label, x in headers:
            self.draw_text(screen, label, self.small, CYAN, x, table_y)
        pygame.draw.line(screen, BRASS, (54, table_y + 27), (WIDTH - 54, table_y + 27), 1)

        y = table_y + 42
        for row in visible:
            color = WHITE
            if row["status"] in ("weak", "leech", "trouble"):
                color = RED
            elif row["status"] == "mastered":
                color = GREEN
            elif row["seen_count"] == 0 or row["status"] == "new":
                color = GRAY

            values = [
                (row["word"], 58, 178),
                (str(row["seen_count"]), 250, None),
                (str(row["correct_count"]), 312, None),
                (str(row["missed_count"]), 368, None),
                (f"{row['accuracy']:.0f}%", 430, None),
                (str(row["mastery_score"]), 492, None),
                (str(row["next_due"]), 586, None),
                (f"{row['last_response_seconds']:.1f}", 650, None),
                (f"{row['average_response_seconds']:.1f}", 718, None),
                (row["status"], 786, 180),
            ]
            for value, x, max_width in values:
                self.draw_text(screen, value, self.small, color, x, y, max_width=max_width)
            y += 26

        footer = f"Showing {scroll + 1}-{scroll + len(visible)} of {len(rows)}"
        self.draw_text(screen, footer, self.small, GRAY, 58, HEIGHT - 48)

    def word_stat_rows(self, progress, vocab_entries):
        per_word = progress.get("per_word", {})
        words = []
        if vocab_entries:
            words = [entry.word for entry in vocab_entries]
        else:
            words = list(per_word.keys())

        rows = []
        for word in words:
            stats = per_word.get(word, {})
            seen = stats.get("seen_count", 0)
            correct = stats.get("correct_count", 0)
            missed = stats.get("missed_count", 0)
            mastery = stats.get("mastery_score", 0)
            accuracy = 0 if seen == 0 else correct / seen * 100
            status = stats.get("status", "new" if seen == 0 else "learning")
            rows.append(
                {
                    "word": word,
                    "seen_count": seen,
                    "correct_count": correct,
                    "missed_count": missed,
                    "accuracy": accuracy,
                    "mastery_score": mastery,
                    "next_due": stats.get("next_due", stats.get("next_due_round", 1)),
                    "last_response_seconds": float(stats.get("last_response_seconds", 0) or 0),
                    "average_response_seconds": float(stats.get("average_response_seconds", 0) or 0),
                    "status": status,
                }
            )

        status_rank = {"leech": 0, "weak": 1, "review": 2, "learning": 3, "mastered": 4, "new": 5, "unseen": 5}
        rows.sort(
            key=lambda row: (
                status_rank[row["status"]],
                row["mastery_score"],
                -row["missed_count"],
                row["word"].lower(),
            )
        )
        return rows

    def draw_review_screen(self, screen, entry, index, total, confirm_clear=False, word_stats=None):
        self.review_next_rect = None
        self.review_clear_rect = None
        self.confirm_yes_rect = None
        self.confirm_no_rect = None
        screen.fill(BG)
        self.draw_text(screen, "MISSED WORD REVIEW", self.big, YELLOW, WIDTH // 2, 58, center=True)
        if entry is None:
            self.draw_text(screen, "No missed words await judgment.", self.medium, WHITE, WIDTH // 2, 250, center=True)
            self.draw_text(screen, "Click, Enter, or Escape to return.", self.font, GRAY, WIDTH // 2, 310, center=True)
            self.review_next_rect = pygame.Rect(0, 0, WIDTH, HEIGHT)
            return
        word_stats = word_stats or {}
        y = 130
        self.draw_text(screen, f"{index + 1}/{total}: {entry.word} ({entry.part_of_speech})", self.medium, CYAN, 90, y)
        y += 48
        y = self.draw_text(screen, f"Definition: {entry.definition}", self.font, WHITE, 90, y, max_width=880) + 14
        y = self.draw_text(screen, f"Synonyms: {', '.join(entry.synonyms) or 'None listed'}", self.font, WHITE, 90, y, max_width=880) + 14
        y = self.draw_text(screen, f"Antonyms: {', '.join(entry.antonyms) or 'None listed'}", self.font, WHITE, 90, y, max_width=880) + 14
        y = self.draw_text(screen, f"Example: {entry.example_sentence}", self.font, WHITE, 90, y, max_width=880) + 20

        seen = word_stats.get("seen_count", 0)
        correct = word_stats.get("correct_count", 0)
        missed = word_stats.get("missed_count", 0)
        mastery = word_stats.get("mastery_score", 0)
        next_due = word_stats.get("next_due_round", 1)
        last_round = word_stats.get("last_seen_round", 0)
        last_seconds = float(word_stats.get("last_response_seconds", 0) or 0)
        average_seconds = float(word_stats.get("average_response_seconds", 0) or 0)
        accuracy = 0 if seen == 0 else correct / seen * 100

        pygame.draw.rect(screen, PANEL_DARK, (90, y, 890, 112), border_radius=2)
        pygame.draw.rect(screen, BRASS, (90, y, 890, 112), 1)
        self.draw_text(screen, "Your stats for this word", self.small, GOLD, 112, y + 12)
        stat_line_1 = (
            f"Seen {seen}   Correct {correct}   Missed {missed}   Accuracy {accuracy:.0f}%   Mastery {mastery}"
        )
        stat_line_2 = (
            f"Next due round {next_due}   Last seen round {last_round}   Last response {last_seconds:.1f}s   Avg response {average_seconds:.1f}s"
        )
        self.draw_text(screen, stat_line_1, self.small, WHITE, 112, y + 42)
        self.draw_text(screen, stat_line_2, self.small, WHITE, 112, y + 70)

        self.review_next_rect = pygame.Rect(90, 118, 890, HEIGHT - 220)
        self.review_clear_rect = pygame.Rect(812, HEIGHT - 82, 168, 38)
        pygame.draw.rect(screen, PANEL_DARK, self.review_clear_rect, border_radius=2)
        pygame.draw.rect(screen, BRASS, self.review_clear_rect, 1)
        self.draw_text(screen, "Clear reviewed", self.small, YELLOW, self.review_clear_rect.centerx, self.review_clear_rect.y + 9, center=True)
        self.draw_text(screen, "Click card or Enter/Space next   C clear reviewed list   Escape menu", self.font, GRAY, 90, HEIGHT - 70)
        if confirm_clear:
            self.draw_text(screen, "Confirm clearing missed words?", self.medium, RED, WIDTH // 2, HEIGHT - 144, center=True)
            self.confirm_yes_rect = pygame.Rect(WIDTH // 2 - 138, HEIGHT - 96, 104, 42)
            self.confirm_no_rect = pygame.Rect(WIDTH // 2 + 34, HEIGHT - 96, 104, 42)
            pygame.draw.rect(screen, DARK_RED, self.confirm_yes_rect, border_radius=2)
            pygame.draw.rect(screen, PANEL_DARK, self.confirm_no_rect, border_radius=2)
            pygame.draw.rect(screen, BRASS, self.confirm_yes_rect, 1)
            pygame.draw.rect(screen, BRASS, self.confirm_no_rect, 1)
            self.draw_text(screen, "Yes", self.font, WHITE, self.confirm_yes_rect.centerx, self.confirm_yes_rect.y + 9, center=True)
            self.draw_text(screen, "No", self.font, WHITE, self.confirm_no_rect.centerx, self.confirm_no_rect.y + 9, center=True)
