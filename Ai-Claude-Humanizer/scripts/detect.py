#!/usr/bin/env python3
"""Scan text for signs of AI writing.

Rules are based on https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing
(see ../signs.md for the catalogue and how to fix each one).

Usage:
  detect.py FILE [--json] [--strict] [--allow WORD ...]
  cat text.txt | detect.py -

Severity:
  high    near-certain tell (chatbot leakage, placeholders, tool artifacts)
  medium  strong style tell; must be fixed for the text to pass
  low     weak on its own; review it, fix it if it reads badly

Exit code: 0 = PASS (no high/medium; with --strict, no findings at all),
           1 = FAIL, 2 = usage error.
"""
import argparse
import json
import re
import statistics
import sys

I = re.IGNORECASE
M = re.MULTILINE

# ---------------------------------------------------------------- word lists
# Strong AI vocabulary: each hit is a medium finding.
STRONG_VOCAB = [
    r"delv(?:e|es|ed|ing)", r"tapestr(?:y|ies)", r"testament", r"intricate(?:ly)?",
    r"intricac(?:y|ies)", r"interplay", r"meticulous(?:ly)?", r"pivotal",
    r"underscor(?:e|es|ed|ing)", r"showcas(?:e|es|ed|ing)", r"boast(?:s|ed|ing)?",
    r"bolster(?:s|ed|ing)?", r"garner(?:s|ed|ing)?", r"vibrant", r"enduring",
    r"foster(?:s|ed|ing)?", r"multifaceted", r"realm", r"leverag(?:e|es|ed|ing)",
    r"seamless(?:ly)?", r"embark(?:s|ed|ing)?", r"holistic", r"synerg(?:y|ies)",
    r"paramount", r"commendable", r"ever-evolving", r"ever-changing", r"unwavering",
    r"invaluable", r"groundbreaking", r"transformative", r"resonat(?:e|es|ed|ing)",
    r"elevat(?:e|es|ed|ing)", r"empower(?:s|ed|ing|ment)?", r"spearhead(?:s|ed|ing)?",
    r"robust", r"cutting-edge", r"craft(?:s|ed|ing)?", r"thriv(?:e|es|ed|ing)", r"state-of-the-art", r"deep dive", r"nuanced",
    r"navigat(?:e|es|ed|ing) the", r"landscape", r"cornerstone", r"bustling",
    r"captivat(?:e|es|ed|ing)", r"profound(?:ly)?", r"indelible", r"harness(?:es|ed|ing)?",
    r"unlock(?:s|ed|ing)?", r"streamlin(?:e|es|ed|ing)", r"dynamic",
]
# Weak AI vocabulary: low each; escalates to medium when dense.
WEAK_VOCAB = [
    r"crucial(?:ly)?", r"key", r"valuable", r"enhanc(?:e|es|ed|ing|ement)",
    r"highlight(?:s|ed|ing)?", r"emphasiz(?:e|es|ed|ing)", r"align(?:s|ed)? with",
    r"comprehensive", r"significant(?:ly)?", r"notabl(?:e|y)", r"quietly",
    r"steady", r"dependable", r"prioritiz(?:e|es|ed|ing)", r"echoed",
    r"universally", r"innovative", r"passionate", r"vital", r"insights?", r"diverse",
    r"ensur(?:e|es|ed|ing)", r"facilitat(?:e|es|ed|ing)", r"optimiz(?:e|es|ed|ing)",
]

