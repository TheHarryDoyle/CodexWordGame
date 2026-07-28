"""Build the audited, original AFOQT Verbal Analogies practice bank."""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

try:
    from scripts.build_vocab_analogy_candidates import verified_sources
except ModuleNotFoundError:
    from build_vocab_analogy_candidates import verified_sources


ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "data" / "afoqt_verbal_analogies.json"
LETTERS = "ABCDE"
SEED = 20260621

RELATION_META = {
    "synonym": ("Synonym", "word -> same meaning", "bidirectional"),
    "antonym": ("Antonym", "word -> opposite meaning", "bidirectional"),
    "degree": ("Degree or intensity", "weaker degree -> stronger degree", "left_to_right"),
    "young_to_adult": ("Immature to mature", "immature form -> mature form", "left_to_right"),
    "worker_workplace": ("Worker to workplace", "worker -> usual workplace", "left_to_right"),
    "tool_user": ("Tool to user", "tool -> person who uses it", "left_to_right"),
    "object_function": ("Object to function", "object -> what it does", "left_to_right"),
    "part_whole": ("Part to whole", "part -> whole containing it", "left_to_right"),
    "category_member": ("Category to member", "category -> example or member", "left_to_right"),
    "creator_product": ("Creator to creation", "creator -> thing created", "left_to_right"),
    "cause_effect": ("Cause or process to result", "cause or process -> result", "left_to_right"),
    "sequence": ("Sequence", "earlier step -> later step", "left_to_right"),
    "item_container": ("Contents to container", "contents -> container", "left_to_right"),
}


def vocab_entry(word, part_of_speech, definition, example_sentence, difficulty="medium", memory_hook=""):
    return {
        "word": word,
        "part_of_speech": part_of_speech,
        "definition": definition,
        "synonyms": [],
        "antonyms": [],
        "example_sentence": example_sentence,
        "difficulty": difficulty,
        "memory_hook": memory_hook,
        "source_tags": ["afoqt_analogy"],
    }


