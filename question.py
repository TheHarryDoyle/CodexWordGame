import random
from dataclasses import dataclass
from typing import List, Optional

from settings import DAILY_QUESTION_TYPES
from vocab import VocabBank, VocabEntry


@dataclass
class Question:
    prompt: str
    question_type: str
    correct_answer: str
    choices: List[str]
    source_word: str
    typing_answer: Optional[str] = None


def _short(text: str, limit: int = 82) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


PRECISION_GROUPS = [
    ["ingenious", "ingenuous", "disingenuous", "ingenuity"],
    ["discrete", "discreet", "elicit", "illicit", "eminent", "imminent", "immanent"],
    ["complementary", "complimentary", "allude", "elude", "infer", "imply", "precede", "proceed"],
    ["adverse", "averse", "affection", "affectation", "ascent", "assent"],
    ["credible", "credulous", "credulity", "credibility", "incredulous"],
    ["proscribe", "prescribe", "proscription", "prescription"],
    ["precede", "proceed", "succeeding", "precedent", "unprecedented"],
    ["stationary", "stationery", "static", "stasis"],
    ["persecute", "prosecute", "execute", "exculpate"],
    ["flaunt", "flout", "flagrant", "florid"],
    ["allusion", "illusion", "delusion", "disillusion"],
    ["ingenious", "ingenuous", "ingenuity", "genuine"],
    ["obdurate", "obstinate", "adamant", "intransigent", "recalcitrant", "refractory", "contumacious"],
    ["harangue", "diatribe", "tirade", "invective", "polemic"],
    ["vituperate", "castigate", "berate", "denounce", "upbraid", "fulminate"],
    ["mollify", "placate", "appease", "assuage", "propitiate", "palliate"],
    ["banal", "trite", "hackneyed", "prosaic", "pedestrian", "mundane", "quotidian"],
    ["garrulous", "loquacious", "voluble", "verbose"],
    ["laconic", "terse", "pith", "precis", "gist"],
    ["craven", "timorous", "pusillanimous", "diffidence", "skittish"],
    ["irascible", "fractious", "petulant", "churlish", "surly", "querulous", "pugnacious"],
    ["pernicious", "deleterious", "insidious", "noxious", "noisome", "adverse", "pathogenic"],
    ["opaque", "nebulous", "recondite", "arcane", "esoteric", "occult"],
    ["lucid", "pellucid", "explicit", "unequivocal", "intelligible", "perspicacious"],
    ["capricious", "mercurial", "erratic", "volatile", "inconstant", "vacillate"],
    ["nascent", "incipient", "inchoate", "rudimentary", "burgeon"],
    ["archaic", "obsolete", "bygone", "erstwhile", "vintage"],
    ["abstemious", "temperance", "ascetic", "asceticism", "spartan"],
    ["libertine", "hedonist", "profligate", "dissolute", "sybarite"],
    ["munificent", "magnanimous", "largesse", "altruism", "philanthropy", "beneficent"],
    ["stingy", "miserly", "parsimonious", "frugal", "abstemious"],
    ["calumny", "aspersions", "defamatory", "denigrate", "disparage", "discredit"],
    ["refute", "repudiate", "disavow", "abjure", "recant", "gainsay"],
    ["corroborate", "substantiate", "document", "attest", "verify"],
    ["proscribe", "sanction", "condone", "countenance", "brook", "concede"],
    ["impede", "stymie", "forestall", "preempt", "obviate", "occlude"],
    ["ameliorate", "alleviate", "mitigate", "palliate", "exacerbate"],
    ["copious", "profuse", "lavish", "surfeit", "replete", "inordinate"],
    ["paucity", "scant", "dearth", "scarcity", "meager"],
    ["languid", "torpor", "indolence", "lull", "enervate", "feckless"],
    ["sagacious", "judicious", "prudent", "discerning", "perspicacious", "astute"],
    ["credulous", "naive", "ingenuous", "jejune", "artless"],
    ["orthodox", "heterodox", "canonical", "dogma", "doctrinaire"],
    ["partisan", "partial", "biased", "subjective", "objective", "impartial"],
    ["faction", "coterie", "clique", "coalition", "solidarity"],
    ["rancor", "acrimony", "antipathy", "animosity", "resentment"],
    ["morose", "maudlin", "lacrimose", "lugubrious", "doleful"],
    ["gambol", "cavort", "frolic", "sportive", "jocular"],
    ["peddle", "disseminate", "propagate", "promulgate", "circulate"],
    ["dilettante", "layperson", "novice", "neophyte", "tyro"],
    ["gauche", "boorish", "churlish", "uncouth", "tactless"],
    ["ostensible", "ostensive", "ostentatious", "obsequious", "officious"],
    ["dissemble", "prevaricate", "equivocate", "mendacious", "duplicitous"],
    ["equivocal", "ambiguous", "nebulous", "vague", "opaque"],
    ["quell", "suppress", "subdue", "pacify", "mollify"],
    ["quibble", "cavil", "nitpick", "gainsay", "dispute"],
    ["reap", "garner", "accrue", "redound", "derive"],
    ["infer", "surmise", "deduce", "construe", "ascertain"],
    ["rootless", "itinerant", "peripatetic", "peregrinate", "nomadic"],
]


