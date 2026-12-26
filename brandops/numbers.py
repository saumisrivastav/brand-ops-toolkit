"""Finds figures in written text that are not in the source it was written from."""
from __future__ import annotations

import re

NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")


def figures(text):
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def made_up(text, source):
    known = figures(source)
    out = []
    for raw in NUMBER.findall(text):
        value = float(raw.replace(",", ""))
        # Rounding a figure from the source is fine: 9,229 may be written as 9,200 or 2.43 as 2.4.
        near = any(k and abs(value - k) / abs(k) <= .02 for k in known)
        if value not in known and not near and raw not in out:
            out.append(raw)
    return out