VOCAB_TERMS = {
    "ARDUOUS": vocab_entry("arduous", "adjective", "requiring great effort", "The arduous climb exhausted the patrol.", "hard"),
    "VIGILANT": vocab_entry("vigilant", "adjective", "watchful for possible danger", "The vigilant guard noticed the open hatch."),
    "OBSTINATE": vocab_entry("obstinate", "adjective", "stubbornly refusing to change", "The obstinate official rejected every compromise.", "hard"),
    "MITIGATE": vocab_entry("mitigate", "verb", "make less severe or harmful", "Extra shielding can mitigate the radiation risk.", "hard"),
    "TRANSIENT": vocab_entry("transient", "adjective", "lasting only a short time", "The signal loss was transient."),
    "GALE": vocab_entry("gale", "noun", "a very strong wind", "The gale forced the aircraft to divert."),
    "DRIZZLE": vocab_entry("drizzle", "noun", "very light rain", "A cold drizzle covered the runway."),
    "DOWNPOUR": vocab_entry("downpour", "noun", "a sudden heavy rainfall", "The downpour flooded the access road."),
    "FOAL": vocab_entry("foal", "noun", "a young horse", "The foal stayed close to its mother."),
    "FLEDGLING": vocab_entry("fledgling", "noun", "a young bird learning to fly", "The fledgling tested its wings."),
    "SAPLING": vocab_entry("sapling", "noun", "a young tree", "The sapling bent in the wind."),
    "CADET": vocab_entry("cadet", "noun", "a person training to become an officer", "The cadet practiced navigation procedures."),
    "ARTISAN": vocab_entry("artisan", "noun", "a skilled craft worker", "The artisan shaped the metal by hand."),
    "LARVA": vocab_entry("larva", "noun", "the immature form of an insect", "The larva later developed into an insect."),
    "TADPOLE": vocab_entry("tadpole", "noun", "the aquatic immature form of a frog", "The tadpole gradually developed legs."),
    "CURATOR": vocab_entry("curator", "noun", "a person who manages a museum collection", "The curator cataloged the new exhibit."),
    "HANGAR": vocab_entry("hangar", "noun", "a large building used to house aircraft", "The aircraft returned to the hangar."),
    "GAVEL": vocab_entry("gavel", "noun", "a small ceremonial hammer used by a presiding official", "The judge struck the gavel."),
    "CHISEL": vocab_entry("chisel", "noun", "a cutting or shaping tool with a sharp edge", "The sculptor guided the chisel carefully."),
    "BATON": vocab_entry("baton", "noun", "a thin stick used by a conductor to direct musicians", "The conductor raised the baton."),
    "TROWEL": vocab_entry("trowel", "noun", "a small hand tool for spreading or shaping mortar", "The mason spread mortar with a trowel."),
    "MASON": vocab_entry("mason", "noun", "a worker who builds with brick or stone", "The mason repaired the stone wall."),
    "SEXTANT": vocab_entry("sextant", "noun", "an instrument used to measure angles for navigation", "The navigator used a sextant to determine position.", "hard"),
    "LOOM": vocab_entry("loom", "noun", "a frame or machine used for weaving", "The weaver worked at the loom."),
    "WEAVER": vocab_entry("weaver", "noun", "a person who makes cloth by interlacing threads", "The weaver produced a patterned cloth."),
    "RUDDER": vocab_entry("rudder", "noun", "a movable surface used to steer a vessel or control aircraft yaw", "The pilot pressed the rudder pedal."),
    "YAW": vocab_entry("yaw", "noun", "rotation to the left or right around a vertical axis", "The rudder corrected the aircraft's yaw.", "hard"),
    "BAROMETER": vocab_entry("barometer", "noun", "an instrument that measures air pressure", "The barometer showed falling pressure."),
    "ALTIMETER": vocab_entry("altimeter", "noun", "an instrument that indicates altitude", "The pilot checked the altimeter."),
    "RIVET": vocab_entry("rivet", "noun", "a metal fastener joining two pieces", "A damaged rivet was replaced on the fuselage."),
    "FUSELAGE": vocab_entry("fuselage", "noun", "the main body of an aircraft", "The inspection found a crack in the fuselage."),
    "PISTON": vocab_entry("piston", "noun", "a moving engine part that fits inside a cylinder", "The piston moved inside the engine cylinder."),
    "PLATOON": vocab_entry("platoon", "noun", "a military unit smaller than a company", "The platoon assembled before dawn."),
    "STATUTE": vocab_entry("statute", "noun", "a law enacted by a legislature", "The new statute changed the reporting requirement."),
    "QUIVER": vocab_entry("quiver", "noun", "a container for carrying arrows", "The archer placed the arrow in a quiver."),
    "SILO": vocab_entry("silo", "noun", "a structure used to store bulk material such as grain", "The grain was stored in a silo."),
    "VIAL": vocab_entry("vial", "noun", "a small container for liquid or specimens", "The technician sealed the specimen in a vial."),
    "HOLD": vocab_entry("hold", "noun", "an enclosed storage area for cargo in a ship or aircraft", "The crew secured the crates in the cargo hold."),
    "CANTEEN": vocab_entry("canteen", "noun", "a portable container for drinking water", "The airman filled a canteen before the march."),
}


DECK_VOCAB_WORDS = set()
with (ROOT / "data" / "vocab.json").open("r", encoding="utf-8") as vocab_file:
    for deck_entry in json.load(vocab_file):
        deck_word = str(deck_entry.get("word", "")).strip()
        if not deck_word:
            continue
        DECK_VOCAB_WORDS.add(deck_word.lower())
        VOCAB_TERMS.setdefault(
            deck_word.upper(),
            {
                **deck_entry,
                "word": deck_word.lower(),
                "source_tags": sorted(set(deck_entry.get("source_tags", [])) | {"word_game_deck"}),
            },
        )