# (id, category, severity, regex, advice)
PHRASE_RULES = [
    # --- communication meant for the chatbot user (Wikipedia 5.1, 13.2, 13.4)
    ("chatbot-leakage", "communication", "high",
     r"\b(?:I hope this helps|hope this helps|great question|you'?re absolutely right|"
     r"let me know if|would you like (?:me )?to|is there anything else|feel free to|"
     r"happy to help|I'?d be happy to|certainly!|of course!|absolutely!|"
     r"here(?:'s| is) (?:a|an|the|your) (?:revised|rewritten|polished|improved|updated|"
     r"detailed|concise|refined|more|breakdown|overview|summary|version|draft))",
     "Delete text addressed to the reader-as-chat-user."),
    ("ai-self-reference", "communication", "high",
     r"\b(?:as an AI\b|as a large language model|as an? (?:AI )?language model|"
     r"as of my (?:last )?(?:knowledge|training)|knowledge cut-?off|"
     r"up to my last (?:training|knowledge) update|I (?:cannot|can'?t) (?:browse|access))",
     "Delete. Refusals and cutoff notes are chatbot artifacts."),
    # --- hedging disclaimers (5.2)
    ("hedging-disclaimer", "communication", "medium",
     r"\b(?:it(?:'s| is) (?:important|crucial|essential|worth) (?:to note|noting|mentioning|"
     r"to remember|to differentiate|to understand)|it should be noted|"
     r"(?:is|are)(?:n'?t| not) (?:widely|extensively|well) documented|"
     r"limited (?:information|details) (?:is|are) available|based on (?:the )?available information|"
     r"in the provided (?:search )?results|maintains a low profile|keeps (?:personal|their) details private|"
     r"should not be confused with|should be (?:treated|presented|understood) as|"
     r"always (?:check|verify|consult))",
     "Drop the disclaimer; state the fact or leave it out."),
    # --- placeholders and tool artifacts (5.3, 6, 7.6)
    ("placeholder", "markup", "high",
     r"(?:\[(?:[A-Z][A-Za-z0-9 ,'/-]{2,}|insert[^\]]*|your [^\]]*|describe[^\]]*|add [^\]]*)\](?!\()|"
     r"\bINSERT_[A-Z_]+|\bPASTE_[A-Z_]+|\b(?:19|20)\d\d-XX-XX\b|\bXX/XX\b|"
     r"\(Add (?:your|the) [^)]*\)|\bexample\.com/\S+)",
     "Fill the placeholder with a real value from the source, or delete it."),
    ("tool-artifact", "markup", "high",
     r"(?:oaicite|contentReference|turn\d+(?:search|view|news)\d+|utm_source=(?:chatgpt|openai)\S*|↩)",
     "Remove the leaked chatbot artifact."),
    # --- significance and legacy puffery (2.1, 2.1.1)
    ("significance-puffery", "content", "medium",
     r"\b(?:(?:stands?|stood|serves?|served) as (?:a )?(?:testament|reminder|symbol|beacon)|"
     r"(?:is|was|remains) a (?:testament|reminder)|a testament to|"
     r"plays? (?:a|an) (?:crucial|pivotal|vital|significant|key|central|important|instrumental) role|"
     r"(?:crucial|pivotal|vital|significant|key) (?:moment|turning point|milestone)|"
     r"(?:underscor|highlight|emphasiz)\w* (?:its|the|their|his|her) (?:importance|significance|role)|"
     r"reflects? (?:the |a )?broader|symboliz\w* (?:its|the|their) (?:ongoing|enduring|lasting)|"
     r"setting the stage for|(?:marks?|marking|represents?) a (?:significant |major |new )?"
     r"(?:shift|milestone|turning point|chapter)|evolving landscape|focal point|indelible mark|"
     r"deeply rooted|(?:left|leaving|leaves) a lasting (?:impact|legacy|impression|mark)|"
     r"enduring legacy|rich (?:history|heritage|tradition|tapestry|cultural)|"
     r"broader (?:context|trends?|implications|significance)|in today'?s (?:fast-paced|digital|modern|ever)|"
     r"(?:unlock|unleash|harness)(?:es|ed|ing)? the (?:power|potential|full)|"
     r"commitment to (?:excellence|innovation|quality)|(?:at|on) the forefront of|paving the way|"
     r"game[- ]changer|(?:reshap|redefin|revolutioniz)\w* (?:the )?(?:industry|landscape|way|field|future)|forms? part of (?:the|a) (?:wider|broader)|"
     r"distinction (?:matters|is important) because|"
     r"(?:has|have|had) (?:shaped|influenced|informed) (?:the )?(?:conversations?|discussions?|debates?))",
     "Delete the significance claim, or replace it with a concrete fact from the source."),
    # --- notability / media coverage (2.2)
    ("notability-emphasis", "content", "medium",
     r"\b(?:independent coverage|(?:local|regional|national|international) media outlets|"
     r"(?:has been|was|were|have been) (?:featured|profiled|cited|recognized) (?:in|by) "
     r"(?:numerous|various|several|multiple|many)|trade publications|"
     r"(?:maintains|has|have|with) (?:an active|a strong|a robust|a significant|a growing) "
     r"(?:online|digital|social media) presence|"
     r"(?:records|databases|listings|filings) (?:identify|list|describe))",
     "Name the actual source and what it said, or cut the sentence."),
    # --- superficial -ing analyses (2.3)
    ("ing-tail-analysis", "content", "medium",
     r",\s+(?:thereby\s+|further\s+)?(?:highlighting|underscoring|emphasizing|reflecting|"
     r"symbolizing|showcasing|ensuring|fostering|cultivating|contributing to|cementing|"
     r"solidifying|demonstrating|illustrating|signaling|signifying|reinforcing|"
     r"paving the way|encompassing|enhancing|reaffirming|positioning)\b",
     "Cut the trailing '-ing' clause, or make it its own sentence with a real fact."),
    # --- vague attribution (2.5)
    ("vague-attribution", "content", "medium",
     r"\b(?:(?:experts|observers|critics|analysts|scholars|commentators|industry (?:reports|observers|experts))"
     r" (?:have )?(?:argue|argued|say|said|note|noted|believe|suggest|cite|cited|point(?:ed)? out|agree)|"
     r"(?:some|many) (?:argue|believe|say|suggest|consider)|"
     r"it is (?:widely|generally|often|commonly) (?:believed|considered|regarded|said|accepted)|"
     r"widely (?:regarded|considered|recognized|acclaimed|praised)|"
     r"several (?:sources|publications|outlets|reports))",
     "Name who said it, or state it plainly as the author's claim, or cut it."),
    # --- copula avoidance (3.2)
    ("copula-avoidance", "language", "medium",
     r"\b(?:serves|served|serving|stands|stood) as (?:a|an|the)\b|\b(?:functions|operates) as (?:a|an|the)\b",
     "Use plain 'is/was/has'."),
    # --- negative parallelisms (3.3)
    ("negative-parallelism", "language", "medium",
     r"\bnot only\b[^.!?]{0,120}?\bbut\b|\bnot just\b[^.!?]{0,120}?\bbut\b|"
     r"\b(?:it'?s|it is|this is|that'?s|that is|this isn'?t|it isn'?t) not (?:just |merely |only |simply |about )?"
     r"[^.,;!?]{1,60}[,;—–]\s*(?:it'?s|it is|but|this is)\b|"
     r"\bno [^,.]{1,30}, no [^,.]{1,30}, just\b",
     "State the positive claim directly ('X does Y')."),
    # --- formulaic challenges / conclusion (2.6, 13.3)
    ("formulaic-conclusion", "content", "medium",
     r"\bdespite (?:its|these|this|the|their|such) [^.]{0,60}?challenges|"
     r"\b(?:faces|face|facing) (?:several|numerous|many|various|significant) challenges|"
     r"\bfuture (?:outlook|prospects)\b|\blooking ahead\b|\bin conclusion\b|\bin summary\b|"
     r"\bto sum up\b|\ball in all\b",
     "Delete the wrap-up; end on the last real fact."),
    # --- promotional / travel-brochure language (13.1)
    ("promotional", "content", "medium",
     r"\b(?:nestled|in the heart of|breathtaking|stunning|must-visit|world-class|renowned|"
     r"hidden gem|unparalleled|second to none|unrivaled|unrivalled|exceptional|"
     r"a (?:wide|diverse|broad|rich) (?:range|array|variety|tapestry) of)\b",
     "Replace with a neutral, checkable fact (size, date, number) or cut."),
    # --- weak / review-only
    ("vague-association", "content", "low",
     r"\b(?:in connection (?:with|to)|in association with)\b",
     "Say what the connection actually is."),
    ("rather-than", "language", "low", r"\brather than\b",
     "Fine once; repeated 'Y rather than X' is a negative-parallelism tell."),
    ("procedural-claim", "communication", "low",
     r"\b(?:adheres? to|in compliance with|neutral tone|while preserving|verified (?:sources|information))\b",
     "Describe what changed, not that rules were followed."),
]

