---
name: create-flashcards
description: Create new daily speaking flashcards for a level (default B1) from the curriculum, with even coverage and no repeats enforced by the checker.
disable-model-invocation: true
argument-hint: "[count] [level] [optional focus, e.g. 'telefoneren' or 'perfectum']"
---

# Create flashcards

A **card** is one self-contained 20-minute speaking session the learner pastes into a free AI chat. The learner is A2 → B1. The target is **spoken fluency and accuracy with everyday words**: high-frequency sentences in the right tense and word order, said fast to a native speaker.

**The checker chooses what a card covers; you write it.** Even coverage comes from the curriculum and the checker's round-robin rules, never from your own selection.

Paths (level `b1` unless the arguments name another):
- curriculum: `knowledge-base/<level>/curriculum.csv`. Every function (`F…`), grammar point (`G…`) and pattern (`F…-NN`) a card may use, with priority `core` / `extra` / `skip` and the grammar `order`.
- knowledge base: `knowledge-base/<level>/` (the curriculum's `kb_ref` column points into it)
- cards: `flashcards/<level>/card-NNN-<slug>.md`
- template: [`card-template.md`](card-template.md)
- checker: `python3 tools/check_flashcards.py flashcards/<level>`

## Steps

Repeat steps 2–7 once per card, running the checker between cards; each card changes what comes next.

1. **Read the arguments:** count (default 1), level (default `b1`), focus (optional, free text).

2. **Run the checker and read its `NEXT CARD` block.** It names the allowed functions, the allowed grammar points (lowest `order` first) and the fresh patterns.
   - No focus: take one allowed function and the first allowed grammar point. Pick another allowed grammar point only when it fits the function clearly better.
   - Focus: map it to the matching function or grammar ID in the curriculum, put `focus: <the user's words>` in the front matter, and use it. Fill the other slot (function or grammar) from the `NEXT CARD` list.
   Done when function and grammar IDs are chosen.

3. **Pick 8 patterns: 6 fresh + 2 review.**
   - Fresh = from the checker's fresh list, at least 4 of them from the chosen function.
   - Review = 2 patterns already used, preferably from cards ≥3 numbers back, that fit the scene.
   - In the card you may fill a pattern's `…` slot or adapt it lightly to the scene (e.g. "Ik heb last van …" → "Ik heb last van het lawaai."). Keep its ID.
   - Missing an everyday sentence the scene really needs? Add it to `curriculum.csv` first, as a new row under the right function (next free number, `core` only when it's one of the most frequent sentences in daily life, otherwise `extra`). Then use its ID.
   - English cue = natural English that forces the Dutch target without giving away word order.
   Done when all 8 IDs are chosen.

4. **Write the grammar point** (see the grammar ID's `kb_ref`): 4–5 forms of the structure with a short example each, 6 transformation examples with answers (vary tense, modal, inversion, bijzin), and 8–12 everyday verbs. Done when every example uses only everyday words.

5. **Write the scene:** who the AI plays (name, role, attitude), who the learner is, a concrete goal, and one surprise a real person would bring. Set it in a real place type (bakkerij, huisarts, gemeente, NS-balie, werk, buren, sportclub …) that suits the function. Done when the goal has a clear end state, e.g. "an agreed time".

6. **Assemble the card** from `card-template.md`. Copy the `INSTRUCTIONS FOR THE AI` block **verbatim**; it is the tested session format. Front matter: `function` and `grammar` start with their IDs. PATTERNS table: first column = pattern IDs. Title and section labels in Dutch.

7. **Check.** Run the checker. Fix every ERROR. Treat warnings as errors, except the R4/R5 `[focus]` warnings the focus causes. Done when the result is `PASS`.

8. **Report** to the user: a table of the new cards (number, title, function, grammar, scene, focus) and the checker's coverage lines. Leave committing to the user.

## Rules the checker enforces

Material per card = 8 pattern IDs + function + grammar + scene.
- **R1:** 8 patterns, all valid curriculum IDs (not `skip`).
- **R2:** ≥6 fresh, ≤2 review. Fresh = a core pattern among the least used (so every core pattern is used once before any is used twice). Extra patterns become fresh only after all core patterns are used.
- **R3:** overlap with every other card below 60%.
- **R4 / R5:** function and grammar are among the least-used core ones (round-robin). A `focus:` card is exempt, with a warning.
- Warnings: a repeated function + grammar pair, fewer than 4 fresh patterns from the card's own function, card text far from the curriculum text for an ID.
