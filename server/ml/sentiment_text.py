"""Text clean-up shared by training (scripts/train_sentiment.py) and the app, so both see words the same way."""
from __future__ import annotations

import re

_URL = re.compile(r"https?://\S+|www\.\S+")
_AT = re.compile(r"@\w+")
_EMO = re.compile(r"(?::|;|=)(?:-)?[()dDpP/\\|]|:'\(|<3|\^_\^|xD|:\)+|:\(+")
_HASH = re.compile(r"#(\w+)")
_REPEAT = re.compile(r"(.)\1{2,}")
_NEG = re.compile(r"\b(not|no|never|none|nothing|cannot|can't|cant|don't|dont|doesn't|didn't|won't|wasn't|isn't|aren't|couldn't|wouldn't|shouldn't|hardly)\b\s+(\w+)")


def clean(text: str) -> str:
    """Lower-case, drop links, @names and emoticons (the training posts were labelled by their emoticons, so..."""
    t = _URL.sub(" ", text.lower())
    t = _AT.sub(" ", t)
    t = _EMO.sub(" ", t)
    t = _HASH.sub(r"\1", t)
    t = _REPEAT.sub(r"\1\1", t)
    t = t.replace("’", "'")
    t = _NEG.sub(lambda m: f"{m.group(1)} not_{m.group(2)}", t)
    return t


def stack_feats(d, v):
    """Inputs of the final 3-class layer: the TF-IDF model's score `d`, the VADER word-list score `v` (-1..1),..."""
    import numpy as np
    d, v = np.asarray(d, dtype=float), np.asarray(v, dtype=float)
    sil = (np.abs(v) < 0.05).astype(float)
    return np.c_[d, v, sil, d * sil, np.abs(d)]