FORMULAIC_HEADINGS = re.compile(
    r"^(?:conclusion|in summary|summary|future (?:outlook|prospects|directions)|challenges and legacy|"
    r"legacy and impact|awards and recognition|recognition|impact and legacy|overview|introduction|"
    r"key takeaways|final thoughts)$", I)

SMALL_WORDS = {"a", "an", "the", "and", "or", "but", "of", "in", "on", "at", "to", "for", "by",
               "with", "from", "as", "is", "vs", "via", "per", "nor", "so", "yet", "into", "over"}

TRANSITIONS = re.compile(
    r"(?:^|(?<=[.!?]\s))(?:Additionally|Furthermore|Moreover|Notably|Importantly|Consequently|"
    r"Ultimately|Overall|In addition|Indeed|Thus|Hence|Crucially|Interestingly),", M)

EMOJI = re.compile("[\U0001F300-\U0001FAFF\U0001F000-\U0001F2FF☀-➿⭐⬆✅❌]")


# ---------------------------------------------------------------- helpers
def line_col(text, idx):
    line = text.count("\n", 0, idx) + 1
    col = idx - (text.rfind("\n", 0, idx) + 1) + 1
    return line, col


class Report:
    def __init__(self, text, allow):
        self.text = text
        self.allow = [a.lower() for a in allow]
        # spans of every allowed phrase in the text; a match overlapping one is skipped
        self.allowed_spans = [(m.start(), m.end()) for a in allow if a.strip()
                              for m in re.finditer(re.escape(a), text, I)]
        self.findings = []

    def allowed(self, start, end):
        return any(s < end and start < e for s, e in self.allowed_spans)

    def add(self, rule, category, severity, start, end, advice, match=None):
        m = match if match is not None else self.text[start:end]
        if self.allowed(start, end):
            return
        line, col = line_col(self.text, start)
        self.findings.append({
            "rule": rule, "category": category, "severity": severity,
            "line": line, "col": col, "match": m.strip()[:90], "advice": advice,
        })


