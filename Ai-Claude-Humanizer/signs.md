# Signs of AI writing: catalogue and fixes

Source: https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing (read 2026-12-11).
`rule` is the id `scripts/detect.py` reports. **manual** means the script can't see
it reliably and you check it by reading (see the checklist at the end).

The general fix for almost every sign is the same: **cut the decoration and keep the
fact.** AI text drifts toward generic, important-sounding statements and away from
specifics. A human rewrite is usually shorter and more concrete. Never fill a gap with
a fact the source doesn't contain.

## 1. Content

| Sign | rule | Fix |
|---|---|---|
| Inflated significance and legacy: "stands as a testament", "pivotal role", "evolving landscape", "indelible mark", "deeply rooted", "setting the stage for", "marks a shift" | `significance-puffery` | Delete the claim. If the source has a concrete reason something matters (a date, a number, a result), state that instead. |
| "Has shaped discussions/debates about X, Y and Z" | `significance-puffery` | Delete, or name the actual discussion and source. |
| Over-stressing media coverage and notability: "independent coverage", "featured in numerous outlets", "trade publications", "strong digital presence", "records list X as" | `notability-emphasis` | Name the outlet and what it reported, or cut. |
| Shallow analysis as a trailing "-ing" clause: ", highlighting its…", ", ensuring…", ", reflecting…", ", contributing to…" | `ing-tail-analysis` | Cut the clause. If it holds a real fact, make it a separate sentence with a plain verb. |
| Vague connection: "associated with", "in connection with" standing in for a stated fact | `vague-association` | Say what the relationship is (founded, worked at, caused, owns). |
| Vague attribution: "experts argue", "observers note", "some critics", "several sources", "widely regarded" | `vague-attribution` | Name who, or present it as the author's own claim, or cut. |
| Formula ending: "Despite its…, X faces several challenges…", "Future outlook", "Looking ahead" | `formulaic-conclusion` | Delete. End on the last real fact. Keep genuine challenges only as plain facts in context. |
| Generic headings: "Awards and recognition", "Challenges and legacy", "Conclusion", "Key takeaways", "X and Y" titles | `formulaic-heading` | Merge the section into the text, or give it a specific title. A CV's real "Awards" section is fine: `--allow Awards`. |
| Promotional, brochure tone: "nestled", "in the heart of", "breathtaking", "world-class", "renowned", "a rich array of" | `promotional` | Replace with a checkable fact (size, year, count) or cut. |

## 2. Language and grammar

| Sign | rule | Fix |
|---|---|---|
| Dense AI vocabulary. GPT-4 era: delve, tapestry, testament, intricate, interplay, meticulous, pivotal, underscore, vibrant, garner, boasts, bolstered, enduring. GPT-4o era: align with, enhance, fostering, highlighting, showcasing. GPT-5 era: emphasizing, enhance, highlighting, showcasing. Newer: leverage, multifaceted, prioritize, quietly, steady, matters. Also robust, seamless, landscape, realm, navigate, transformative | `ai-vocabulary` (strong, each hit) and `ai-vocabulary-weak` (escalates when dense) | Use the plain word ("use" not "leverage", "show" not "showcase", "important" or nothing instead of "pivotal"). Often the whole phrase can go. Literal uses are fine: "API key", "landscape photo". Pass them with `--allow`. **Don't just swap synonyms**: "display" for "showcase" is the same puffery. |
| Avoiding plain "is/are": "serves as a", "stands as", "functions as", "boasts a" | `copula-avoidance` | Write "is", "was", "has". |
| Negative parallelism: "not only X but also Y", "it's not X, it's Y", "no X, no Y, just Z", repeated "Y rather than X" | `negative-parallelism`, `rather-than` | State Y directly. Keep X only if the contrast is a real fact the reader needs. |
| Rule of three: lists of three adjectives or short phrases, repeated | `rule-of-three` | Keep the items that carry information. Two or four items, or one, is fine. Don't pad to three. |
| Sentence-opening transitions: Additionally, Furthermore, Moreover, Notably, Overall | `transition-opener` | Delete most. Order and paragraphing carry the logic. |
| Lead sentence that treats a title as a word: "[Title] refers to…" | manual | Start with what the thing is: "X is…". |
| Elegant variation: renaming the subject each time ("the artist" → "the painter" → "the visionary") | manual | Repeat the plain name, or use a pronoun. |