# Each tuple is:
# stem left, stem right, answer left, answer right, relationship,
# explanation, difficulty.
#
# The pairs are original practice material. They do not reproduce operational
# AFOQT questions or a commercial test-prep bank.
SOURCES = [
    ("LACONIC", "CONCISE", "PRUDENT", "JUDICIOUS", "synonym", "Laconic means concise; prudent likewise means judicious.", "advanced"),
    ("FURTIVE", "STEALTHY", "ARDUOUS", "DIFFICULT", "synonym", "Furtive means stealthy; arduous likewise means difficult.", "advanced"),
    ("NOVICE", "BEGINNER", "VIGILANT", "WATCHFUL", "synonym", "A novice is a beginner; someone vigilant is watchful.", "standard"),
    ("PLACID", "CALM", "FRUGAL", "THRIFTY", "synonym", "Placid means calm; frugal likewise means thrifty.", "standard"),
    ("CANDID", "FRANK", "OBSTINATE", "STUBBORN", "synonym", "Candid means frank; obstinate likewise means stubborn.", "advanced"),
    ("SCARCE", "ABUNDANT", "RIGID", "FLEXIBLE", "antonym", "Scarce is the opposite of abundant; rigid is the opposite of flexible.", "standard"),
    ("OPAQUE", "TRANSPARENT", "HOSTILE", "FRIENDLY", "antonym", "Opaque contrasts with transparent; hostile contrasts with friendly.", "standard"),
    ("MITIGATE", "AGGRAVATE", "CONCEAL", "REVEAL", "antonym", "To mitigate is to lessen, while to aggravate is to worsen; conceal and reveal are likewise opposites.", "advanced"),
    ("DILIGENT", "NEGLIGENT", "VOLUNTARY", "COMPULSORY", "antonym", "Diligent contrasts with negligent; voluntary contrasts with compulsory.", "advanced"),
    ("TRANSIENT", "PERMANENT", "ARTIFICIAL", "NATURAL", "antonym", "Transient is the opposite of permanent; artificial is the opposite of natural.", "standard"),
    ("WARM", "SCALDING", "ANNOYED", "ENRAGED", "degree", "Scalding is a much stronger degree of warm; enraged is a much stronger degree of annoyed.", "foundation"),
    ("BREEZE", "GALE", "DRIZZLE", "DOWNPOUR", "degree", "A gale is a much stronger wind than a breeze; a downpour is much heavier rain than a drizzle.", "foundation"),
    ("TROT", "GALLOP", "MURMUR", "SHOUT", "degree", "A gallop is faster and more intense than a trot; a shout is louder and more intense than a murmur.", "standard"),
    ("DISLIKE", "DETEST", "LIKE", "ADORE", "degree", "To detest is to dislike intensely; to adore is to like intensely.", "standard"),
    ("PUPPY", "DOG", "SAPLING", "TREE", "young_to_adult", "A puppy matures into a dog; a sapling matures into a tree.", "foundation"),
    ("FOAL", "HORSE", "FLEDGLING", "BIRD", "young_to_adult", "A foal is a young horse; a fledgling is a young bird.", "foundation"),
    ("CADET", "OFFICER", "APPRENTICE", "ARTISAN", "young_to_adult", "A cadet trains to become an officer; an apprentice trains to become an artisan.", "standard"),
    ("LARVA", "INSECT", "TADPOLE", "FROG", "young_to_adult", "A larva develops into an adult insect; a tadpole develops into a frog.", "foundation"),
    ("JUDGE", "COURTROOM", "SURGEON", "OPERATING ROOM", "worker_workplace", "A judge works in a courtroom; a surgeon works in an operating room.", "foundation"),
    ("DIPLOMAT", "EMBASSY", "CURATOR", "MUSEUM", "worker_workplace", "A diplomat works at an embassy; a curator works at a museum.", "standard"),
    ("ASTRONOMER", "OBSERVATORY", "CHEMIST", "LABORATORY", "worker_workplace", "An astronomer works in an observatory; a chemist works in a laboratory.", "foundation"),
    ("AIRCRAFT MECHANIC", "HANGAR", "LIBRARIAN", "LIBRARY", "worker_workplace", "An aircraft mechanic may work in a hangar; a librarian works in a library.", "foundation"),
    ("GAVEL", "JUDGE", "STETHOSCOPE", "PHYSICIAN", "tool_user", "A gavel is a tool used by a judge; a stethoscope is a tool used by a physician.", "foundation"),
    ("CHISEL", "SCULPTOR", "COMPASS", "NAVIGATOR", "tool_user", "A sculptor uses a chisel; a navigator uses a compass.", "standard"),
    ("BATON", "CONDUCTOR", "TROWEL", "MASON", "tool_user", "A conductor uses a baton; a mason uses a trowel.", "standard"),
    ("SEXTANT", "NAVIGATOR", "LOOM", "WEAVER", "tool_user", "A navigator uses a sextant; a weaver uses a loom.", "advanced"),
    ("THERMOSTAT", "REGULATE TEMPERATURE", "FILTER", "REMOVE IMPURITIES", "object_function", "A thermostat regulates temperature; a filter removes impurities.", "standard"),
    ("FUSE", "INTERRUPT CURRENT", "RUDDER", "CONTROL YAW", "object_function", "A fuse interrupts unsafe current; a rudder controls yaw.", "advanced"),
    ("BAROMETER", "MEASURE PRESSURE", "ALTIMETER", "MEASURE ALTITUDE", "object_function", "A barometer measures pressure; an altimeter measures altitude.", "standard"),
    ("INSULATOR", "RESIST HEAT FLOW", "BRACE", "PROVIDE SUPPORT", "object_function", "An insulator resists heat flow; a brace provides support.", "advanced"),
    ("STANZA", "POEM", "CHAPTER", "BOOK", "part_whole", "A stanza is a section of a poem; a chapter is a section of a book.", "foundation"),
    ("RIVET", "FUSELAGE", "PISTON", "ENGINE", "part_whole", "A rivet is a component of a fuselage; a piston is a component of an engine.", "standard"),
    ("PIXEL", "IMAGE", "CELL", "ORGANISM", "part_whole", "A pixel is a small component of an image; a cell is a small component of an organism.", "standard"),
    ("PLATOON", "COMPANY", "COUNTY", "STATE", "part_whole", "A platoon is a subdivision of a company; a county is a subdivision of a state.", "advanced"),
    ("METAL", "COPPER", "GEM", "SAPPHIRE", "category_member", "Copper is a type of metal; sapphire is a type of gem.", "foundation"),
    ("VERTEBRATE", "EAGLE", "VEHICLE", "GLIDER", "category_member", "An eagle is a vertebrate; a glider is a vehicle.", "standard"),
    ("EMOTION", "ELATION", "VIRTUE", "PATIENCE", "category_member", "Elation is an emotion; patience is a virtue.", "advanced"),
    ("DOCUMENT", "MANIFEST", "GENRE", "SATIRE", "category_member", "A manifest is a type of document; satire is a type of genre.", "advanced"),
    ("CARTOGRAPHER", "MAP", "ARCHITECT", "BLUEPRINT", "creator_product", "A cartographer creates a map; an architect creates a blueprint.", "standard"),
    ("COMPOSER", "SYMPHONY", "LEGISLATOR", "STATUTE", "creator_product", "A composer creates a symphony; a legislator creates a statute.", "advanced"),
    ("SCULPTOR", "STATUE", "NOVELIST", "MANUSCRIPT", "creator_product", "A sculptor creates a statue; a novelist creates a manuscript.", "standard"),
    ("FRICTION", "HEAT", "GRAVITY", "WEIGHT", "cause_effect", "Friction produces heat; gravity produces weight.", "standard"),
    ("NEGLIGENCE", "ACCIDENT", "PRACTICE", "PROFICIENCY", "cause_effect", "Negligence can lead to an accident; practice can lead to proficiency.", "standard"),
    ("EROSION", "CANYON", "COMPRESSION", "PRESSURE", "cause_effect", "Erosion can form a canyon; compression creates pressure.", "advanced"),
    ("DIAGNOSIS", "TREATMENT", "INSPECTION", "APPROVAL", "sequence", "Diagnosis normally precedes treatment; inspection normally precedes approval.", "standard"),
    ("TRAINING", "QUALIFICATION", "DRAFT", "REVISION", "sequence", "Training precedes qualification; a draft precedes revision.", "standard"),
    ("IGNITION", "LIFTOFF", "ALARM", "EVACUATION", "sequence", "Ignition precedes liftoff; an alarm precedes evacuation.", "advanced"),
    ("ARROW", "QUIVER", "GRAIN", "SILO", "item_container", "Arrows are kept in a quiver; grain is kept in a silo.", "foundation"),
    ("INK", "CARTRIDGE", "SPECIMEN", "VIAL", "item_container", "Ink is held in a cartridge; a specimen can be held in a vial.", "standard"),
    ("CARGO", "HOLD", "WATER", "CANTEEN", "item_container", "Cargo is carried in a hold; water is carried in a canteen.", "foundation"),
]


