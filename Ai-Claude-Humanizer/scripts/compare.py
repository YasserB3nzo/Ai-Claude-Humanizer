#!/usr/bin/env python3
"""Check that a rewrite kept the hard facts of the original.

Extracts the things a rewrite must never drop or change: numbers (with units,
percentages, years), URLs, emails, code spans, acronyms, and proper nouns /
tech names that appear mid-sentence. Reports any that are missing from the
rewrite, and any new ones the rewrite introduced (possible invented facts).

This is the mechanical half of the meaning check. The other half, checking
every claim, qualifier and causal link, is done by the agent with the claim
ledger described in SKILL.md.

Usage:
  compare.py ORIGINAL REWRITE [--json] [--ignore TOKEN ...]
Exit code: 0 = nothing lost or added, 1 = something lost or added, 2 = usage error.
"""
import argparse
import json
import re
import sys

COMMON = {  # capitalised mid-sentence for reasons other than being names
    "I", "I'm", "I've", "I'd", "I'll", "OK", "AI", "The", "A", "An",
}
NUM_WORDS = {"percent": "%", "per cent": "%"}


def norm_num(s):
    s = s.replace(",", "").rstrip(".")
    return s


def facts(text):
    out = {}

    def put(kind, val, key=None):
        out.setdefault(kind, {})[(key or val).lower()] = val

    for m in re.finditer(r"https?://\S+|www\.\S+", text):
        put("url", m.group(0).rstrip(").,;"))
    for m in re.finditer(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", text):
        put("email", m.group(0))
    for m in re.finditer(r"`([^`\n]+)`", text):
        put("code", m.group(1))
    clean = re.sub(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.-]+", " ", text)
    clean = re.sub(r"(\d)\s*(?:percent|per cent)\b", r"\1%", clean, flags=re.I)
    for m in re.finditer(r"[$€£]?\d[\d,]*(?:\.\d+)?(?:%|[kKmMbB]\b|\+)?", clean):
        put("number", m.group(0), norm_num(m.group(0)))
    # acronyms / tech tokens anywhere (C++, C#, Node.js, GPT-4, AWS)
    for m in re.finditer(r"\b(?:[A-Z]{2,}[\w.+#-]*|[A-Za-z]+(?:\.js|\+\+|#)|[A-Z][a-z]+[A-Z][\w]*)", clean):
        tok = m.group(0).rstrip(".")
        if tok not in COMMON:
            put("name", tok)
    # capitalised words not at sentence/line start (headings skipped: Title Case
    # capitalises ordinary words there)
    prose = re.sub(r"^[ \t]*#{1,6}[ \t].*$", "", clean, flags=re.M)
    for m in re.finditer(r"(?<=[ \t])([A-Z][a-zA-Z0-9'.-]+)", prose):
        prev = prose[:m.start()].rstrip()
        if not prev or prev[-1] in ".!?:\n-*#>|" or prev.endswith("\n"):
            continue
        tok = m.group(1).rstrip(".'")
        if tok not in COMMON and len(tok) > 1:
            put("name", tok)
    return out


def present(kind, key, val, text_l, rewrite_facts):
    if key in rewrite_facts.get(kind, {}):
        return True
    if kind == "number":
        alt = key.replace("%", " percent")
        return key in text_l.replace(",", "") or alt in text_l
    return val.lower() in text_l


def main():
    ap = argparse.ArgumentParser(description="Check a rewrite kept the original's hard facts.")
    ap.add_argument("original")
    ap.add_argument("rewrite")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ignore", nargs="*", default=[],
                    help="tokens deliberately dropped/added (explain why in your summary)")
    a = ap.parse_args()
    try:
        orig = open(a.original, encoding="utf-8").read()
        new = open(a.rewrite, encoding="utf-8").read()
    except OSError as e:
        print("compare.py: %s" % e, file=sys.stderr)
        return 2

    ign = {t.lower() for t in a.ignore}
    fo, fn = facts(orig), facts(new)
    orig_l, new_l = orig.lower(), new.lower()
    lost = [(k, v) for k, d in fo.items() for key, v in d.items()
            if key not in ign and not present(k, key, v, new_l, fn)]
    added = [(k, v) for k, d in fn.items() for key, v in d.items()
             if key not in ign and k in ("number", "url", "email", "name")
             and not present(k, key, v, orig_l, fo)]

    wo = len(re.findall(r"\w+", orig))
    wn = len(re.findall(r"\w+", new))
    ratio = wn / wo if wo else 0
    ok = not lost and not added
    if a.json:
        print(json.dumps({"verdict": "PASS" if ok else "FAIL", "words": [wo, wn],
                          "ratio": round(ratio, 2),
                          "lost": [{"kind": k, "value": v} for k, v in lost],
                          "added": [{"kind": k, "value": v} for k, v in added]}, indent=2))
    else:
        print("%s  words %d -> %d (%.0f%%)  lost %d  added %d" % (
            "PASS" if ok else "FAIL", wo, wn, ratio * 100, len(lost), len(added)))
        for k, v in lost:
            print("  LOST   %-6s %s" % (k, v))
        for k, v in added:
            print("  ADDED  %-6s %s   (invented? only keep if it is in the source)" % (k, v))
        if ratio < 0.5:
            print("  WARN   rewrite is under half the original length; check nothing meaningful was cut")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
