"""Build the complete vocabulary analogy candidate ledger and coverage report."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List


ROOT = Path(__file__).resolve().parent.parent
VOCAB_PATHS = (
    ROOT / "data" / "vocab.json",
    ROOT / "data" / "vocab_builder_entries.json",
)
VERIFIED_PAIRS_PATHS = (
    ROOT / "data" / "afoqt_vocab_verified_pairs.json",
    ROOT / "data" / "afoqt_vocab_verified_pairs_phase2.json",
)
ACTIVE_BANK_PATHS = (
    ROOT / "data" / "afoqt_verbal_analogies.json",
)
CANDIDATE_PATH = ROOT / "data" / "vocab_analogy_candidates.json"
REPORT_PATH = ROOT / "docs" / "VOCAB_ANALOGY_COVERAGE.md"
LETTERS = "ABCDE"
SAFE_TERM = re.compile(r"^[A-Za-z][A-Za-z-]*$")

RELATION_META = {
    "synonym": ("Synonym", "word -> same meaning", "bidirectional"),
    "antonym": ("Antonym", "word -> opposite meaning", "bidirectional"),
}


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_vocab() -> List[Dict]:
    vocab = []
    seen = set()
    for path in VOCAB_PATHS:
        if not path.exists():
            continue
        for entry in load_json(path):
            word = str(entry.get("word", "")).strip().lower()
            if not word or word in seen:
                raise ValueError(f"Blank or duplicate vocabulary word: {word or path}")
            vocab.append(entry)
            seen.add(word)
    return vocab


def normalized_terms(entry: Dict, relation_type: str) -> List[str]:
    key = "synonyms" if relation_type == "synonym" else "antonyms"
    word = str(entry.get("word", "")).strip().lower()
    return [
        str(term).strip().lower()
        for term in entry.get(key, [])
        if SAFE_TERM.fullmatch(str(term).strip()) and str(term).strip().lower() != word
    ]


def load_verified_pairs(vocab_by_word: Dict[str, Dict]) -> List[Dict]:
    pairs = [
        pair
        for path in VERIFIED_PAIRS_PATHS
        for pair in load_json(path)
    ]
    seen_words = set()
    for pair in pairs:
        word = str(pair.get("word", "")).strip().lower()
        partner = str(pair.get("partner", "")).strip().lower()
        relation_type = str(pair.get("relation_type", "")).strip().lower()
        if word in seen_words:
            raise ValueError(f"Duplicate verified vocabulary pair for {word}.")
        if word not in vocab_by_word:
            raise ValueError(f"Verified vocabulary word is missing from the deck: {word}.")
        if relation_type not in RELATION_META:
            raise ValueError(f"Unsupported verified vocabulary relation: {relation_type}.")
        if partner not in normalized_terms(vocab_by_word[word], relation_type):
            raise ValueError(f"Verified pair is not present in vocab metadata: {word} / {partner}.")
        pair.update({"word": word, "partner": partner, "relation_type": relation_type})
        seen_words.add(word)
    counts = Counter(pair["relation_type"] for pair in pairs)
    if len(pairs) != 400 or counts != Counter({"synonym": 200, "antonym": 200}):
        raise ValueError("The active expansions require 200 synonym and 200 antonym pairs.")
    return pairs


def verified_sources() -> List[tuple]:
    vocab = load_vocab()
    vocab_by_word = {entry["word"].strip().lower(): entry for entry in vocab}
    pairs = load_verified_pairs(vocab_by_word)
    sources = []
    for relation_type in RELATION_META:
        relation_pairs = [pair for pair in pairs if pair["relation_type"] == relation_type]
        for index in range(0, len(relation_pairs), 2):
            prompt_pair = relation_pairs[index]
            answer_pair = relation_pairs[index + 1]
            if relation_type == "synonym":
                explanation = (
                    f"{prompt_pair['word'].capitalize()} means {prompt_pair['partner']}; "
                    f"{answer_pair['word']} likewise means {answer_pair['partner']}."
                )
            else:
                explanation = (
                    f"{prompt_pair['word'].capitalize()} contrasts with {prompt_pair['partner']}; "
                    f"{answer_pair['word']} likewise contrasts with {answer_pair['partner']}."
                )
            difficulties = {
                vocab_by_word[prompt_pair["word"]].get("difficulty", "medium"),
                vocab_by_word[answer_pair["word"]].get("difficulty", "medium"),
            }
            difficulty = "advanced" if "hard" in difficulties else "standard"
            sources.append(
                (
                    prompt_pair["word"].upper(),
                    prompt_pair["partner"].upper(),
                    answer_pair["word"].upper(),
                    answer_pair["partner"].upper(),
                    relation_type,
                    explanation,
                    difficulty,
                )
            )
    return sources


def relation_pair_for_entry(entry: Dict, verified_by_word: Dict[str, Dict]):
    word = entry["word"].strip().lower()
    if word in verified_by_word:
        pair = verified_by_word[word]
        return pair["relation_type"], pair["partner"], "high"
    for relation_type in ("synonym", "antonym"):
        terms = normalized_terms(entry, relation_type)
        if terms:
            return relation_type, terms[0], "medium"
    return "", "", "low"


def pair_text(pair: Dict) -> str:
    return f"{pair['word'].upper()} is to {pair['partner'].upper()}"


def build_question_candidate(
    entry: Dict,
    pair: Dict,
    counterpart: Dict,
    distractors: List[Dict],
    index: int,
    confidence: str,
    verified: bool,
    vocab_by_word: Dict[str, Dict],
) -> Dict:
    correct_position = index % len(LETTERS)
    option_pairs = list(distractors[:4])
    option_pairs.insert(correct_position, counterpart)
    choices = {letter: pair_text(option) for letter, option in zip(LETTERS, option_pairs)}
    choice_relationships = {
        letter: option["relation_type"]
        for letter, option in zip(LETTERS, option_pairs)
    }
    relation_label, relation_template, relation_direction = RELATION_META[pair["relation_type"]]
    pair_terms = {
        "prompt": [pair["word"], pair["partner"]],
        "choices": {
            letter: [option["word"], option["partner"]]
            for letter, option in zip(LETTERS, option_pairs)
        },
    }
    tested_terms = pair_terms["prompt"] + pair_terms["choices"][LETTERS[correct_position]]
    covered_words = sorted({term for term in tested_terms if term in vocab_by_word})
    relationship_word = "means" if pair["relation_type"] == "synonym" else "contrasts with"
    explanation = (
        f"{pair['word'].capitalize()} {relationship_word} {pair['partner']}; "
        f"{counterpart['word']} follows the same relationship with {counterpart['partner']}."
    )
    return {
        "id": f"vocab-analogy-candidate-{index + 1:04d}",
        "target_word": entry["word"].strip().lower(),
        "prompt_pair": [pair["word"], pair["partner"]],
        "choices": choices,
        "correct_choice": LETTERS[correct_position],
        "explanation": explanation,
        "relation_type": pair["relation_type"],
        "relation_label": relation_label,
        "relation_template": relation_template,
        "relation_direction": relation_direction,
        "choice_relationships": choice_relationships,
        "pair_terms": pair_terms,
        "covered_vocab_words": covered_words,
        "vocab_credit_eligibility": covered_words,
        "source": "vocab_generated_candidate",
        "confidence": confidence,
        "audit_status": "verified" if verified else "candidate",
        "rejection_reason": "",
    }


def rejected_candidate(entry: Dict, index: int) -> Dict:
    word = entry["word"].strip().lower()
    return {
        "id": f"vocab-analogy-candidate-{index + 1:04d}",
        "target_word": word,
        "prompt_pair": [word],
        "choices": {},
        "correct_choice": "",
        "explanation": "No analogy was activated because this word lacks safe lexical relationship metadata.",
        "relation_type": "unresolved",
        "relation_label": "Unresolved",
        "relation_template": "",
        "relation_direction": "",
        "choice_relationships": {},
        "pair_terms": {"prompt": [word], "choices": {}},
        "covered_vocab_words": [],
        "vocab_credit_eligibility": [],
        "source": "vocab_generated_candidate",
        "confidence": "low",
        "audit_status": "rejected",
        "rejection_reason": "No single-word synonym, antonym, or manually curated relationship is available.",
    }


def build_candidates() -> List[Dict]:
    vocab = load_vocab()
    vocab_by_word = {entry["word"].strip().lower(): entry for entry in vocab}
    verified_pairs = load_verified_pairs(vocab_by_word)
    verified_by_word = {pair["word"]: pair for pair in verified_pairs}

    relation_pairs = {relation_type: [] for relation_type in RELATION_META}
    pair_by_word = {}
    for entry in vocab:
        relation_type, partner, confidence = relation_pair_for_entry(entry, verified_by_word)
        if not relation_type:
            continue
        pair = {
            "word": entry["word"].strip().lower(),
            "partner": partner,
            "relation_type": relation_type,
            "confidence": confidence,
        }
        pair_by_word[pair["word"]] = pair
        relation_pairs[relation_type].append(pair)

    verified_primary_words = set()
    for relation_type in RELATION_META:
        curated = [pair for pair in verified_pairs if pair["relation_type"] == relation_type]
        verified_primary_words.update(pair["word"] for pair in curated[::2])

    candidates = []
    for index, entry in enumerate(vocab):
        word = entry["word"].strip().lower()
        pair = pair_by_word.get(word)
        if not pair:
            candidates.append(rejected_candidate(entry, index))
            continue
        same_relation = relation_pairs[pair["relation_type"]]
        pair_index = next(i for i, item in enumerate(same_relation) if item["word"] == word)
        counterpart = same_relation[(pair_index + 1) % len(same_relation)]
        if word in verified_by_word:
            curated = [item for item in verified_pairs if item["relation_type"] == pair["relation_type"]]
            curated_index = next(i for i, item in enumerate(curated) if item["word"] == word)
            counterpart = {
                **curated[curated_index + 1 if curated_index % 2 == 0 else curated_index - 1],
                "confidence": "high",
            }
        opposite = "antonym" if pair["relation_type"] == "synonym" else "synonym"
        opposite_pairs = relation_pairs[opposite]
        distractors = [
            opposite_pairs[(index * 4 + offset) % len(opposite_pairs)]
            for offset in range(4)
        ]
        candidates.append(
            build_question_candidate(
                entry,
                pair,
                counterpart,
                distractors,
                index,
                pair["confidence"],
                word in verified_primary_words,
                vocab_by_word,
            )
        )
    if len(candidates) != len(vocab):
        raise ValueError("Every vocabulary entry must produce one candidate-ledger record.")
    return candidates


def active_coverage(vocab_by_word: Dict[str, Dict]):
    if not any(path.exists() for path in ACTIVE_BANK_PATHS):
        return set(), 0, {"synonym": set(), "antonym": set()}
    active = [
        question
        for path in ACTIVE_BANK_PATHS
        if path.exists()
        for question in load_json(path)
    ]
    covered = set()
    by_relation = {"synonym": set(), "antonym": set()}
    for question in active:
        pair_terms = question.get("pair_terms", {})
        terms = list(pair_terms.get("prompt", []))
        terms.extend(pair_terms.get("choices", {}).get(question.get("correct_choice", ""), []))
        deck_terms = {term for term in terms if term in vocab_by_word}
        covered.update(deck_terms)
        if question.get("relation_type") in by_relation:
            by_relation[question["relation_type"]].update(deck_terms)
    return covered, len(active), by_relation


def write_report(candidates: List[Dict]) -> Dict:
    vocab = load_vocab()
    vocab_by_word = {entry["word"].strip().lower(): entry for entry in vocab}
    candidate_covered = {
        word
        for candidate in candidates
        if candidate["audit_status"] != "rejected"
        for word in candidate["covered_vocab_words"]
    }
    verified_covered = {
        word
        for candidate in candidates
        if candidate["audit_status"] == "verified"
        for word in candidate["covered_vocab_words"]
    }
    candidate_by_relation = {
        relation_type: {
            word
            for candidate in candidates
            if candidate["audit_status"] != "rejected"
            and candidate["relation_type"] == relation_type
            for word in candidate["covered_vocab_words"]
        }
        for relation_type in RELATION_META
    }
    active_covered, active_count, active_by_relation = active_coverage(vocab_by_word)
    rejected = [candidate["target_word"] for candidate in candidates if candidate["audit_status"] == "rejected"]
    uncovered = sorted(set(vocab_by_word) - candidate_covered)
    status_counts = Counter(candidate["audit_status"] for candidate in candidates)
    relation_counts = Counter(
        candidate["relation_type"]
        for candidate in candidates
        if candidate["audit_status"] != "rejected"
    )
    report = f"""# Vocabulary Analogy Coverage

