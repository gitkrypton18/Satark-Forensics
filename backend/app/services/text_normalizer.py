"""Undo common tricks used to slip links and wording past filters, before any analysis runs.

Deterministic and conservative: it only rewrites forms that cannot be meant literally (full-width letters, zero-width
characters, "hxxp", "[.]"). The flags it returns are weak evidence on their own, because analysts and careful
senders also "defang" links, so the risk fusion treats them as a small nudge, never a verdict.
"""
from __future__ import annotations

import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿­᠎‪‫‬‭‮⁦⁧⁨⁩"), None)
_HXXP = re.compile(r"(?i)\bh(?:xx|tt|tx|xt)p(s?)(?=\s*[:\[(])")
_SCHEME = re.compile(r"(?i)\b(https?)\s*(?:\[:\]|:)\s*(?:\[?/\]?\s*){2}")
_DOT = re.compile(r"\s*(?:\[\.\]|\(\.\)|\{\.\}|\[dot\]|\(dot\)|\{dot\})\s*", re.I)
_AT = re.compile(r"\s*(?:\[@\]|\(@\)|\[at\]|\(at\))\s*", re.I)


def normalise(text: str) -> tuple[str, list[str]]:
    """Return (normalised text, flags). flags: hidden_characters, defanged_link, spaced_scheme."""
    flags: list[str] = []
    out = unicodedata.normalize("NFKC", text)
    stripped = out.translate(_INVISIBLE)
    if stripped != out:
        flags.append("hidden_characters")
    out = stripped
    before = out
    out = _HXXP.sub(lambda m: "http" + m.group(1), out)
    out = _DOT.sub(".", out)
    out = _AT.sub("@", out)
    if out != before:
        flags.append("defanged_link")
    before = out
    out = _SCHEME.sub(lambda m: m.group(1).lower() + "://", out)
    if out != before and "defanged_link" not in flags:
        flags.append("spaced_scheme")
    return out, flags