def word_count(text):
    return len(re.findall(r"[A-Za-z][A-Za-z'-]*", text))


def scan(text, allow):
    r = Report(text, allow)
    words = max(word_count(text), 1)
    per100 = lambda n: n * 100.0 / words  # noqa: E731

    # phrase rules
    for rid, cat, sev, pat, adv in PHRASE_RULES:
        for m in re.finditer(pat, text, I):
            r.add(rid, cat, sev, m.start(), m.end(), adv)

    # strong vocabulary
    strong = re.compile(r"\b(?:" + "|".join(STRONG_VOCAB) + r")\b", I)
    for m in strong.finditer(text):
        r.add("ai-vocabulary", "language", "medium", m.start(), m.end(),
              "AI-favoured word. Use a plain word, or cut the phrase if it only adds polish.")

    # weak vocabulary (density-escalated)
    weak = re.compile(r"\b(?:" + "|".join(WEAK_VOCAB) + r")\b", I)
    weak_hits = [m for m in weak.finditer(text)
                 if not r.allowed(m.start(), m.end())]
    dense = len(weak_hits) >= 4 and per100(len(weak_hits)) > 2.0
    for m in weak_hits:
        r.add("ai-vocabulary-weak", "language", "medium" if dense else "low", m.start(), m.end(),
              ("Dense cluster of AI-leaning words (%d in %d words). Replace most with plain words."
               % (len(weak_hits), words)) if dense else
              "Fine alone; a cluster of these is a tell.")

    # transitions (density-escalated)
    trans = list(TRANSITIONS.finditer(text))
    tdense = len(trans) >= 3 and per100(len(trans)) > 1.25
    for m in trans:
        r.add("transition-opener", "language", "medium" if tdense else "low", m.start(), m.end(),
              "Too many sentence-opening transitions. Delete most; let order carry the logic."
              if tdense else "Transition opener; fine if rare.")

    # rule of three: "A, B, and C" with short items
    triads = list(re.finditer(
        r"\b([A-Za-z][\w-]*(?: [\w-]+){0,2}), ([A-Za-z][\w-]*(?: [\w-]+){0,2}),? (?:and|or) "
        r"([A-Za-z][\w-]*(?: [\w-]+){0,2})\b", text))
    # A list of names, tech or numbers ("React, Node.js, and MongoDB", "French,
    # English, and Arabic") is a list of facts, not rule-of-three padding.
    def factual(m):
        a, b, c = m.groups()
        return (any(ch.isdigit() for ch in m.group(0)) or b[0].isupper() or c[0].isupper()
                or any(ch.isupper() for ch in a[1:] + b[1:] + c[1:]))
    triads = [m for m in triads if not factual(m)]
    trdense = len(triads) >= 3 and per100(len(triads)) > 0.8
    for m in triads:
        r.add("rule-of-three", "language", "medium" if trdense else "low", m.start(), m.end(),
              "Too many three-item lists. Keep the items that carry facts; use two, four, or one."
              if trdense else "Three-item list; fine if the three items are real and specific.")

    # em dashes (and spaced en dashes used as dashes)
    dashes = list(re.finditer(r"—|\s–\s|\s--\s", text))
    # date / number ranges ("01/2025 -- 04/2025", "2024 – Present") are correct, not a tell
    def is_range(m):
        before = text[:m.start()].rstrip()
        after = text[m.end():].lstrip()
        return (re.search(r"(?:\d|YYYY|[Pp]resent)\]?$", before) is not None and
                re.match(r"\[?(?:\d|MM|[Pp]resent|[Nn]ow|[Tt]oday)", after) is not None)
    dashes = [m for m in dashes if not is_range(m)]
    ddense = len(dashes) >= 2 and per100(len(dashes)) > 0.5
    for m in dashes:
        r.add("em-dash", "style", "medium" if ddense else "low", m.start(), m.end(),
              "Too many dashes. Use a period, comma, colon or parentheses; vary them."
              if ddense else "One dash is fine; more is a tell.",
              match=text[max(0, m.start() - 25):m.end() + 25].replace("\n", " "))

    # bold overuse
    bolds = list(re.finditer(r"\*\*[^*\n]+\*\*|__[^_\n]+__", text))
    bdense = len(bolds) >= 3 and per100(len(bolds)) > 1.0
    if bdense:
        for m in bolds:
            r.add("bold-overuse", "style", "medium", m.start(), m.end(),
                  "Too much bold. Keep it for at most one or two true keywords.")

    # inline-header vertical lists: "- **Label:** text"
    ih = list(re.finditer(r"^[ \t]*(?:[-*+]|\d+\.)\s+(?:\*\*|__)[^*_\n]+?(?::(?:\*\*|__)|(?:\*\*|__)\s*[:—–-])", text, M))
    if len(ih) >= 2:
        for m in ih:
            r.add("inline-header-list", "style", "medium", m.start(), m.end(),
                  "List items that start with a bold label. Use plain items or prose.")

    # headings: title case and formulaic names
    for m in re.finditer(r"^(#{1,6})\s+(.+?)\s*#*\s*$", text, M):
        head = m.group(2).strip()
        plain = re.sub(r"[*_`]", "", head).strip()
        ws = [w for w in re.findall(r"[A-Za-z][\w'-]*", plain)]
        content = [w for w in ws[1:] if w.lower() not in SMALL_WORDS]
        if len(ws) >= 3 and content and all(w[0].isupper() for w in content):
            r.add("title-case-heading", "style", "medium", m.start(2), m.end(2),
                  "Use sentence case for headings.")
        if FORMULAIC_HEADINGS.match(plain) or re.fullmatch(r"[A-Z][\w-]+ (?:and|&) [A-Z][\w-]+", plain):
            r.add("formulaic-heading", "content", "medium", m.start(2), m.end(2),
                  "Generic AI section title. Merge the content or give a specific title.")

    # emoji
    for m in EMOJI.finditer(text):
        ls = text.rfind("\n", 0, m.start()) + 1
        prefix = text[ls:m.start()]
        at_start = re.fullmatch(r"\s*(?:#{1,6}\s*|[-*+]\s*|\d+\.\s*)?", prefix) is not None
        r.add("emoji", "style", "medium" if at_start else "low", m.start(), m.end(),
              "Emoji at the start of a heading or list item. Remove it." if at_start
              else "Emoji in prose; remove unless the genre expects it.")

    # curly quotes
    for m in re.finditer(r"[“”‘’]", text):
        r.add("curly-quotes", "style", "low", m.start(), m.end(),
              "Curly quote; use straight quotes if the rest of the text does.")

    # markdown leaking into non-markdown is checked by the agent, not here.

    # sentence-length uniformity
    sents = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"^#.*$", "", text, flags=M)) if s.strip()]
    lens = [word_count(s) for s in sents if word_count(s) >= 3]
    stats = {"words": words, "sentences": len(lens)}
    if len(lens) >= 8:
        mean = statistics.mean(lens)
        sd = statistics.pstdev(lens)
        stats.update(mean_sentence=round(mean, 1), sd_sentence=round(sd, 1))
        if mean and sd / mean < 0.30:
            r.findings.append({
                "rule": "uniform-sentences", "category": "style", "severity": "low",
                "line": 1, "col": 1, "match": "mean %.1f words, sd %.1f" % (mean, sd),
                "advice": "Sentence lengths are very even. Mix short and long sentences."})

    r.findings.sort(key=lambda f: (f["line"], f["col"]))
    return r.findings, stats


def main():
    ap = argparse.ArgumentParser(description="Detect signs of AI writing.")
    ap.add_argument("file", help="text file, or - for stdin")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="fail on low findings too")
    ap.add_argument("--allow", nargs="*", default=[],
                    help="words/phrases whose matches are legitimate here (e.g. 'API key')")
    a = ap.parse_args()
    try:
        text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
    except OSError as e:
        print("detect.py: %s" % e, file=sys.stderr)
        return 2

    findings, stats = scan(text, a.allow)
    count = {s: sum(f["severity"] == s for f in findings) for s in ("high", "medium", "low")}
    failed = count["high"] + count["medium"] + (count["low"] if a.strict else 0) > 0
    verdict = "FAIL" if failed else "PASS"

    if a.json:
        print(json.dumps({"verdict": verdict, "counts": count, "stats": stats,
                          "findings": findings}, indent=2, ensure_ascii=False))
    else:
        print("%s  %d words | high %d  medium %d  low %d%s" % (
            verdict, stats["words"], count["high"], count["medium"], count["low"],
            "  (strict)" if a.strict else ""))
        for f in findings:
            print("L%-4d [%-6s] %-22s %r\n        -> %s" % (
                f["line"], f["severity"], f["rule"], f["match"], f["advice"]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