Generated from all committed vocabulary source files. Candidate generation never reads or writes `data/progress.json`.

## Totals

- Total vocabulary words: {len(vocab)}
- Candidate ledger records: {len(candidates)}
- Verified candidates promoted by the audited expansions: {status_counts.get('verified', 0)}
- Active analogy questions: {active_count}
- Active vocabulary coverage: {len(active_covered)}
- Candidate vocabulary coverage: {len(candidate_covered)}
- Verified candidate coverage: {len(verified_covered)}
- Uncovered words: {len(uncovered)}
- Rejected candidate records: {status_counts.get('rejected', 0)}

## Candidate Relationships

- Synonym candidates: {relation_counts.get('synonym', 0)}
- Antonym candidates: {relation_counts.get('antonym', 0)}
- Active synonym-pair deck coverage: {len(active_by_relation['synonym'])}
- Active antonym-pair deck coverage: {len(active_by_relation['antonym'])}
- Candidate synonym-pair deck coverage: {len(candidate_by_relation['synonym'])}
- Candidate antonym-pair deck coverage: {len(candidate_by_relation['antonym'])}

## Rejected Candidate Records

These words lack a safe single-word synonym or antonym in the current metadata and require manual curation:

{', '.join(sorted(rejected)) if rejected else 'None.'}

