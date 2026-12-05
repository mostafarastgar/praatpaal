---
name: create-flashcards
description: Create new daily speaking flashcards for a level (default B1) from the curriculum, with even coverage and no repeats enforced by the checker.
disable-model-invocation: true
argument-hint: "[count] [level] [optional focus, e.g. 'telefoneren' or 'perfectum']"
---

# Create flashcards

A **card** is one self-contained 25-minute speaking session the learner pastes into a free AI chat. The learner is A2 → B1. The target is **spoken fluency and accuracy with everyday words**: high-frequency sentences in the right tense and word order, said fast to a native speaker.

**The checker chooses what a card covers; you write it.** Even coverage comes from the curriculum and the checker's round-robin rules, never from your own selection.

Paths (level `b1` unless the arguments name another):
- curriculum: `knowledge-base/<level>/curriculum.csv`. The index of everything a card may use, with priority `core` / `extra` / `skip`:
  - functions `F…` and grammar points `G…` (with teaching `order`)
  - patterns `F…-NN`: everyday phrases (phrasebook + daily life)
  - verbs `IV-NNN` (irregular), `PV-NNN` (fixed preposition), `RV-NNN` (reflexive), from `data/*.csv`
  - questions `P…-NN`: conversation questions from `05-conversation-prompts.md`; `parent` = the grammar point or function they train
  - words `V…-NN`: words and chunks from `06-vocabulary-themes.md`; `parent` = the vocabulary theme
- knowledge base: `knowledge-base/<level>/` (the curriculum's `kb_ref` column points into it)
- cards: `flashcards/<level>/card-NNN-<slug>.md`
- template: [`card-template.md`](card-template.md)
- checker: `python3 tools/check_flashcards.py flashcards/<level>`

## Steps

Repeat steps 2–8 once per card, running the checker between cards; each card changes what comes next.

1. **Read the arguments:** count (default 1), level (default `b1`), focus (optional, free text).

2. **Run the checker and read its `NEXT CARD` block.** It lists the allowed functions, the allowed grammar points (lowest `order` first) and the fresh items for every slot.
   - No focus: take one allowed function and the first allowed grammar point. Pick another allowed grammar point only when it fits the function clearly better.
   - Focus: map it to the matching function or grammar ID in the curriculum, put `focus: <the user's words>` in the front matter, and use it. Fill the other slot (function or grammar) from the `NEXT CARD` list.
   Done when function and grammar IDs are chosen.

3. **Pick the items.** Use IDs from the `NEXT CARD` lists. Review = an ID already used, preferably from cards ≥3 numbers back.
   - **8 patterns:** ≥6 fresh, ≥4 of them from the chosen function, the rest review.
   - **6 verbs:** ≥4 fresh. Prefer verbs that suit the grammar point (irregular for tenses, `RV` for reflexive, `PV` for prepositions) and the scene.
   - **4 questions:** all from one group, the chosen grammar point's or the chosen function's; ≥3 fresh. If neither has a group, the checker lists any fresh questions.
   - **8 words:** ≥6 fresh, chosen so the scene can use them. Let the words help pick the scene.
   - You may fill a `…` slot or adapt an item lightly to the scene (e.g. "Ik heb last van …" → "Ik heb last van het lawaai."). Keep its ID.
   - Missing an everyday sentence the scene really needs? Add it to `curriculum.csv` first, as a new pattern row under the right function (next free number, `core` only when it's one of the most frequent sentences in daily life, otherwise `extra`). Then use its ID.
   - English cue for a pattern = natural English that forces the Dutch target without giving away word order.
   Done when all 26 IDs are chosen.

4. **Write the grammar point** (see the grammar ID's `kb_ref`): 4–5 forms of the structure with a short example each, and 6 transformation examples with answers (vary tense, modal, inversion, bijzin). Done when every example uses only everyday words.

5. **Write the verb rows:** the verb as in the curriculum and one key form or a short everyday example (look it up in the `kb_ref` CSV: imperfectum and participium with hebben/zijn for `IV`, the preposition for `PV`/`RV`). Done when every example is correct Dutch.

6. **Write the scene:** who the AI plays (name, role, attitude), who the learner is, a concrete goal, and one surprise a real person would bring. Set it in a real place type (bakkerij, huisarts, gemeente, NS-balie, werk, buren, sportclub …) that suits the function and lets the 8 words come up. Done when the goal has a clear end state, e.g. "an agreed time".

7. **Assemble the card** from `card-template.md`. Copy the `INSTRUCTIONS FOR THE AI` block **verbatim**; it is the tested session format. Front matter: `function` and `grammar` start with their IDs. Every table's first column holds the curriculum IDs. Title and section labels in Dutch.

8. **Check.** Run the checker. Fix every ERROR. Treat warnings as errors, except the R4/R5 `[focus]` warnings the focus causes. Done when the result is `PASS`.

9. **Report** to the user: a table of the new cards (number, title, function, grammar, scene, focus) and the checker's coverage lines. Leave committing to the user.

## Rules the checker enforces

Material per card = 8 patterns + 6 verbs + 4 questions + 8 words + function + grammar + scene.
- **R1:** exact counts per slot, all valid curriculum IDs (not `skip`).
- **R2:** enough fresh items per slot (patterns ≥6, verbs ≥4, questions ≥3, words ≥6). Fresh = a core item among the least used, so every core item is used once before any is used twice. Extra items become fresh only after all core items of their pool are used.
- **R3:** overlap with every other card below 60%.
- **R4 / R5:** function and grammar are among the least-used core ones (round-robin). A `focus:` card is exempt, with a warning.
- **R6:** questions belong to the card's grammar point or function; freshness is counted per group.
- Warnings: a repeated function + grammar pair, fewer than 4 fresh patterns from the card's own function, card text far from the curriculum text for an ID.
