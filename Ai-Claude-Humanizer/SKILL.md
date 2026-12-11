---
name: humanize
description: Rewrite AI-sounding text so it reads as human-written without losing meaning. Use when asked to humanize text, de-AI it, remove AI tells or signs of AI writing, make it sound less like ChatGPT, or clean up a resume, cover letter, README, post, bio or essay that "sounds like AI". Loops detect, rewrite and re-check until no signs remain and every fact is preserved.
---

# Humanize

This skill rewrites text until it shows none of the signs in Wikipedia's
"Signs of AI writing" list and still says exactly what the original said.
Two scripts make the loop checkable:

- `scripts/detect.py`: flags AI-writing signs with line numbers. **PASS = no high or medium findings.**
- `scripts/compare.py`: checks that the rewrite kept every number, name, URL, acronym and code span, and added none.

`signs.md` lists every sign, its rule id, and how to fix it. Read it before the
first rewrite pass.

All paths below are absolute. The skill lives at `~/.claude/skills/humanize/`.

## The loop

Work in the session's scratchpad (`$S` below). **Never edit the original file
until the final step.**

**0. Set up.** Copy the text to `$S/orig.txt`, and the same text to `$S/draft.txt`.

**1. Baseline.**
```bash
python3 ~/.claude/skills/humanize/scripts/detect.py $S/orig.txt
```

**2. Claim ledger (the meaning contract).** Write `$S/claims.md` with one line
per atomic claim in the original. Keep its subject, its strength ("may",
"about", "one of") and any cause and effect. Skip pure decoration: "a testament
to their dedication" isn't a claim. Each line in the ledger has to survive the
rewrite.

**3. Rewrite** `$S/draft.txt` from the findings and `signs.md`:
- Cut decoration first, then rephrase what's left. Most fixes are deletions.
- Use plain verbs: "is", "has", "built", "used", not "serves as" or "leverages".
- Don't swap a tell for a synonym ("showcase" → "display"). Remove the move itself.
- Don't swap one tell for another. Em dashes shouldn't all turn into
  semicolons, and three-item lists shouldn't all turn into pairs.
- Keep the author's register, person and tense. A resume stays terse.
- Never invent a fact, number or example to replace vague text. If nothing
  concrete is in the source, delete the vague text.

**4. Validate.** Run both checks:
```bash
python3 ~/.claude/skills/humanize/scripts/detect.py $S/draft.txt
python3 ~/.claude/skills/humanize/scripts/compare.py $S/orig.txt $S/draft.txt
```
Then read the draft against the **manual checklist** at the end of `signs.md`
(meaning versus the ledger, invented facts, elegant variation, paragraph shape,
register, format). The script can't see those.

**5. Loop.** Fix every high and medium finding, every LOST or ADDED fact, and
every checklist failure, then go back to step 4. Look at the low findings too,
and fix them when they cluster or read badly. Stop when all three are true:

- `detect.py` prints `PASS` (exit 0),
- `compare.py` prints `PASS` (exit 0),
- the manual checklist is clean.

Allow at most **6 passes**. If a finding is a legitimate literal use ("API
key", a CV's real "Awards" heading, a product named "Vibrant"), don't twist the
text. Re-run with `--allow 'API key'` and record why. If a fact was dropped on
purpose (a duplicate, say), pass it with `compare.py --ignore TOKEN` and record
why. If it still isn't clean after 6 passes, stop and report what's left.

**6. Deliver.** Give the final text, or write it back to the user's file if
they asked for that. Add a short note:
- how many passes it took and the final `detect.py` counts,
- the kinds of changes made (by category, not a diff dump),
- every `--allow` and `--ignore` and why,
- anything that may have changed meaning and needs the user's eye.

## Script reference

```bash
python3 ~/.claude/skills/humanize/scripts/detect.py FILE            # human-readable report
python3 ~/.claude/skills/humanize/scripts/detect.py FILE --json     # for parsing
python3 ~/.claude/skills/humanize/scripts/detect.py FILE --strict   # fail on low findings too
python3 ~/.claude/skills/humanize/scripts/detect.py FILE --allow 'API key' Awards
echo "text" | python3 ~/.claude/skills/humanize/scripts/detect.py -
python3 ~/.claude/skills/humanize/scripts/compare.py ORIG NEW [--ignore TOKEN ...] [--json]
```
Exit codes: 0 = pass, 1 = findings, 2 = can't read the file. Python 3 stdlib
only, nothing to install.

## Gotchas

- **Density rules:** weak vocabulary ("key", "crucial", "enhance"), transitions,
  three-item lists, dashes and bold only become medium when they cluster. One
  "key" is fine. After an edit, a remaining low hit can turn medium again if
  the text got shorter, because density is per 100 words.
- **LaTeX, HTML and code:** the script scans raw text. Strip markup to plain
  text first, and scan only the body, not the preamble. Date ranges
  (`01/2025 -- 04/2025`, `2024 -- Present`) aren't counted as dashes.
  `Title -- subtitle` separators in CV entry headings are layout, not the
  prose em-dash tell. Pass them with `--allow ' -- '`. Note that this also
  hides `[MM/YYYY -- MM/YYYY]` placeholders, so check for those by eye.
- **Resumes:** lists of names, tech or numbers ("React, Node.js, and MongoDB")
  aren't counted as rule-of-three padding. Only lists of plain lowercase
  words are. Real lists of features stay low; keep them.
- **The author's own placeholders** (for example red `\ph{}` markers in a CV)
  stay high until the author fills them. Never fill them yourself. Report
  them as the user's to-do.
- **Proper nouns at sentence start** aren't captured by `compare.py` unless
  they also appear mid-sentence or are acronyms or CamelCase. The claim ledger
  covers the rest.
- **Detectors aren't the goal.** Wikipedia says AI detectors are unreliable,
  and so is human judgement. The aim is specific, plain writing that keeps the
  author's meaning. Don't add errors or slang to look human.