## 3. Style and formatting

| Sign | rule | Fix |
|---|---|---|
| Title Case Headings | `title-case-heading` | Sentence case: "Early life and career". |
| Bold scattered through prose | `bold-overuse` | Remove nearly all bold. |
| Lists whose items start with a bold label and colon | `inline-header-list` | Plain bullets or a paragraph. |
| Emoji at the start of headings or list items | `emoji` | Remove. |
| Curly quotes and apostrophes in otherwise plain text | `curly-quotes` | Match the surrounding text's quote style. |
| Em dashes in place of commas, colons or parentheses | `em-dash` | Replace most with a period, comma, colon or parentheses. **Don't** turn them all into the same punctuation: a wall of semicolons or comma splices is the newer tell. |
| Very even sentence lengths, all 12 to 20 words | `uniform-sentences` | Mix in short sentences. Join some ideas, split others. |
| Markdown in a destination that isn't markdown (`**`, `#`, `---`, `[text](url)`) | manual | Convert to the destination's format or plain text. |
| Wrong heading levels (several H1s) | manual | Fix the hierarchy. |

## 4. Text meant for the chatbot user

| Sign | rule | Fix |
|---|---|---|
| "I hope this helps", "Certainly!", "You're absolutely right", "Would you like…", "let me know", "Here is a revised version" | `chatbot-leakage` | Delete. |
| Self-reference, refusals, cutoff notes: "As an AI language model", "as of my last update" | `ai-self-reference` | Delete. |
| Hedging disclaimers: "it's important to note", "not widely documented", "based on available information", "should not be confused with", "should be treated as" | `hedging-disclaimer` | Drop the hedge. State the fact, or leave it out if there's no fact. |
| Placeholders: "[Your Name]", "[Describe X]", "INSERT_URL", "2025-XX-XX", "(Add your link)" | `placeholder` | Fill in from the source, or delete. Never invent the value. |
| Leaked tool artifacts: `oaicite`, `contentReference`, `utm_source=chatgpt.com`, `↩` | `tool-artifact` | Remove (strip the utm parameter from URLs). |
| Canned "procedural" claims: "adheres to guidelines", "neutral tone", "while preserving" | `procedural-claim` | Say what changed, or nothing. |

## 5. Older signs (rarer in new models, still checked)

- Brochure language ("boasts", "nestled"): `promotional`, `ai-vocabulary`.
- "In conclusion", "In summary" sections: `formulaic-conclusion`, `formulaic-heading`.
- Text that stops mid-sentence: manual. Finish the sentence from the source, or cut it.
- Section summaries that restate the paragraph: manual. Delete them.

## 6. Don't over-correct

Wikipedia lists these as **not reliable** signs, so don't "fix" them:
perfect grammar, formal or academic register, a mix of casual and formal, plain
transition words used sparingly, correct formatting.

These are signs of **human** writing, so keep them where the author used them:
"there is a", "in order to", "perhaps", "utilized", the author's own idioms,
first-person asides, uneven paragraph lengths.

Never add typos, slang, or fake casualness to "seem human". The goal is clear,
specific writing in the author's register, not a disguise.

## Manual checklist (run after the script passes)

1. **Meaning:** every line of the claim ledger is still true in the rewrite, with the same
   strength ("may" stays "may", "about 40" stays approximate), the same cause and effect, and
   the same subject doing the action.
2. **Nothing invented:** no new fact, number, name, quote or judgement.
3. **Elegant variation:** the same thing has the same name throughout.
4. **Superficial analysis without a flagged word:** sentences that only say something is
   important, interesting or impactful. Cut them.
5. **Paragraph shape:** not every paragraph is topic sentence, three points, summary line.
   Not every section ends on a moral.
6. **Register:** a resume stays terse and verb-first, a README stays technical, an email
   stays conversational. Person and tense match the original.
7. **Destination format:** no markdown where it won't render, and headings follow the
   destination's conventions.
