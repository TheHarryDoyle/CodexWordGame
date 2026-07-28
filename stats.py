import json
import math
import os
from datetime import date, datetime, timedelta
from statistics import median
from typing import Dict

from settings import DAILY_PLAN_DAYS, DAILY_QUESTION_GOAL, DAILY_SECTION_PLAN, MASTERY_MAX, MASTERY_MIN, PROGRESS_FILE


def default_progress() -> Dict:
    return {
        "total_questions_answered": 0,
        "total_correct": 0,
        "total_wrong": 0,
        "best_score": 0,
        "best_streak": 0,
        "per_word": {},
        "missed_words": [],
        "custom_vocab": [],
        "vocab_credit_history": {},
        "daily_plan": {},
        "activity_history": {},
        "activity_tracking_started_at": "",
    }


class ProgressManager:
    def __init__(self, path: str = PROGRESS_FILE):
        self.path = path
        self.progress = default_progress()

    def load(self) -> Dict:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if not os.path.exists(self.path):
            self.ensure_daily_plan()
            self.ensure_activity_history()
            self.save()
            return self.progress
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            self.progress.update(loaded)
            self.ensure_daily_plan()
            self.ensure_activity_history()
            self.migrate_words()
        except (json.JSONDecodeError, OSError):
            self.progress = default_progress()
            self.ensure_daily_plan()
            self.ensure_activity_history()
            self.migrate_words()
            self.save()
        return self.progress

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.progress, f, indent=2)

    def add_custom_vocab(self, entry: Dict) -> bool:
        word = str(entry.get("word", "")).strip().lower()
        if not word:
            return False
        custom_vocab = self.progress.setdefault("custom_vocab", [])
        if any(str(item.get("word", "")).strip().lower() == word for item in custom_vocab):
            return False
        custom_vocab.append(entry)
        self.ensure_word(word)
        self.save()
        return True

    def ensure_word(self, word: str) -> Dict:
        per_word = self.progress.setdefault("per_word", {})
        if word not in per_word:
            per_word[word] = {
                "seen_count": 0,
                "correct_count": 0,
                "missed_count": 0,
                "mastery_score": 0,
                "last_seen": "",
                "last_seen_round": 0,
                "next_due_round": 1,
                "last_response_seconds": 0,
                "average_response_seconds": 0,
            }
        stats = per_word[word]
        defaults = {
            "last_correct": "",
            "last_wrong": "",
            "next_due": date.today().isoformat(),
            "interval_days": 0,
            "ease_factor": 2.3,
            "consecutive_correct": 0,
            "consecutive_wrong": 0,
            "lapse_count": 0,
            "typed_correct_count": 0,
            "typed_wrong_count": 0,
            "status": "new",
            "confused_with": {},
            "exam_exposure_count": 0,
            "exam_partial_correct_count": 0,
            "exam_full_correct_count": 0,
            "exam_full_wrong_count": 0,
            "exam_unknown_count": 0,
            "last_seen_context": "",
        }
        for key, value in defaults.items():
            stats.setdefault(key, value)
        stats["status"] = self.word_status(stats)
        return stats

    def apply_exam_vocab_credits(
        self,
        credits,
        source_module: str,
        source_section: str,
        question_id: str,
    ):
        """Apply conservative cross-module exposure and partial-credit signals."""
        if not credits:
            return []
        today = date.today().isoformat()
        history = self.progress.setdefault("vocab_credit_history", {})
        daily = history.setdefault(
            today,
            {
                "full_points": 0.0,
                "partial_points": 0.0,
                "partial_words": 0,
                "exposures": 0,
                "unknown_flags": 0,
                "by_source": {},
            },
        )
        daily.setdefault("full_points", 0.0)
        results = []
        for credit in credits:
            word = str(credit.get("word", "")).strip().lower()
            credit_type = str(credit.get("credit_type", "exposure_only"))
            if not word:
                continue
            stats = self.ensure_word(word)
            stats["exam_exposure_count"] = stats.get("exam_exposure_count", 0) + 1
            stats["last_seen_context"] = f"{source_module}:{source_section}:{question_id}"
            daily["exposures"] = daily.get("exposures", 0) + 1
            points = 0.0
            if credit_type == "partial_vocab_rep":
                points = 0.25
                stats["exam_partial_correct_count"] = stats.get("exam_partial_correct_count", 0) + 1
                stats["mastery_score"] = round(min(MASTERY_MAX, stats.get("mastery_score", 0) + points), 2)
                daily["partial_points"] = round(daily.get("partial_points", 0.0) + points, 2)
                daily["partial_words"] = daily.get("partial_words", 0) + 1
            elif credit_type == "full_vocab_rep":
                correct = bool(credit.get("correct"))
                points = 1.0 if correct else 0.0
                stats["seen_count"] = stats.get("seen_count", 0) + 1
                stats["last_seen"] = datetime.now().isoformat(timespec="seconds")
                if correct:
                    stats["correct_count"] = stats.get("correct_count", 0) + 1
                    stats["last_correct"] = stats["last_seen"]
                    stats["exam_full_correct_count"] = stats.get("exam_full_correct_count", 0) + 1
                    stats["consecutive_correct"] = stats.get("consecutive_correct", 0) + 1
                    stats["consecutive_wrong"] = 0
                    stats["mastery_score"] = min(MASTERY_MAX, stats.get("mastery_score", 0) + 1)
                    self.schedule_correct(stats)
                else:
                    stats["missed_count"] = stats.get("missed_count", 0) + 1
                    stats["last_wrong"] = stats["last_seen"]
                    stats["exam_full_wrong_count"] = stats.get("exam_full_wrong_count", 0) + 1
                    stats["consecutive_wrong"] = stats.get("consecutive_wrong", 0) + 1
                    stats["consecutive_correct"] = 0
                    if stats.get("correct_count", 0) > 0:
                        stats["lapse_count"] = stats.get("lapse_count", 0) + 1
                    stats["mastery_score"] = max(MASTERY_MIN, stats.get("mastery_score", 0) - 2)
                    self.schedule_wrong(stats)
                    if word not in self.progress.setdefault("missed_words", []):
                        self.progress["missed_words"].append(word)
                daily["full_points"] = round(daily.get("full_points", 0.0) + points, 2)
            source = daily.setdefault("by_source", {}).setdefault(
                source_module,
                {"full_points": 0.0, "partial_points": 0.0, "partial_words": 0, "exposures": 0},
            )
            source.setdefault("full_points", 0.0)
            source["exposures"] += 1
            if points:
                if credit_type == "full_vocab_rep":
                    source["full_points"] = round(source["full_points"] + points, 2)
                else:
                    source["partial_points"] = round(source["partial_points"] + points, 2)
                    source["partial_words"] += 1
            stats["status"] = self.word_status(stats)
            results.append(
                {
                    "word": word,
                    "credit_type": credit_type,
                    "points": points,
                    "impact_applied_to_progress_json": True,
                }
            )
        self.save()
        return results

    def flag_unknown_word(self, word: str, source: str) -> Dict:
        word = str(word).strip().lower()
        stats = self.ensure_word(word)
        stats["exam_unknown_count"] = stats.get("exam_unknown_count", 0) + 1
        stats["last_seen_context"] = source
        stats["mastery_score"] = min(0, stats.get("mastery_score", 0))
        self.schedule_wrong(stats)
        if word not in self.progress.setdefault("missed_words", []):
            self.progress["missed_words"].append(word)
        today = date.today().isoformat()
        daily = self.progress.setdefault("vocab_credit_history", {}).setdefault(
            today,
            {
                "full_points": 0.0,
                "partial_points": 0.0,
                "partial_words": 0,
                "exposures": 0,
                "unknown_flags": 0,
                "by_source": {},
            },
        )
        daily["unknown_flags"] = daily.get("unknown_flags", 0) + 1
        stats["status"] = self.word_status(stats)
        self.save()
        return stats

    def migrate_words(self) -> None:
        for word in list(self.progress.setdefault("per_word", {})):
            self.ensure_word(word)

    def record_answer(
        self,
        word: str,
        correct: bool,
        score: int,
        streak: int,
        round_number: int = 1,
        response_seconds: float = 0,
        daily_mode: bool = False,
        daily_section: str = "",
        selected_answer: str = "",
        correct_answer: str = "",
        typed: bool = False,
        mode: str = "",
    ) -> None:
        self.progress["total_questions_answered"] += 1
        word_stats = self.ensure_word(word)
        word_stats["seen_count"] += 1
        word_stats["last_seen"] = datetime.now().isoformat(timespec="seconds")
        word_stats["last_seen_round"] = round_number
        word_stats["last_response_seconds"] = round(response_seconds, 2)
        if response_seconds > 0:
            old_average = word_stats.get("average_response_seconds", 0)
            seen = word_stats["seen_count"]
            word_stats["average_response_seconds"] = round(
                ((old_average * (seen - 1)) + response_seconds) / seen,
                2,
            )

        if correct:
            self.progress["total_correct"] += 1
            word_stats["correct_count"] += 1
            word_stats["last_correct"] = word_stats["last_seen"]
            word_stats["consecutive_correct"] += 1
            word_stats["consecutive_wrong"] = 0
            word_stats["mastery_score"] = min(MASTERY_MAX, word_stats["mastery_score"] + 1)
            if typed:
                word_stats["typed_correct_count"] += 1
            self.schedule_correct(word_stats)
            word_stats["next_due_round"] = round_number + self.correct_interval(word_stats["mastery_score"])
        else:
            self.progress["total_wrong"] += 1
            word_stats["missed_count"] += 1
            word_stats["last_wrong"] = word_stats["last_seen"]
            word_stats["consecutive_wrong"] += 1
            word_stats["consecutive_correct"] = 0
            if word_stats["correct_count"] > 0:
                word_stats["lapse_count"] += 1
            if typed:
                word_stats["typed_wrong_count"] += 1
            word_stats["mastery_score"] = max(MASTERY_MIN, word_stats["mastery_score"] - 2)
            self.schedule_wrong(word_stats)
            word_stats["next_due_round"] = round_number + 1
            if selected_answer and selected_answer != correct_answer:
                confused = word_stats.setdefault("confused_with", {})
                confused[selected_answer] = confused.get(selected_answer, 0) + 1
            if word not in self.progress["missed_words"]:
                self.progress["missed_words"].append(word)

        word_stats["status"] = self.word_status(word_stats)

        self.progress["best_score"] = max(self.progress.get("best_score", 0), score)
        self.progress["best_streak"] = max(self.progress.get("best_streak", 0), streak)
        self.record_activity(correct, mode)
        if daily_mode:
            self.record_daily_answer(correct, daily_section, response_seconds=response_seconds)
        self.save()

    def ensure_activity_history(self) -> Dict:
        today = date.today().isoformat()
        history = self.progress.setdefault("activity_history", {})
        started_at = self.progress.get("activity_tracking_started_at", "")
        if not started_at:
            self.progress["activity_tracking_started_at"] = datetime.now().isoformat(timespec="seconds")
            plan = self.ensure_daily_plan()
            seeded_answered = plan.get("today_answered", 0) if plan.get("current_date") == today else 0
            seeded_correct = plan.get("today_correct", 0) if plan.get("current_date") == today else 0
            history[today] = {
                "answered": seeded_answered,
                "correct": seeded_correct,
                "wrong": max(0, seeded_answered - seeded_correct),
                "by_mode": {"daily": seeded_answered} if seeded_answered else {},
                "partial_tracking": True,
            }
        history.setdefault(
            today,
            {
                "answered": 0,
                "correct": 0,
                "wrong": 0,
                "by_mode": {},
                "partial_tracking": False,
            },
        )
        return history

    def record_activity(self, correct: bool, mode: str = "") -> None:
        today = date.today().isoformat()
        activity = self.ensure_activity_history()[today]
        activity["answered"] = activity.get("answered", 0) + 1
        result_key = "correct" if correct else "wrong"
        activity[result_key] = activity.get(result_key, 0) + 1
        mode_key = mode or "other"
        by_mode = activity.setdefault("by_mode", {})
        by_mode[mode_key] = by_mode.get(mode_key, 0) + 1

    def schedule_correct(self, stats: Dict) -> None:
        stats["ease_factor"] = round(min(3.0, stats.get("ease_factor", 2.3) + 0.06), 2)
        interval = self.srs_interval(stats["consecutive_correct"], stats.get("interval_days", 0), stats["ease_factor"])
        stats["interval_days"] = interval
        stats["next_due"] = (date.today() + timedelta(days=interval)).isoformat()

    def schedule_wrong(self, stats: Dict) -> None:
        stats["ease_factor"] = round(max(1.3, stats.get("ease_factor", 2.3) - 0.2), 2)
        stats["interval_days"] = 0
        stats["next_due"] = date.today().isoformat()

    def srs_interval(self, consecutive_correct: int, old_interval: int, ease_factor: float) -> int:
        if consecutive_correct <= 1:
            return 1
        if consecutive_correct == 2:
            return 2
        if consecutive_correct == 3:
            return 4
        if consecutive_correct == 4:
            return 7
        if consecutive_correct == 5:
            return 14
        return max(21, round(max(old_interval, 14) * ease_factor))

    def word_status(self, stats: Dict) -> str:
        seen = stats.get("seen_count", 0)
        mastery = stats.get("mastery_score", 0)
        correct = stats.get("correct_count", 0)
        missed = stats.get("missed_count", 0)
        typed_correct = stats.get("typed_correct_count", 0)
        if seen == 0 and stats.get("exam_unknown_count", 0) > 0:
            return "weak"
        if seen == 0:
            return "new"
        if stats.get("consecutive_wrong", 0) >= 3 or stats.get("lapse_count", 0) >= 3 or missed >= max(5, correct + 3):
            return "leech"
        partial_equivalent = stats.get("exam_partial_correct_count", 0) * 0.25
        if mastery <= 0 or missed > correct + partial_equivalent:
            return "weak"
        if self.is_due(stats):
            return "review"
        if mastery >= 8 and correct >= 4 and (typed_correct >= 1 or correct >= 6):
            return "mastered"
        return "learning"

    def is_due(self, stats: Dict) -> bool:
        due = stats.get("next_due", date.today().isoformat())
        return due <= date.today().isoformat()

    def ensure_daily_plan(self) -> Dict:
        today = date.today().isoformat()
        plan = self.progress.setdefault("daily_plan", {})
        if not plan:
            plan.update(
                {
                    "start_date": today,
                    "target_days": DAILY_PLAN_DAYS,
                    "daily_goal": DAILY_QUESTION_GOAL,
                    "current_date": today,
                    "today_answered": 0,
                    "today_correct": 0,
                    "completed_dates": [],
                    "streak_days": 0,
                    "last_completed_date": "",
                }
            )

        plan.setdefault("start_date", today)
        plan.setdefault("target_days", DAILY_PLAN_DAYS)
        plan.setdefault("daily_goal", DAILY_QUESTION_GOAL)
        plan.setdefault("current_date", today)
        plan.setdefault("today_answered", 0)
        plan.setdefault("today_correct", 0)
        plan.setdefault("completed_dates", [])
        plan.setdefault("streak_days", 0)
        plan.setdefault("last_completed_date", "")
        plan.setdefault("section_counts", self.empty_section_counts())
        plan.setdefault("daily_history", {})
        plan.setdefault("carryover_questions", 0)
        plan.setdefault("today_required_goal", 0)
        plan.setdefault("today_base_goal", plan.get("daily_goal", DAILY_QUESTION_GOAL))
        plan.setdefault("today_carryover_goal", plan.get("carryover_questions", 0))
        plan.setdefault("today_backlog_boost", 0)
        plan.setdefault("today_active_seconds", 0.0)
        plan.setdefault("today_response_seconds", 0.0)
        plan.setdefault("today_completed_at", "")
        plan.setdefault("today_completion_active_seconds", 0.0)
        plan.setdefault("today_completion_answered", 0)

        if plan["current_date"] != today:
            self.mark_daily_complete_if_ready(plan)
            self.archive_daily_history(plan)
            self.add_carryover_if_incomplete(plan)
            plan["current_date"] = today
            plan["today_answered"] = 0
            plan["today_correct"] = 0
            plan["section_counts"] = self.empty_section_counts()
            plan["today_required_goal"] = 0
            plan["today_base_goal"] = plan.get("daily_goal", DAILY_QUESTION_GOAL)
            plan["today_carryover_goal"] = plan.get("carryover_questions", 0)
            plan["today_backlog_boost"] = 0
            plan["today_active_seconds"] = 0.0
            plan["today_response_seconds"] = 0.0
            plan["today_completed_at"] = ""
            plan["today_completion_active_seconds"] = 0.0
            plan["today_completion_answered"] = 0
            plan["streak_days"] = self.calculate_daily_streak(plan["completed_dates"])
        return plan

    def empty_section_counts(self) -> Dict:
        return {
            key: {"answered": 0, "correct": 0, "target": target, "label": label}
            for key, label, target in DAILY_SECTION_PLAN
        }

    def record_daily_answer(self, correct: bool, section: str = "", response_seconds: float = 0) -> None:
        plan = self.ensure_daily_plan()
        required_goal = self.ensure_today_required_goal(plan)
        plan["today_answered"] += 1
        if correct:
            plan["today_correct"] += 1
        try:
            raw_seconds = max(0.0, float(response_seconds or 0))
        except (TypeError, ValueError):
            raw_seconds = 0.0
        active_seconds = raw_seconds if 0 < raw_seconds <= 300 else 0.0
        plan["today_response_seconds"] = round(plan.get("today_response_seconds", 0.0) + raw_seconds, 2)
        plan["today_active_seconds"] = round(plan.get("today_active_seconds", 0.0) + active_seconds, 2)
        base_goal = plan.get("today_base_goal", plan.get("daily_goal", DAILY_QUESTION_GOAL))
        if plan.get("today_answered", 0) > base_goal:
            plan["carryover_questions"] = max(0, plan.get("carryover_questions", 0) - 1)
        if section:
            sections = plan.setdefault("section_counts", self.empty_section_counts())
            section_stats = sections.setdefault(section, self.daily_section_defaults(section, plan))
            section_stats["answered"] += 1
            if correct:
                section_stats["correct"] += 1
        self.mark_daily_complete_if_ready(plan, required_goal)
        plan["streak_days"] = self.calculate_daily_streak(plan["completed_dates"])

    def archive_daily_history(self, plan: Dict) -> None:
        current_date = plan.get("current_date")
        if not current_date:
            return
        history = plan.setdefault("daily_history", {})
        required_goal = self.plan_required_goal(plan)
        history[current_date] = {
            "answered": plan.get("today_answered", 0),
            "correct": plan.get("today_correct", 0),
            "goal": required_goal,
            "base_goal": plan.get("today_base_goal", plan.get("daily_goal", DAILY_QUESTION_GOAL)),
            "carryover_goal": plan.get("today_carryover_goal", 0),
            "backlog_boost": plan.get("today_backlog_boost", 0),
            "active_seconds": round(plan.get("today_active_seconds", 0.0), 2),
            "response_seconds": round(plan.get("today_response_seconds", 0.0), 2),
            "completed_at": plan.get("today_completed_at", ""),
            "completion_active_seconds": round(plan.get("today_completion_active_seconds", 0.0), 2),
            "section_counts": plan.get("section_counts", self.empty_section_counts()),
            "completed": plan.get("today_answered", 0) >= required_goal,
        }

    def add_carryover_if_incomplete(self, plan: Dict) -> None:
        answered = plan.get("today_answered", 0)
        goal = self.plan_required_goal(plan)
        if answered <= 0 or answered >= goal:
            return
        remaining = goal - answered
        # Carry over missed work, but cap it so life events do not create an impossible debt.
        base_goal = plan.get("daily_goal", DAILY_QUESTION_GOAL)
        plan["carryover_questions"] = min(base_goal, plan.get("carryover_questions", 0) + remaining)

    def mark_daily_complete_if_ready(self, plan: Dict, required_goal: int = None) -> None:
        current_date = plan.get("current_date", date.today().isoformat())
        completed_dates = plan.setdefault("completed_dates", [])
        goal = required_goal if required_goal is not None else self.plan_required_goal(plan)
        if plan.get("today_answered", 0) >= goal:
            if current_date not in completed_dates:
                completed_dates.append(current_date)
                completed_dates.sort()
            plan["last_completed_date"] = current_date
            if not plan.get("today_completed_at"):
                plan["today_completed_at"] = datetime.now().isoformat(timespec="seconds")
                plan["today_completion_active_seconds"] = round(plan.get("today_active_seconds", 0.0), 2)
                plan["today_completion_answered"] = plan.get("today_answered", 0)

    def calculate_daily_streak(self, completed_dates) -> int:
        completed = set(completed_dates or [])
        cursor = date.today()
        if cursor.isoformat() not in completed:
            yesterday = cursor - timedelta(days=1)
            if yesterday.isoformat() in completed:
                cursor = yesterday
            else:
                return 0

        streak = 0
        while cursor.isoformat() in completed:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    def daily_status(self, total_words: int = 0) -> Dict:
        plan = self.ensure_daily_plan()
        today_answered = plan.get("today_answered", 0)
        today_correct = plan.get("today_correct", 0)
        base_daily_goal = plan.get("daily_goal", DAILY_QUESTION_GOAL)
        start = date.fromisoformat(plan.get("start_date", date.today().isoformat()))
        day_index = max(1, (date.today() - start).days + 1)
        target_days = plan.get("target_days", DAILY_PLAN_DAYS)
        counts = self.daily_word_counts(total_words)
        statuses = counts["statuses"]
        seen = counts["seen"]
        mastered = counts["mastered"]
        accuracy = 0 if today_answered == 0 else today_correct / today_answered * 100
        carryover = plan.get("carryover_questions", 0)
        recommended_goal = self.ensure_today_required_goal(plan, statuses)
        backlog_boost = plan.get("today_backlog_boost", self.backlog_boost(statuses))
        current_section = self.current_daily_section(plan)
        activity = self.activity_status(recommended_goal)
        credit_today = self.progress.get("vocab_credit_history", {}).get(date.today().isoformat(), {})
        full_points = round(float(credit_today.get("full_points", 0)), 2)
        partial_points = round(float(credit_today.get("partial_points", 0)), 2)
        cross_module_points = round(full_points + partial_points, 2)
        vocab_credit_today = round(activity.get("activity_today_answered", 0) + cross_module_points, 2)
        completed_recommended_today = today_answered >= recommended_goal
        today_active_seconds = round(plan.get("today_active_seconds", 0.0), 2)
        average_daily_response = 0 if today_answered == 0 else round(today_active_seconds / today_answered, 2)
        return {
            "day_index": min(day_index, target_days),
            "target_days": target_days,
            "days_remaining": max(0, target_days - day_index),
            "daily_goal": recommended_goal,
            "base_daily_goal": base_daily_goal,
            "recommended_goal": recommended_goal,
            "carryover_questions": carryover,
            "carryover_goal": plan.get("today_carryover_goal", 0),
            "backlog_boost": backlog_boost,
            "today_answered": today_answered,
            "today_correct": today_correct,
            "today_accuracy": round(accuracy),
            "completed_today": today_answered >= recommended_goal,
            "completed_recommended_today": completed_recommended_today,
            "completed_days": len(plan.get("completed_dates", [])),
            "streak_days": plan.get("streak_days", 0),
            "new_words_goal": max(1, -(-max(1, total_words) // target_days)),
            "current_section": current_section,
            "sections": plan.get("section_counts", self.empty_section_counts()),
            "statuses": statuses,
            "due_today": statuses.get("review", 0),
            "weak_words": statuses.get("weak", 0) + statuses.get("leech", 0),
            "seen_words": seen,
            "mastered_words": mastered,
            "total_words": total_words,
            "cross_module_vocab_points": cross_module_points,
            "cross_module_full_points": full_points,
            "cross_module_partial_points": partial_points,
            "vocab_credit_today": vocab_credit_today,
            "vocab_credit_goal": recommended_goal,
            "vocab_credit_exposures": int(credit_today.get("exposures", 0)),
            "vocab_unknown_flags_today": int(credit_today.get("unknown_flags", 0)),
            "today_active_seconds": today_active_seconds,
            "today_response_seconds": round(plan.get("today_response_seconds", 0.0), 2),
            "average_daily_response_seconds": average_daily_response,
            "today_completed_at": plan.get("today_completed_at", ""),
            "today_completion_active_seconds": round(plan.get("today_completion_active_seconds", 0.0), 2),
            "today_completion_answered": plan.get("today_completion_answered", 0),
            **activity,
        }

    def daily_word_counts(self, total_words: int = 0) -> Dict:
        per_word = self.progress.get("per_word", {})
        seen = sum(1 for stats in per_word.values() if stats.get("seen_count", 0) > 0)
        statuses = {key: 0 for key in ("new", "learning", "review", "weak", "mastered", "leech")}
        for stats in per_word.values():
            status = self.word_status(stats)
            stats["status"] = status
            statuses[status] = statuses.get(status, 0) + 1
        mastered = statuses.get("mastered", 0)
        statuses["new"] += max(0, total_words - len(per_word))
        return {"statuses": statuses, "seen": seen, "mastered": mastered}

    def ensure_today_required_goal(self, plan: Dict = None, statuses: Dict = None) -> int:
        plan = plan or self.ensure_daily_plan()
        if statuses is None:
            statuses = self.daily_word_counts(0)["statuses"]
        base_goal = int(plan.get("daily_goal", DAILY_QUESTION_GOAL) or DAILY_QUESTION_GOAL)
        answered = int(plan.get("today_answered", 0) or 0)
        existing_goal = int(plan.get("today_required_goal", 0) or 0)
        if existing_goal > 0 and answered > 0:
            return existing_goal
        carryover = int(plan.get("carryover_questions", 0) or 0)
        backlog_boost = self.backlog_boost(statuses)
        required_goal = base_goal + carryover + backlog_boost
        plan["today_required_goal"] = required_goal
        plan["today_base_goal"] = base_goal
        plan["today_carryover_goal"] = carryover
        plan["today_backlog_boost"] = backlog_boost
        return required_goal

    def plan_required_goal(self, plan: Dict) -> int:
        return int(plan.get("today_required_goal") or plan.get("daily_goal", DAILY_QUESTION_GOAL) or DAILY_QUESTION_GOAL)

    def daily_section_defaults(self, section: str, plan: Dict) -> Dict:
        if section == "adaptive":
            base_total = sum(target for _, _, target in DAILY_SECTION_PLAN)
            return {
                "answered": 0,
                "correct": 0,
                "target": max(0, self.plan_required_goal(plan) - base_total),
                "label": "Adaptive Review",
            }
        return {"answered": 0, "correct": 0, "target": 0, "label": section}

    def activity_status(self, recommended_goal: int) -> Dict:
        today = date.today().isoformat()
        history = self.ensure_activity_history()
        today_activity = history[today]
        completed_days = [
            (day, values)
            for day, values in sorted(history.items())
            if day < today and not values.get("partial_tracking", False)
        ][-7:]
        completed_totals = [values.get("answered", 0) for _, values in completed_days]
        if len(completed_totals) >= 3:
            empirical_target = median(completed_totals)
            target_source = f"{len(completed_totals)}-day median"
        else:
            empirical_target = recommended_goal + 30
            target_source = "provisional: recommendation plus one 30-question block"
        personal_target = max(30, math.ceil(max(recommended_goal, empirical_target) / 30) * 30)
        answered = today_activity.get("answered", 0)
        correct = today_activity.get("correct", 0)
        recent_days = [
            {
                "date": day,
                "answered": values.get("answered", 0),
                "correct": values.get("correct", 0),
                "wrong": values.get("wrong", 0),
                "by_mode": values.get("by_mode", {}),
                "partial_tracking": values.get("partial_tracking", False),
            }
            for day, values in sorted(history.items())[-7:]
        ]
        return {
            "activity_today_answered": answered,
            "activity_today_correct": correct,
            "activity_today_wrong": today_activity.get("wrong", 0),
            "activity_today_accuracy": 0 if answered == 0 else round(correct / answered * 100),
            "activity_today_by_mode": today_activity.get("by_mode", {}),
            "personal_target": personal_target,
            "personal_target_source": target_source,
            "personal_target_complete": answered >= personal_target,
            "activity_tracked_full_days": len(completed_totals),
            "activity_recent_average": 0 if not completed_totals else round(sum(completed_totals) / len(completed_totals)),
            "activity_recent_days": recent_days,
        }

    def backlog_boost(self, statuses: Dict) -> int:
        due = statuses.get("review", 0)
        weak = statuses.get("weak", 0) + statuses.get("leech", 0)
        boost = 0
        if due > 150:
            boost += min(40, (due - 150) // 5)
        if weak > 100:
            boost += min(40, (weak - 100) // 5)
        return min(80, boost)

    def current_daily_section(self, plan: Dict) -> Dict:
        sections = plan.get("section_counts", self.empty_section_counts())
        for key, label, target in DAILY_SECTION_PLAN:
            answered = sections.get(key, {}).get("answered", 0)
            if answered < target:
                return {"key": key, "label": label, "target": target, "answered": answered}
        base_total = sum(target for _, _, target in DAILY_SECTION_PLAN)
        required_goal = self.plan_required_goal(plan)
        today_answered = int(plan.get("today_answered", 0) or 0)
        if today_answered < required_goal:
            adaptive_target = max(0, required_goal - base_total)
            adaptive_answered = max(0, today_answered - base_total)
            return {
                "key": "adaptive",
                "label": "Adaptive Review",
                "target": adaptive_target,
                "answered": min(adaptive_answered, adaptive_target),
            }
        return {"key": "extra", "label": "Extra Practice", "target": 0, "answered": 0}

    def correct_interval(self, mastery_score: int) -> int:
        if mastery_score <= 1:
            return 1
        if mastery_score <= 3:
            return 2
        if mastery_score <= 5:
            return 4
        if mastery_score <= 7:
            return 8
        return 13

    def clear_missed_words(self) -> None:
        self.progress["missed_words"] = []
        self.save()

    def accuracy(self) -> float:
        total = self.progress.get("total_questions_answered", 0)
        if total == 0:
            return 0.0
        return self.progress.get("total_correct", 0) / total * 100.0