CONFUSABLE_RELATIONSHIPS = {
    "synonym": {"degree"},
    "degree": {"synonym", "young_to_adult", "sequence"},
    "young_to_adult": {"degree", "sequence", "cause_effect", "category_member"},
    "worker_workplace": {"item_container"},
    "object_function": {"cause_effect", "sequence"},
    "part_whole": {"category_member"},
    "category_member": {"part_whole", "young_to_adult"},
    "creator_product": {"cause_effect"},
    "cause_effect": {"sequence", "young_to_adult", "creator_product", "object_function"},
    "sequence": {"cause_effect", "degree", "young_to_adult", "object_function"},
    "item_container": {"worker_workplace"},
}


def pair_text(left: str, right: str) -> str:
    return f"{left} is to {right}"


def pair_vocab_terms(left: str, right: str) -> list[dict]:
    return [VOCAB_TERMS[word] for word in (left, right) if word in VOCAB_TERMS]


def build_bank() -> list[dict]:
    all_sources = SOURCES + verified_sources()
    position_rng = random.Random(SEED)
    correct_positions = list(range(len(LETTERS))) * (len(all_sources) // len(LETTERS))
    position_rng.shuffle(correct_positions)

    bank = []
    for index, source in enumerate(all_sources, start=1):
        left, right, answer_left, answer_right, relationship, explanation, difficulty = source
        excluded = {relationship, *CONFUSABLE_RELATIONSHIPS.get(relationship, set())}
        distractor_rng = random.Random(f"{SEED}:va-{index:03d}")
        candidates_by_relationship = {}
        for other in all_sources:
            pair = (other[2], other[3], other[4])
            if other[4] in excluded or (other[2], other[3]) == (answer_left, answer_right):
                continue
            candidates_by_relationship.setdefault(other[4], []).append(pair)
        candidate_relationships = list(candidates_by_relationship)
        distractor_rng.shuffle(candidate_relationships)
        distractors = []
        used_pairs = {(answer_left, answer_right)}
        for candidate_relationship in candidate_relationships:
            options = [
                pair
                for pair in candidates_by_relationship[candidate_relationship]
                if (pair[0], pair[1]) not in used_pairs
            ]
            if not options:
                continue
            selected = distractor_rng.choice(options)
            distractors.append(selected)
            used_pairs.add((selected[0], selected[1]))
            if len(distractors) == 4:
                break
        if len(distractors) != 4:
            raise ValueError(f"Could not build four distinct distractor relationships for source {index}.")
        correct_position = correct_positions[index - 1]
        option_pairs = list(distractors)
        option_pairs.insert(correct_position, (answer_left, answer_right, relationship))
        choices = {
            letter: pair_text(pair[0], pair[1])
            for letter, pair in zip(LETTERS, option_pairs)
        }
        choice_relationships = {
            letter: pair[2]
            for letter, pair in zip(LETTERS, option_pairs)
        }
        choice_relationship_labels = {
            letter: RELATION_META[pair[2]][0]
            for letter, pair in zip(LETTERS, option_pairs)
        }
        choice_vocab_terms = {
            letter: pair_vocab_terms(pair[0], pair[1])
            for letter, pair in zip(LETTERS, option_pairs)
        }
        pair_terms = {
            "prompt": [left.lower(), right.lower()],
            "choices": {
                letter: [pair[0].lower(), pair[1].lower()]
                for letter, pair in zip(LETTERS, option_pairs)
            },
        }
        tested_terms = pair_terms["prompt"] + pair_terms["choices"][LETTERS[correct_position]]
        vocab_credit_eligibility = sorted({term for term in tested_terms if term in DECK_VOCAB_WORDS})
        relation_label, relation_template, relation_direction = RELATION_META[relationship]
        confusion_diagnoses = {
            letter: (
                f"The stem asks for {relation_template}; this choice uses "
                f"{RELATION_META[pair[2]][1]}."
            )
            for letter, pair in zip(LETTERS, option_pairs)
            if letter != LETTERS[correct_position]
        }
        bank.append(
            {
                "id": f"afoqt-va-{index:03d}",
                "prompt": f"{pair_text(left, right)} as:",
                "choices": choices,
                "correct_choice": LETTERS[correct_position],
                "relationship": relationship,
                "relation_type": relationship,
                "relation_label": relation_label,
                "relation_template": relation_template,
                "relation_direction": relation_direction,
                "choice_relationships": choice_relationships,
                "choice_relationship_labels": choice_relationship_labels,
                "confusion_diagnoses": confusion_diagnoses,
                "pair_terms": pair_terms,
                "covered_vocab_words": vocab_credit_eligibility,
                "vocab_credit_eligibility": vocab_credit_eligibility,
                "vocab_terms": {
                    "prompt": pair_vocab_terms(left, right),
                    "choices": choice_vocab_terms,
                },
                "explanation": explanation,
                "difficulty": difficulty,
                "source_type": "original_curated" if index <= len(SOURCES) else "vocab_verified",
            }
        )
    audit_bank(bank)
    return bank


def audit_bank(bank: list[dict]) -> None:
    assert len(bank) == 250
    assert len({item["id"] for item in bank}) == len(bank)
    assert len({item["prompt"].casefold() for item in bank}) == len(bank)
    assert len({item["choices"][item["correct_choice"]].casefold() for item in bank}) == len(bank)
    assert Counter(item["correct_choice"] for item in bank) == Counter({letter: 50 for letter in LETTERS})
    for item in bank:
        assert set(item["choices"]) == set(LETTERS)
        assert len({choice.casefold() for choice in item["choices"].values()}) == len(LETTERS)
        assert item["correct_choice"] in LETTERS
        assert item["explanation"].strip()
        assert item["relation_type"] in RELATION_META
        assert item["relation_template"].strip()
        assert set(item["choice_relationships"]) == set(LETTERS)
        assert set(item["choice_relationship_labels"]) == set(LETTERS)
        assert set(item["confusion_diagnoses"]) == set(LETTERS) - {item["correct_choice"]}
        assert set(item["pair_terms"]["choices"]) == set(LETTERS)
        assert len(item["pair_terms"]["prompt"]) == 2
        assert item["choice_relationships"][item["correct_choice"]] == item["relation_type"]
        assert all(
            relation != item["relation_type"]
            for letter, relation in item["choice_relationships"].items()
            if letter != item["correct_choice"]
        )
        if item["source_type"] == "vocab_verified":
            assert len(item["vocab_credit_eligibility"]) >= 2
        assert item["covered_vocab_words"] == item["vocab_credit_eligibility"]


def main() -> None:
    bank = build_bank()
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(bank, file, indent=2, ensure_ascii=False)
        file.write("\n")

    relationships = Counter(item["relationship"] for item in bank)
    print(f"Wrote {len(bank)} audited questions to {OUTPUT_PATH}")
    print("Relationship coverage:", ", ".join(f"{key}={value}" for key, value in sorted(relationships.items())))


if __name__ == "__main__":
    main()
