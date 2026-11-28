"""The word of the day's pool (app/daily.py) and how the day picks from it."""
from __future__ import annotations

from datetime import date

from app import db
from app.daily import KINDS, daily_kind, kind_for_day, skip_words


def entry(word, domains, level=3, zipf=3.8, pos="verb", core_pos=None, **nuance):
    """A words.json entry fit for the pool unless the arguments say otherwise."""
    n = {"core": {"pos": core_pos or pos, "definition": "A meaning."}, "us_usage": "common", "register": ["neutral"],
         "connotation": "Neutral.", "examples": {"everyday": "An example."}}
    n.update(nuance)
    return {"word": word, "domains": domains, "level": level, "zipf": zipf, "variant_of": "",
            "meanings": [{"pos": pos, "senses": [{"definition": "A meaning."}]}], "nuance": n}


def test_phrasal_verbs():
    assert daily_kind(entry("put off", ["phrasal_verbs"], level=2)) == "phrasal_verb"
    assert daily_kind(entry("go back", ["phrasal_verbs"], level=1)) is None          # too basic
    assert daily_kind(entry("figure out", ["phrasal_verbs"], level=1)) == "phrasal_verb"   # kept by hand
    assert daily_kind(entry("ante up", ["phrasal_verbs"], level=5)) is None          # too rare


def test_phrases_by_level_not_zipf():
    assert daily_kind(entry("up in the air", ["idioms"], level=3, zipf=6.2)) == "phrase"
    assert daily_kind(entry("in other words", ["common_phrases"], level=1)) is None
    assert daily_kind(entry("rain check", ["idioms", "small_talk"], level=5)) == "phrase"
    assert daily_kind(entry("raining cats and dogs", ["idioms"], level=5)) is None
    assert daily_kind(entry("tax cut", ["common_phrases"], pos="noun")) is None     # a plain compound noun
    assert daily_kind(entry("pro-choice", ["common_phrases"], pos="adjective")) is None
    assert daily_kind(entry("shut-eye", ["idioms"], pos="noun")) == "phrase"


def test_single_words():
    assert daily_kind(entry("grumpy", ["feelings"], pos="adjective")) == "word"
    assert daily_kind(entry("nervous", ["feelings"], pos="adjective", zipf=4.4)) is None   # known already
    assert daily_kind(entry("pleonastic", ["feelings"], pos="adjective", zipf=1.2)) is None
    assert daily_kind(entry("deadline", ["meetings"], pos="noun", level=4)) == "word"
    assert daily_kind(entry("lid", ["dining"], pos="noun")) is None                 # nothing to learn
    assert daily_kind(entry("Turret", ["feelings"], pos="noun")) is None            # a name


def test_never_in_the_pool():
    ok = entry("catch up", ["phrasal_verbs"])
    assert daily_kind(ok) == "phrasal_verb"
    assert daily_kind({**ok, "domains": ["phrasal_verbs", "advanced"]}) is None
    assert daily_kind({**ok, "variant_of": "catch"}) is None
    assert daily_kind({**ok, "word": "Catch up!"}) is None
    assert daily_kind({**ok, "nuance": {**ok["nuance"], "us_usage": "mainly British"}}) is None
    assert daily_kind({**ok, "nuance": {**ok["nuance"], "register": ["informal", "archaic"]}}) is None
    assert daily_kind({**ok, "nuance": {**ok["nuance"], "examples": {}}}) is None
    assert daily_kind({**ok, "meanings": [{"pos": "verb", "senses": [{"definition": "x", "label": "dated"}]}]}) is None
    assert daily_kind(ok, {"catch up"}) is None


def test_crude_but_not_merely_rude():
    def kind(connotation):
        return daily_kind(entry("hang up", ["phrasal_verbs"], connotation=connotation))
    assert kind("Mildly vulgar.") is None
    assert kind("It has a sexual meaning too.") is None
    assert kind("Neutral; not offensive.") == "phrasal_verb"
    assert kind("Neutral, but hanging up on someone is rude.") == "phrasal_verb"


def test_the_days_take_turns():
    days = [kind_for_day(date(2026, 11, 27).toordinal() + i) for i in range(6)]
    assert days == ["phrasal_verb", "phrase", "word"] * 2
    assert set(KINDS) == set(days)


def test_skip_file_reads_comments(tmp_path):
    f = tmp_path / "skip.txt"
    f.write_text("# a comment\nWake Up\n\nscrew it  # crude\n", encoding="utf-8")
    assert skip_words(f) == {"wake up", "screw it"}
    assert skip_words(tmp_path / "missing.txt") == set()


def test_word_of_the_day_comes_from_the_pool(client):
    """Today's kind when there is one, another kind when not; the word
    levels chosen in Settings don't narrow it."""
    with db.tx() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM words WHERE is_custom = 0 ORDER BY id LIMIT 3")]
        c.execute("UPDATE words SET daily = NULL")
        c.execute("UPDATE words SET daily = 'word', level = 5 WHERE id = ?", (ids[0],))
    client.patch("/api/settings", json={"word_levels": "1"})
    assert client.get("/api/wotd").json()["id"] == ids[0]
    with db.tx() as c:
        c.execute("DELETE FROM meta WHERE key LIKE 'wotd:%'")
        c.execute("UPDATE words SET daily = ? WHERE id IN (?, ?)", (kind_for_day(date.today().toordinal()), *ids[1:]))
    assert client.get("/api/wotd").json()["id"] in ids[1:]


def test_known_words_are_skipped(client):
    with db.tx() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM words WHERE is_custom = 0 ORDER BY id LIMIT 2")]
        c.execute("UPDATE words SET daily = NULL")
        c.execute("UPDATE words SET daily = 'phrase' WHERE id IN (?, ?)", ids)
    client.patch(f"/api/words/{ids[0]}/state", json={"known": True})
    assert client.get("/api/wotd").json()["id"] == ids[1]


def test_sync_fills_the_pool(client):
    with db.tx() as c:
        pool = {r["word"]: r["daily"] for r in c.execute("SELECT word, daily FROM words WHERE daily IS NOT NULL")}
    assert pool and set(pool.values()) <= set(KINDS)
