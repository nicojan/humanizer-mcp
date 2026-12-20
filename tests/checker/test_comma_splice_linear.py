"""find_comma_splices reads three words per comma and finds sentence starts
once, so it is linear in the text and its findings are unchanged."""

import re
import time

from humanizer_mcp.checker import punctuation as p
from humanizer_mcp.checker.punctuation import find_comma_splices


def _reference(text):
    """The earlier quadratic form, kept here as the oracle for equivalence."""
    out = []
    for m in re.finditer(r",", text):
        ci = m.start()
        toks = [(t.group(0), ci + 1 + t.start(), ci + 1 + t.end()) for t in p._WORD.finditer(text[ci + 1:])]
        if not toks or toks[0][0].lower() not in p._SUBJECT_PRONOUNS:
            continue
        idx = 1
        if idx < len(toks) and toks[idx][0].lower().endswith("ly"):
            idx += 1
        if idx >= len(toks):
            continue
        verb_w, _, verb_end = toks[idx]
        if not p._is_finite_verb(verb_w) or p._next_nonspace(text, verb_end) == ",":
            continue
        sent_start = 0
        for sb in p._SENTENCE_BREAK.finditer(text[:ci]):
            sent_start = sb.end()
        left = text[sent_start:ci]
        lead = p._WORD.search(left)
        lead_w = lead.group(0).lower() if lead else ""
        if lead_w in p._SUBORDINATORS or lead_w == "to" or lead_w.endswith(("ing", "ed")):
            continue
        if not p._span_has_finite_verb(left):
            continue
        out.append(ci)
    return out


CASES = [
    "It was late, we went home.",
    "When it rains, it pours.",
    "The plan, it seemed, would work.",
    "However, it was fine. She left, he stayed. They quickly left, we waited.",
    "To be fair, it works. I tried, it failed! Did you go? Yes, I did.",
    "We ran, they walked , it rained.\n\nShe said so,  he agreed.",
    "Nothing here, at all",
    "a, b, c, it",
    "He laughed, it was. Done, it is,",
    "Having finished, we left. Frustrated by it, she quit. I knew, she knows.",
]


def test_offsets_match_the_reference_form():
    for text in CASES:
        assert [f["offset"] for f in find_comma_splices(text)] == _reference(text), text


def test_long_input_is_linear():
    splices = "It was late, we went home. " * 3700  # about 100k characters
    commas = "a, " * 33000
    start = time.monotonic()
    found = find_comma_splices(splices)
    find_comma_splices(commas)
    assert len(found) == 3700
    # The quadratic form took about 10 s on the first and 110 s on the second.
    assert time.monotonic() - start < 2.0
