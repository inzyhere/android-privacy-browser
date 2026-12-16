"""Build an offline cosmetic filter and optional token classifier from verified list inputs."""
from collections import Counter
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# These are documented negative examples, not user browsing data.
ORDINARY = """header navigation footer article content link wrapper media text label
screen sidebar container player title image main menu mobile frame content area
card button info editor gallery toolbar tab embed body loading news box row
grid section related search post top bottom list profile item dialog options
column primary left right header footer container wrapper label item home
video player audio layout page side main post comment empty placeholder""".split()


def model(rules):
    approved, exceptions = set(), set()
    for raw in rules.decode("utf-8").splitlines():
        if "#@#" in raw:
            exceptions.update(part.strip() for part in raw.split("#@#", 1)[1].split(","))
        if re.fullmatch(r"##[.#][a-zA-Z][a-zA-Z0-9_-]{2,60}", raw):
            approved.add(raw[2:])
    selected = sorted(approved - exceptions)
    # Smoothed log likelihood ratio, deliberately limited to explicit advertising vocabulary.
    ads = Counter(token for name in selected
                  for token in set(re.findall("[a-z0-9]+", name.lower())))
    ordinary = Counter(ORDINARY)
    words = "ad ads advert advertisement advertisements adslot adunit advertorial adserver adbanner adsense".split()
    weights = {}
    for word in words + list(ordinary):
        ratio = ((ads[word] + 0.01) / (len(selected) + 0.02)
                 * (len(ORDINARY) + 0.02) / (ordinary[word] + 0.01))
        if word in words and ads[word] >= 10:
            weights[word] = round(max(0, math.log(ratio)), 3)
        elif word in ordinary:
            weights[word] = round(min(0, math.log(ratio)), 3)
    return selected, weights


def render(rules):
    selectors, weights = model(rules)
    script = (ROOT / "android/page.js").read_text()
    fields = [json.dumps(value, separators=(",", ":")) for value in (selectors, weights)]
    chunks = [json.dumps(fields[0][i:i+12000]) for i in range(0, len(fields[0]), 12000)]
    joined = ",\n            ".join(chunks)
    return f'''package org.chromium.chrome.browser.inzy;

final class PageTools {{
    private static final String SELECTORS = String.join("", new String[] {{
            {joined}
    }});
    static String inspect(boolean cosmetic, boolean consent, boolean strict) {{
        return "(" + {json.dumps(script)} + ")(" + cosmetic + "," + consent + "," + strict
                + "," + (cosmetic ? SELECTORS : "[]") + "," + {json.dumps(fields[1])} + ")";
    }}
}}
'''
