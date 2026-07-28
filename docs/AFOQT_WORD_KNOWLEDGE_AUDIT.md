# AFOQT Word Knowledge Audit

## Public Bank

Word Knowledge generates one original five-choice meaning question for each included vocabulary entry. The public deck contains 2,195 unique words.

Validation requires:

- one question per loaded word
- balanced A-E answer positions
- no answer key in the question-list payload
- distinct definitions for all choices
- no direct synonym or antonym conflict among distractors
- feedback linked to the included vocabulary entry

## Study Modes

- Study
- Unseen
- Target weak or due words
- Timed section

Source-locked samples are not included in the public snapshot.

## Persistence

Attempts are recorded in the shared activity store. Correct answers may grant conservative vocabulary credit; misses record exposure without silently increasing mastery. Tests redirect persistence to temporary files.