class QuestionFactory:
    def __init__(self, vocab_bank: VocabBank):
        self.vocab_bank = vocab_bank

    def make_question(
        self,
        mode: str,
        progress: Optional[dict] = None,
        boss: bool = False,
        current_round: int = 1,
        daily_section: str = "",
    ) -> Question:
        if boss:
            mode = random.choice(["reverse", "sentence"])
        if mode == "daily":
            if daily_section == "new":
                mode = random.choice(["definition", "definition", "reverse"])
            elif daily_section == "review":
                mode = random.choice(["definition", "reverse", "sentence"])
            elif daily_section == "weak":
                mode = random.choice(["definition", "reverse", "synonym", "antonym"])
            elif daily_section == "exam":
                mode = random.choice(["definition", "reverse", "synonym", "antonym", "sentence"])
            elif daily_section == "reinforce":
                mode = random.choice(["definition", "reverse", "sentence", "synonym", "antonym"])
            elif daily_section == "adaptive":
                mode = random.choice(["definition", "reverse", "sentence", "synonym", "antonym"])
            else:
                daily_section = ""
                mode = random.choice(DAILY_QUESTION_TYPES)
        if mode == "unseen":
            daily_section = "new"
            mode = "definition"
        if mode == "backlog":
            daily_section = "backlog"
            mode = self._backlog_question_mode(progress)
        if mode == "precision":
            return self._precision(progress)
        if mode == "mixed":
            mode = random.choice(["definition", "reverse", "synonym", "antonym", "sentence"])

        require = mode if mode in ("synonym", "antonym") else None
        entry = self.vocab_bank.random_entry(
            progress,
            require=require,
            current_round=current_round,
            daily_section=daily_section,
        )

        if mode == "definition":
            return self._definition(entry)
        if mode == "reverse":
            return self._reverse(entry, boss=boss)
        if mode == "synonym":
            return self._synonym(entry)
        if mode == "antonym":
            return self._antonym(entry)
        if mode == "sentence":
            return self._sentence(entry, boss=boss)

        return self._definition(entry)

    def _precision(self, progress: Optional[dict] = None) -> Question:
        grouped_entries = self._available_precision_groups()
        if not grouped_entries:
            entry = self.vocab_bank.random_entry(progress)
            return self._reverse(entry)

        weighted_options = []
        weights = []
        per_word = (progress or {}).get("per_word", {})
        for group in grouped_entries:
            for entry in group:
                stats = per_word.get(entry.word, {})
                mastery = stats.get("mastery_score", 0)
                missed = stats.get("missed_count", 0)
                if not stats:
                    weight = 8
                elif mastery <= 0:
                    weight = 16 + missed * 3
                else:
                    weight = max(1, 9 - mastery) + missed * 2
                weighted_options.append((entry, group))
                weights.append(weight)

        entry, group = random.choices(weighted_options, weights=weights, k=1)[0]
        group_distractors = [other.word for other in group if other.word.lower() != entry.word.lower()]
        random.shuffle(group_distractors)
        if len(group_distractors) < 3:
            group_distractors.extend(other.word for other in self.vocab_bank.random_other_entries(entry, 12))
        blanked = entry.example_sentence.replace(entry.word, "____")
        blanked = blanked.replace(entry.word.capitalize(), "____")
        prompt = f"Precision: which deck word is defined as {_short(entry.definition, 70)}?"
        if "____" in blanked:
            prompt = f"{prompt} Example: {_short(blanked, 92)}"
        return Question(
            prompt=prompt,
            question_type="precision",
            correct_answer=entry.word,
            choices=self._choices(entry.word, group_distractors),
            source_word=entry.word,
        )

    def _available_precision_groups(self) -> List[List[VocabEntry]]:
        groups = []
        for words in PRECISION_GROUPS:
            entries = []
            seen = set()
            for word in words:
                entry = self.vocab_bank.get(word)
                if entry and entry.word.lower() not in seen:
                    entries.append(entry)
                    seen.add(entry.word.lower())
            if len(entries) >= 4:
                groups.append(entries)
        return groups

    def _backlog_question_mode(self, progress: Optional[dict]) -> str:
        modes = ["definition", "definition", "reverse", "sentence"]
        if not progress:
            return random.choice(modes)
        per_word = progress.get("per_word", {})
        backlog_entries = self.vocab_bank.section_candidates(self.vocab_bank.entries, per_word, "backlog")
        if any(entry.synonyms for entry in backlog_entries):
            modes.append("synonym")
        if any(entry.antonyms for entry in backlog_entries):
            modes.append("antonym")
        return random.choice(modes)

    def _choices(self, correct: str, distractors: List[str]) -> List[str]:
        seen = {correct.strip().lower()}
        choices = [correct]
        for item in distractors:
            clean = item.strip()
            if clean and clean.lower() not in seen:
                choices.append(clean)
                seen.add(clean.lower())
            if len(choices) == 4:
                break
        random.shuffle(choices)
        return choices

    def _definition(self, entry: VocabEntry) -> Question:
        distractors = [other.definition for other in self.vocab_bank.random_other_entries(entry, 12)]
        return Question(
            prompt=f"What does '{entry.word}' mean?",
            question_type="definition",
            correct_answer=entry.definition,
            choices=self._choices(entry.definition, distractors),
            source_word=entry.word,
        )

    def _reverse(self, entry: VocabEntry, boss: bool = False) -> Question:
        distractors = [other.word for other in self.vocab_bank.random_other_entries(entry, 12)]
        prompt = f"Which word means: {entry.definition}"
        return Question(
            prompt=prompt,
            question_type="reverse",
            correct_answer=entry.word,
            choices=self._choices(entry.word, distractors),
            source_word=entry.word,
            typing_answer=entry.word if boss else None,
        )

    def _synonym(self, entry: VocabEntry) -> Question:
        correct = random.choice(entry.synonyms)
        distractors = []
        for other in self.vocab_bank.random_other_entries(entry, 20):
            distractors.extend(other.synonyms[:1] or [other.word])
        return Question(
            prompt=f"Closest synonym for '{entry.word}'?",
            question_type="synonym",
            correct_answer=correct,
            choices=self._choices(correct, distractors),
            source_word=entry.word,
        )

    def _antonym(self, entry: VocabEntry) -> Question:
        correct = random.choice(entry.antonyms)
        distractors = []
        for other in self.vocab_bank.random_other_entries(entry, 20):
            distractors.extend(other.antonyms[:1] or [other.word])
        return Question(
            prompt=f"Closest antonym for '{entry.word}'?",
            question_type="antonym",
            correct_answer=correct,
            choices=self._choices(correct, distractors),
            source_word=entry.word,
        )

    def _sentence(self, entry: VocabEntry, boss: bool = False) -> Question:
        sentence = entry.example_sentence
        blanked = sentence.replace(entry.word, "____")
        blanked = blanked.replace(entry.word.capitalize(), "____")
        distractors = [other.word for other in self.vocab_bank.random_other_entries(entry, 12)]
        return Question(
            prompt=f"Complete: {blanked}",
            question_type="sentence",
            correct_answer=entry.word,
            choices=self._choices(entry.word, distractors),
            source_word=entry.word,
            typing_answer=entry.word if boss else None,
        )
