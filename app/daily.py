"""The word of the day's pool: words and phrases people use in daily
communication (at work, in shops, on the phone, with friends), not rare or
specialist words and not ones every learner already knows.

daily_kind() sorts an entry of data/words.json into one of three kinds, or
none: a phrasal verb, a phrase or idiom, or a single word. The day rotates
through the kinds (kind_for_day). db.sync_words stores the kind in
words.daily, and tools/build_site.py in the site index ("y"), so the app and
the website pick from the same pool.

The rules came out of a three-way review (an ESL teacher, a corpus linguist,
a demanding daily user), each rating random samples (2026-11-27):
- Phrases are judged by level (build_dataset.rank_zipf: the phrase's own
  frequency), never by `zipf`, which wordfreq inflates for phrases made of
  common words ("get at" 6.1).
- Level 5 phrases only when also tagged as conversation (rain check, off the
  cuff, not raining cats and dogs); no level 5 phrasal verbs; level 1
  phrasal verbs (go back, put on) only from KEEP_COMMON.
- Single words: verbs, adjectives and adverbs from the everyday domains;
  nouns only from feelings, meetings and phone calls (deadline, meltdown,
  not bread, kidney or potassium). Hyphenated entries only from idioms or a
  conversation domain (shut-eye, not pro-choice).
- Never: specialist, religious or literary domains, British or formal-only
  usage, technical/literary/archaic/academic register, a dated or rare first
  sense, inflected forms, whole sentences, rude entries, seeds/wotd_skip.txt.
"""
from __future__ import annotations

import re
from pathlib import Path

SKIP_FILE = Path(__file__).resolve().parent.parent / "seeds" / "wotd_skip.txt"

KINDS = ("phrasal_verb", "phrase", "word")   # the order the days rotate through

EXCLUDED_DOMAINS = {"reference", "bible", "bible_vocab", "bible_names", "advanced", "literary", "academic",
                    "theology", "philosophy", "logic", "mathematics", "statistics", "orthodox_mysticism",
                    "liturgical_theology", "christian_anthropology"}
EVERYDAY = {"basics", "small_talk", "feelings", "dining", "food", "shopping", "getting_around", "home_health",
            "phone_calls", "meetings", "outdoors", "sports_culture"}
PHRASE_SOURCES = {"idioms", "common_phrases", "small_talk", "feelings", "meetings", "phone_calls"}
CONVERSATION = {"small_talk", "feelings", "meetings", "phone_calls", "shopping", "dining", "getting_around"}
# Nouns only from these: small_talk also holds news words (battalion, ballot),
# and the errand domains concrete nouns every learner knows (taxi, lid).
NOUN_SOURCES = {"feelings", "meetings", "phone_calls"}
BAD_REGISTER = {"technical", "literary", "archaic", "academic"}
# The most common phrasal verbs (level 1) that learners still get wrong.
KEEP_COMMON = {"figure out", "pick up", "end up", "reach out", "work out", "show up", "point out", "run into",
               "put off", "come up with", "deal with", "follow up", "get rid of", "run out", "stand out",
               "get over", "find out", "turn out", "come across", "look forward to", "catch up", "give up"}
# Words in the connotation note that mark an entry as crude, unless negated
# ("not offensive"). Not "rude": useful phrases are often noted as able to sound
# rude (hurry up, hang up).
_RUDE = re.compile(r"(?<!not )(?<!n't )(?<!never )\b(vulgar|offensive|swear\w*|sexual\w*|slur\w*|obscene|crude)\b")


def skip_words(path: Path = SKIP_FILE) -> set[str]:
    """Headwords never to show as the word of the day, one per line (# comments)."""
    if not path.exists():
        return set()
    lines = (line.split("#", 1)[0].strip().lower() for line in path.read_text(encoding="utf-8").splitlines())
    return {line for line in lines if line}


def _first_sense(w: dict) -> tuple[str, str]:
    """The first meaning's part of speech and its first sense's label."""
    meanings = w.get("meanings") or []
    if not meanings:
        return "", ""
    senses = meanings[0].get("senses") or []
    return meanings[0].get("pos") or "", (senses[0].get("label") or "") if senses else ""


def daily_kind(w: dict, skip: set[str] | frozenset = frozenset()) -> str | None:
    """"phrasal_verb", "phrase" or "word" when the entry can be the word of
    the day; None when it can't."""
    word = (w.get("word") or "").strip()
    domains = set(w.get("domains") or [])
    nuance = w.get("nuance") or {}
    level = w.get("level")
    if not word or not nuance or domains & EXCLUDED_DOMAINS or w.get("variant_of"):
        return None
    if word.lower() in skip or word[-1] in ".?!":
        return None
    if nuance.get("us_usage") != "common" or set(nuance.get("register") or []) & BAD_REGISTER:
        return None
    if not (nuance.get("core") or {}).get("definition") or not (nuance.get("examples") or {}).get("everyday"):
        return None
    if _RUDE.search((nuance.get("connotation") or "").lower()):
        return None
    pos, label = _first_sense(w)
    if label:   # dated, rare, historical, British...
        return None

    if " " in word and "phrasal_verbs" in domains:
        if level in (2, 3, 4) or word.lower() in KEEP_COMMON:
            return "phrasal_verb"
        return None
    if " " in word or "-" in word:
        if "phrasal_verbs" in domains or not domains & PHRASE_SOURCES:
            return None
        if " " not in word and not domains & (CONVERSATION | {"idioms"}):
            return None   # a hyphenated adjective or noun: pro-choice, split-level
        core_pos = (nuance.get("core") or {}).get("pos") or ""
        if domains == {"common_phrases"} and core_pos.startswith("noun"):
            return None   # a plain compound noun: tax cut, fact sheet
        if level in (2, 3, 4) or (level == 5 and domains & CONVERSATION):
            return "phrase"
        return None
    zipf = w.get("zipf") or 0
    if not word[0].islower() or not 3.3 <= zipf < 4.3:
        return None
    if pos in ("verb", "adjective", "adverb") and domains & EVERYDAY:
        return "word"
    if pos == "noun" and level in (3, 4) and domains & NOUN_SOURCES:
        return "word"
    return None


def kind_for_day(day_ordinal: int) -> str:
    """Today's kind: the days take turns (date.toordinal(); the JS twin
    counts days the same way)."""
    return KINDS[day_ordinal % len(KINDS)]