## Uncovered Words

Some rejected words are still covered as the partner in another candidate. These words have no candidate coverage at all:

{', '.join(uncovered) if uncovered else 'None.'}

## Next Curation Targets

1. Review medium-confidence synonym and antonym candidates in small batches.
2. The largest missing relationship family is manually curated non-lexical relations: degree, tool/user, creator/creation, container/content, part/whole, immature/mature, cause/effect, and category/member.
3. Promote only questions with one directional relationship and no competing distractor.
4. Prioritize uncovered words and the user's weak/due words without storing live progress in the repository.
"""
    REPORT_PATH.write_text(report, encoding="utf-8", newline="\n")
    return {
        "total_words": len(vocab),
        "candidate_records": len(candidates),
        "verified_candidates": status_counts.get("verified", 0),
        "active_questions": active_count,
        "active_coverage": len(active_covered),
        "candidate_coverage": len(candidate_covered),
        "verified_coverage": len(verified_covered),
        "active_synonym_coverage": len(active_by_relation["synonym"]),
        "active_antonym_coverage": len(active_by_relation["antonym"]),
        "candidate_synonym_coverage": len(candidate_by_relation["synonym"]),
        "candidate_antonym_coverage": len(candidate_by_relation["antonym"]),
        "uncovered": len(uncovered),
        "rejected": len(rejected),
    }


def main() -> None:
    candidates = build_candidates()
    with CANDIDATE_PATH.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(candidates, file, indent=2, ensure_ascii=False)
        file.write("\n")
    summary = write_report(candidates)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
