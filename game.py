import random
import uuid
import sys

import pygame

from enemy import Enemy
from hub_stats import ActivityStore
from player import Player
from question import QuestionFactory
from settings import (
    BG,
    ARENA_BOTTOM,
    ARENA_LEFT,
    ARENA_RIGHT,
    ARENA_TOP,
    BOSS_CLEAR_BONUS,
    BOSS_KEY_SCORE_INTERVAL,
    CORRECT_SCORE,
    FPS,
    GREEN,
    HEIGHT,
    MAX_ACTIVE_ENEMIES,
    MODE_LABELS,
    QUESTION_TYPES,
    RED,
    ROUND_LENGTH,
    STREAK_BONUS,
    WHITE,
    WIDTH,
    WRONG_SCORE_PENALTY,
)
from speech import SpeechManager
from stats import ProgressManager
from ui import UI
from vocab import VocabBank


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Grimdark Vocab Defense")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.ui = UI()
        self.vocab = VocabBank()
        self.progress_manager = ProgressManager()
        self.progress = self.progress_manager.load()
        self.activity_store = ActivityStore()
        self.activity_store.seed_vocab_baselines(self.progress)
        self.activity_session_id = f"pygame-{uuid.uuid4().hex[:12]}"
        self.question_factory = None
        self.speech = SpeechManager()

        self.player = Player()
        self.state = "menu"
        self.mode = "mixed"
        self.menu_items = [
            "Daily Month Plan",
            "Unseen Word Sort",
            "Due + Weak Drill",
            "Precision Drill",
            "Start Mixed Mode",
            "Definition Mode",
            "Reverse Mode",
            "Synonym Mode",
            "Antonym Mode",
            "Sentence Mode",
            "Review Missed Words",
            "View Stats",
            "Quit",
        ]
        self.menu_selected = 0
        self.enemies = []
        self.active_enemy = None
        self.spawn_timer = 0
        self.score = 0
        self.streak = 0
        self.boss_keys = 0
        self.next_boss_key_score = BOSS_KEY_SCORE_INTERVAL
        self.round_number = 1
        self.round_answered = 0
        self.round_correct = 0
        self.round_correct_words = []
        self.round_missed_words = []
        self.total_answered_this_run = 0
        self.total_correct_this_run = 0
        self.feedback = ""
        self.feedback_timer = 0
        self.boss_input = ""
        self.review_index = 0
        self.confirm_clear = False
        self.stats_scroll = 0
        self.summary_scroll = 0
        self.last_spoken_question_key = None

    def run(self):
        try:
            self.vocab.load(self.progress.get("custom_vocab", []))
            self.progress_manager.ensure_daily_plan()
            self.question_factory = QuestionFactory(self.vocab)
        except Exception as exc:
            self.fatal_error(str(exc))
            return

        while True:
            dt = self.clock.tick(FPS)
            self.handle_events()
            self.update(dt)
            self.draw()

    def fatal_error(self, message):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN)
                ):
                    pygame.quit()
                    return
            self.screen.fill(BG)
            self.ui.overlay_center(
                self.screen,
                "DATA ERROR",
                [message, "Check data/vocab.json, then restart. Press Enter or Escape to quit."],
            )
            pygame.display.flip()

    def reset_run(self, mode):
        self.mode = mode
        self.player.reset()
        self.enemies = []
        self.active_enemy = None
        self.spawn_timer = 0
        self.score = 0
        self.streak = 0
        self.boss_keys = 0
        self.next_boss_key_score = BOSS_KEY_SCORE_INTERVAL
        self.round_number = 1
        self.round_answered = 0
        self.round_correct = 0
        self.round_correct_words = []
        self.round_missed_words = []
        self.summary_scroll = 0
        self.total_answered_this_run = 0
        self.total_correct_this_run = 0
        self.feedback = ""
        self.boss_input = ""
        self.state = "playing"

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.handle_mouse_click(event.pos)
                continue
            if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
                self.handle_mouse_wheel(1 if event.button == 4 else -1)
                continue
            if event.type == pygame.MOUSEWHEEL:
                self.handle_mouse_wheel(event.y)
                continue
            if event.type != pygame.KEYDOWN:
                continue

            if self.state == "menu":
                self.handle_menu_key(event.key)
            elif self.state == "playing":
                self.handle_playing_key(event)
            elif self.state == "paused":
                if event.key == pygame.K_ESCAPE:
                    self.state = "playing"
                elif event.key == pygame.K_RETURN:
                    self.state = "menu"
            elif self.state in ("round_summary", "game_over"):
                if self.state == "round_summary" and event.key == pygame.K_DOWN:
                    self.summary_scroll += 1
                elif self.state == "round_summary" and event.key == pygame.K_UP:
                    self.summary_scroll = max(0, self.summary_scroll - 1)
                elif self.state == "round_summary" and event.key == pygame.K_PAGEDOWN:
                    self.summary_scroll += 7
                elif self.state == "round_summary" and event.key == pygame.K_PAGEUP:
                    self.summary_scroll = max(0, self.summary_scroll - 7)
                elif event.key == pygame.K_RETURN:
                    if self.state == "round_summary":
                        self.next_round()
                    else:
                        self.state = "menu"
                elif event.key == pygame.K_ESCAPE:
                    self.state = "menu"
            elif self.state == "review":
                self.handle_review_key(event.key)
            elif self.state == "stats":
                if event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                    self.state = "menu"
                elif event.key == pygame.K_DOWN:
                    self.stats_scroll += 1
                elif event.key == pygame.K_UP:
                    self.stats_scroll = max(0, self.stats_scroll - 1)
                elif event.key == pygame.K_PAGEDOWN:
                    self.stats_scroll += 12
                elif event.key == pygame.K_PAGEUP:
                    self.stats_scroll = max(0, self.stats_scroll - 12)

    def handle_mouse_click(self, pos):
        if self.state == "menu":
            for rect, index in self.ui.menu_rects:
                if rect.collidepoint(pos):
                    self.menu_selected = index
                    self.activate_menu_selection()
                    return
        elif self.state == "playing":
            if self.active_enemy and not self.active_enemy.boss:
                question = self.active_enemy.question
                for rect, index in self.ui.choice_rects:
                    if rect.collidepoint(pos) and index < len(question.choices):
                        self.submit_choice(question.choices[index])
                        return
        elif self.state == "paused":
            self.state = "playing"
        elif self.state == "round_summary":
            self.next_round()
        elif self.state == "game_over":
            self.state = "menu"
        elif self.state == "review":
            self.handle_review_click(pos)
        elif self.state == "stats":
            return

    def handle_mouse_wheel(self, amount):
        if self.state == "stats":
            self.stats_scroll = max(0, self.stats_scroll - amount * 3)
        elif self.state == "round_summary":
            self.summary_scroll = max(0, self.summary_scroll - amount * 3)
        elif self.state == "review" and self.sorted_review_words():
            if amount < 0:
                self.review_index = (self.review_index + 1) % len(self.sorted_review_words())
            elif amount > 0:
                self.review_index = (self.review_index - 1) % len(self.sorted_review_words())

    def handle_menu_key(self, key):
        if key == pygame.K_UP:
            self.menu_selected = (self.menu_selected - 1) % len(self.menu_items)
        elif key == pygame.K_DOWN:
            self.menu_selected = (self.menu_selected + 1) % len(self.menu_items)
        elif key == pygame.K_RETURN:
            self.activate_menu_selection()

    def activate_menu_selection(self):
        modes = ["daily", "unseen", "backlog", "precision", "mixed", "definition", "reverse", "synonym", "antonym", "sentence"]
        if self.menu_selected < len(modes):
            self.reset_run(modes[self.menu_selected])
        elif self.menu_selected == 10:
            self.review_index = 0
            self.confirm_clear = False
            self.state = "review"
        elif self.menu_selected == 11:
            self.stats_scroll = 0
            self.state = "stats"
        else:
            self.quit()

    def handle_playing_key(self, event):
        if event.key == pygame.K_ESCAPE:
            self.state = "paused"
            return
        if event.key == pygame.K_f and self.mode == "daily":
            self.feedback = "Daily Plan uses multiple-choice review only. Boss recall is available in other modes."
            self.feedback_timer = 1600
            return
        if event.key == pygame.K_f and (not self.active_enemy or not self.active_enemy.boss):
            self.summon_boss()
            return
        if not self.active_enemy:
            return

        question = self.active_enemy.question
        if self.active_enemy.boss:
            if event.key == pygame.K_BACKSPACE:
                self.boss_input = self.boss_input[:-1]
            elif event.key == pygame.K_RETURN:
                self.submit_boss_answer()
            elif event.unicode and event.unicode.isprintable() and len(self.boss_input) < 32:
                self.boss_input += event.unicode
            return

        key_to_index = {
            pygame.K_1: 0,
            pygame.K_2: 1,
            pygame.K_3: 2,
            pygame.K_4: 3,
            pygame.K_a: 0,
            pygame.K_b: 1,
            pygame.K_c: 2,
            pygame.K_d: 3,
        }
        if event.key in key_to_index:
            idx = key_to_index[event.key]
            if idx < len(question.choices):
                self.submit_choice(question.choices[idx])

    def handle_review_key(self, key):
        if self.confirm_clear:
            if key == pygame.K_y:
                self.progress_manager.clear_missed_words()
                self.progress = self.progress_manager.progress
                self.review_index = 0
                self.confirm_clear = False
            elif key in (pygame.K_n, pygame.K_ESCAPE):
                self.confirm_clear = False
            return

        if key in (pygame.K_RETURN, pygame.K_SPACE):
            total = len(self.sorted_review_words())
            if total:
                self.review_index = (self.review_index + 1) % total
            else:
                self.state = "menu"
        elif key == pygame.K_c and self.progress.get("missed_words"):
            self.confirm_clear = True
        elif key == pygame.K_ESCAPE:
            self.state = "menu"

    def handle_review_click(self, pos):
        if self.confirm_clear:
            if self.ui.confirm_yes_rect and self.ui.confirm_yes_rect.collidepoint(pos):
                self.progress_manager.clear_missed_words()
                self.progress = self.progress_manager.progress
                self.review_index = 0
                self.confirm_clear = False
            elif self.ui.confirm_no_rect and self.ui.confirm_no_rect.collidepoint(pos):
                self.confirm_clear = False
            return

        if self.ui.review_clear_rect and self.ui.review_clear_rect.collidepoint(pos) and self.sorted_review_words():
            self.confirm_clear = True
            return

        if self.ui.review_next_rect and self.ui.review_next_rect.collidepoint(pos):
            total = len(self.sorted_review_words())
            if total:
                self.review_index = (self.review_index + 1) % total
            else:
                self.state = "menu"

    def submit_choice(self, answer):
        enemy = self.active_enemy
        question = enemy.question
        correct = answer == question.correct_answer
        self.record_answer(enemy, correct, selected_answer=answer)

    def submit_boss_answer(self):
        enemy = self.active_enemy
        question = enemy.question
        correct_answer = self.normalize_answer(question.typing_answer or question.correct_answer)
        selected_answer = self.boss_input.strip()
        correct = self.normalize_answer(selected_answer) == correct_answer
        self.boss_input = ""
        self.record_answer(enemy, correct, selected_answer=selected_answer, typed=True)

    def record_answer(self, enemy, correct, selected_answer="", typed=False):
        question = enemy.question
        response_seconds = max(0, (pygame.time.get_ticks() - enemy.question_started_ms) / 1000)
        self.round_answered += 1
        self.total_answered_this_run += 1
        killed = False
        should_refresh_question = False
        if correct:
            self.round_correct += 1
            self.total_correct_this_run += 1
            self.streak += 1
            self.score += CORRECT_SCORE + self.streak * STREAK_BONUS
            if question.source_word not in self.round_correct_words:
                self.round_correct_words.append(question.source_word)
            killed = enemy.damage(1)
            self.feedback = f"Correct: {self.correction_text(question)}"
            if killed:
                self.remove_enemy(enemy)
                if enemy.boss:
                    self.score += BOSS_CLEAR_BONUS
                    self.feedback = f"Boss banished! Correct: {self.correction_text(question)} +{BOSS_CLEAR_BONUS} score."
            else:
                should_refresh_question = True
        else:
            self.streak = 0
            self.score = max(0, self.score - WRONG_SCORE_PENALTY)
            enemy.punish_wrong_answer()
            if question.source_word not in self.round_missed_words:
                self.round_missed_words.append(question.source_word)
            if enemy.boss:
                self.remove_enemy(enemy)
                self.feedback = f"Boss retreats - correct answer was {self.correction_text(question)}"
            else:
                self.feedback = f"Wrong - correct answer was {self.correction_text(question)}"
                should_refresh_question = True

        self.progress_manager.record_answer(
            question.source_word,
            correct,
            self.score,
            self.streak,
            round_number=self.round_number,
            response_seconds=response_seconds,
            daily_mode=self.mode == "daily",
            daily_section=self.current_daily_section_key(),
            selected_answer=selected_answer,
            correct_answer=question.correct_answer,
            typed=typed or enemy.boss,
            mode=self.mode,
        )
        self.progress = self.progress_manager.progress
        self.activity_store.record_event(
            module="vocab",
            section="vocabulary",
            mode=self.mode,
            question_type=question.question_type,
            item_key=question.source_word,
            correct=correct,
            response_seconds=response_seconds,
            source="pygame",
            session_id=self.activity_session_id,
        )
        self.award_boss_keys()
        self.feedback_timer = 1500

        if self.round_answered >= ROUND_LENGTH and not any(enemy.boss for enemy in self.enemies):
            self.state = "round_summary"
            return

        if should_refresh_question:
            self.refresh_enemy_question(enemy)

        self.active_enemy = self.find_active_enemy()
        if self.state == "playing" and self.round_answered < ROUND_LENGTH and not self.active_enemy:
            self.spawn_enemy()
            self.spawn_timer = 650

    def award_boss_keys(self):
        while self.score >= self.next_boss_key_score:
            self.boss_keys += 1
            self.next_boss_key_score += BOSS_KEY_SCORE_INTERVAL
            self.feedback = f"Boss key earned. Press F whenever you want a recall challenge."

    def remove_enemy(self, enemy):
        if enemy in self.enemies:
            self.enemies.remove(enemy)
        if self.active_enemy is enemy:
            self.active_enemy = None

    def refresh_enemy_question(self, enemy):
        if enemy not in self.enemies:
            return
        enemy.question = self.question_factory.make_question(
            self.mode,
            self.progress,
            boss=enemy.boss,
            current_round=self.round_number,
            daily_section=self.current_daily_section_key(),
        )
        enemy.question_started_ms = pygame.time.get_ticks()
        self.boss_input = ""

    def update(self, dt):
        if self.feedback_timer > 0:
            self.feedback_timer -= dt
            if self.feedback_timer <= 0:
                self.feedback = ""

        if self.state != "playing":
            return

        self.spawn_timer -= dt
        if self.spawn_timer <= 0 and len(self.enemies) < MAX_ACTIVE_ENEMIES and self.round_answered < ROUND_LENGTH:
            self.spawn_enemy()
            self.spawn_timer = max(950, 2300 - self.round_number * 80)

        for enemy in list(self.enemies):
            enemy.update()
            if enemy.reached_base() and not enemy.breached:
                if enemy.boss:
                    self.remove_enemy(enemy)
                    self.feedback = "Boss withdrew. The endless run continues."
                    self.feedback_timer = 1300
                    continue
                self.player.take_damage(3 if enemy.boss else 1)
                enemy.pin_at_base()
                self.feedback = f"{enemy.enemy_type.title()} breached the nave - answer it to purge the threat!"
                self.feedback_timer = 1300

        self.active_enemy = self.find_active_enemy(keep_current=True)
        self.maybe_speak_active_word()

        if not self.player.alive:
            self.progress_manager.save()
            self.state = "game_over"

    def spawn_enemy(self):
        question = self.question_factory.make_question(
            self.mode,
            self.progress,
            boss=False,
            current_round=self.round_number,
            daily_section=self.current_daily_section_key(),
        )
        self.enemies.append(Enemy(question, self.round_number, boss=False))
        self.active_enemy = self.find_active_enemy(keep_current=True)
        self.maybe_speak_active_word()

    def summon_boss(self):
        if self.boss_keys <= 0:
            self.feedback = f"No boss key yet. Earn one every {BOSS_KEY_SCORE_INTERVAL} score."
            self.feedback_timer = 1300
            return
        if any(enemy.boss for enemy in self.enemies):
            self.feedback = "Boss already descending."
            self.feedback_timer = 1300
            return

        self.boss_keys -= 1
        question = self.question_factory.make_question(
            self.mode,
            self.progress,
            boss=True,
            current_round=self.round_number,
            daily_section="",
        )
        boss = Enemy(question, self.round_number, boss=True)
        self.enemies.append(boss)
        self.active_enemy = boss
        self.boss_input = ""
        self.feedback = "Boss recall challenge summoned."
        self.feedback_timer = 1300

    def current_daily_section_key(self):
        if self.mode == "unseen":
            return "new"
        if self.mode == "backlog":
            return "backlog"
        if self.mode != "daily":
            return ""
        return self.progress_manager.daily_status(len(self.vocab.entries))["current_section"]["key"]

    def normalize_answer(self, value):
        return " ".join(str(value).strip().lower().split())

    def correction_text(self, question):
        entry = self.vocab.get(question.source_word)
        if entry:
            if question.question_type in ("synonym", "antonym"):
                return f"{question.correct_answer} | {entry.word} - {entry.definition}"
            return f"{entry.word} - {entry.definition}"
        return question.correct_answer

    def find_active_enemy(self, keep_current: bool = False):
        if keep_current and self.active_enemy in self.enemies:
            return self.active_enemy
        if not self.enemies:
            return None
        bosses = [enemy for enemy in self.enemies if enemy.boss]
        if bosses:
            return max(bosses, key=lambda enemy: enemy.y)
        return max(self.enemies, key=lambda enemy: enemy.y)

    def maybe_speak_active_word(self):
        if not self.active_enemy or self.active_enemy.boss:
            return
        question = self.active_enemy.question
        if question.question_type != "definition":
            return
        key = (question.source_word, question.prompt, self.active_enemy.question_started_ms)
        if key == self.last_spoken_question_key:
            return
        self.last_spoken_question_key = key
        self.speech.speak_word(question.source_word)

    def next_round(self):
        self.round_number += 1
        self.round_answered = 0
        self.round_correct = 0
        self.round_correct_words = []
        self.round_missed_words = []
        self.summary_scroll = 0
        self.enemies = []
        self.active_enemy = None
        self.spawn_timer = 0
        self.boss_input = ""
        self.last_spoken_question_key = None
        self.state = "playing"

    def draw(self):
        if self.state == "menu":
            self.ui.menu(self.screen, self.menu_selected, self.menu_items)
        elif self.state == "playing":
            self.draw_game()
        elif self.state == "paused":
            self.draw_game()
            self.ui.overlay_center(self.screen, "PAUSED", ["Escape: return to battle", "Enter: abandon run to main menu"])
        elif self.state == "round_summary":
            self.draw_round_summary()
        elif self.state == "game_over":
            self.draw_game_over()
        elif self.state == "review":
            self.draw_review()
        elif self.state == "stats":
            self.ui.draw_stats_screen(
                self.screen,
                self.progress,
                self.vocab.entries,
                self.stats_scroll,
                self.progress_manager.daily_status(len(self.vocab.entries)),
            )
        pygame.display.flip()

    def draw_game(self):
        self.screen.fill(BG)
        self.ui.draw_arena(self.screen)
        self.ui.draw_hud(
            self.screen,
            self.score,
            self.player.health,
            self.round_number,
            self.streak,
            self.total_answered_this_run,
            self.total_correct_this_run,
            self.boss_keys,
        )
        self.ui.draw_base(self.screen)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.ui.small)
        if self.active_enemy:
            pygame.draw.line(
                self.screen,
                RED,
                (int(self.active_enemy.x), int(self.active_enemy.y + self.active_enemy.radius + 8)),
                (int(self.active_enemy.x), ARENA_BOTTOM - 70),
                2,
            )

        if self.active_enemy:
            self.ui.draw_question_panel(
                self.screen,
                self.active_enemy.question,
                feedback=self.feedback,
                boss_input=self.boss_input,
                boss=self.active_enemy.boss,
                boss_read_remaining=self.active_enemy.read_seconds_remaining() if self.active_enemy.boss else 0,
            )
        else:
            self.ui.draw_text(self.screen, "Awaiting hostile lexicon...", self.ui.font, WHITE, 260, HEIGHT - 130)

        mode_name = MODE_LABELS.get(self.mode, self.mode)
        self.ui.draw_text(self.screen, mode_name, self.ui.small, GREEN, WIDTH - 206, 48)
        if self.mode == "daily":
            daily = self.progress_manager.daily_status(len(self.vocab.entries))
            daily_minutes = round(daily.get("today_active_seconds", 0) / 60)
            daily_text = (
                f"Daily {daily['today_answered']}/{daily['daily_goal']}  "
                f"Time {daily_minutes}m  "
                f"{daily['current_section']['label']}  "
                f"Plan day {daily['day_index']}/{daily['target_days']}  "
                f"Streak {daily['streak_days']}"
            )
            self.ui.draw_text(self.screen, daily_text, self.ui.tiny, YELLOW, WIDTH - 450, 68)
        elif self.mode == "unseen":
            daily = self.progress_manager.daily_status(len(self.vocab.entries))
            unseen_text = (
                f"Unseen {daily['statuses']['new']}  Encountered {daily['seen_words']}/{daily['total_words']}  "
                f"Word reps {daily['activity_today_answered']}/{daily['personal_target']}"
            )
            self.ui.draw_text(self.screen, unseen_text, self.ui.tiny, YELLOW, WIDTH - 390, 68)
        elif self.mode == "backlog":
            daily = self.progress_manager.daily_status(len(self.vocab.entries))
            backlog_text = (
                f"Due {daily['due_today']}  Weak/leech {daily['weak_words']}  "
                f"Word reps {daily['activity_today_answered']}/{daily['personal_target']}"
            )
            self.ui.draw_text(self.screen, backlog_text, self.ui.tiny, YELLOW, WIDTH - 360, 68)

    def draw_round_summary(self):
        accuracy = 0 if self.round_answered == 0 else self.round_correct / self.round_answered * 100
        mastered = [
            word
            for word, stats in self.progress.get("per_word", {}).items()
            if self.progress_manager.word_status(stats) == "mastered"
        ]
        lines = [
            f"Score: {self.score}",
            f"Round accuracy: {accuracy:.0f}%",
            f"Missed this round: {', '.join(self.round_missed_words) if self.round_missed_words else 'None'}",
            f"Correct this round: {', '.join(self.round_correct_words[:8]) if self.round_correct_words else 'None'}",
            f"Words mastered: {len(mastered)}",
            f"Last answer: {self.feedback if self.feedback else 'Round complete'}",
            "",
            "Enter/click: next round   Escape: menu   Wheel/Up/Down: scroll notes",
        ]
        self.screen.fill(BG)
        self.ui.overlay_center(self.screen, f"ROUND {self.round_number} COMPLETE", lines)

        note_rows = []
        if self.round_missed_words:
            note_rows.append(("Missed word notes:", None))
            for word in self.round_missed_words:
                entry = self.vocab.get(word)
                if entry:
                    note_rows.append(("", f"{entry.word}: {entry.definition}"))

        if self.round_correct_words:
            note_rows.append(("Correct word notes:", None))
            for word in self.round_correct_words:
                entry = self.vocab.get(word)
                if entry:
                    note_rows.append(("", f"{entry.word}: {entry.definition}"))

        visible_rows = 7
        max_scroll = max(0, len(note_rows) - visible_rows)
        self.summary_scroll = max(0, min(self.summary_scroll, max_scroll))

        y = 438
        for title, text in note_rows[self.summary_scroll : self.summary_scroll + visible_rows]:
            if title:
                self.ui.draw_text(self.screen, title, self.ui.font, WHITE, 70, y)
                y += 32
            elif text:
                self.ui.draw_text(self.screen, text, self.ui.small, WHITE, 90, y, max_width=930)
                y += 30

        if max_scroll > 0:
            showing_to = min(len(note_rows), self.summary_scroll + visible_rows)
            self.ui.draw_text(
                self.screen,
                f"Notes {self.summary_scroll + 1}-{showing_to} of {len(note_rows)}",
                self.ui.small,
                WHITE,
                70,
                HEIGHT - 34,
            )

    def draw_game_over(self):
        accuracy = 0 if self.total_answered_this_run == 0 else self.total_correct_this_run / self.total_answered_this_run * 100
        lines = [
            f"Final score: {self.score}",
            f"Rounds survived: {self.round_number}",
            f"Run accuracy: {accuracy:.0f}%",
            f"Missed words added to review: {len(self.progress.get('missed_words', []))}",
            "",
            "Press Enter to return to the main menu.",
        ]
        self.screen.fill(BG)
        self.ui.overlay_center(self.screen, "THE IRON CATHEDRAL FALLS", lines)

    def draw_review(self):
        missed = self.sorted_review_words()
        entry = None
        word_stats = None
        if missed:
            self.review_index %= len(missed)
            entry = self.vocab.get(missed[self.review_index])
            if entry:
                word_stats = self.progress.get("per_word", {}).get(entry.word, {})
        self.ui.draw_review_screen(self.screen, entry, self.review_index, len(missed), self.confirm_clear, word_stats)

    def sorted_review_words(self):
        per_word = self.progress.get("per_word", {})
        words = set(self.progress.get("missed_words", []))
        for word, stats in per_word.items():
            if stats.get("missed_count", 0) > stats.get("correct_count", 0):
                words.add(word)

        return sorted(
            words,
            key=lambda word: (
                per_word.get(word, {}).get("missed_count", 0) <= per_word.get(word, {}).get("correct_count", 0),
                per_word.get(word, {}).get("mastery_score", 0),
                -per_word.get(word, {}).get("missed_count", 0),
                word.lower(),
            ),
        )

    def quit(self):
        self.progress_manager.save()
        pygame.quit()
        sys.exit()
