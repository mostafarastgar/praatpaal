---
kb: praatpaal-b1
file: README
title: B1 Dutch — structured knowledge base for an AI conversation tutor
format: "Markdown with YAML front matter + CSV for list data. One concept per heading, stable IDs (F1…, P1…, V1…, numbered grammar sections)."
---

# B1 knowledge base

## Purpose
Reference data for an AI that helps a learner (around B1) build **fluent daily conversation in Dutch**: grammar rules and forms, phrases by communicative function, expressions, vocabulary, example sentences and conversation prompts. It's a general B1 collection and isn't tied to any one textbook; material from more sources can be added to the same files.

## Files

| file | what's inside | use it when … |
|---|---|---|
| `01-grammar-verbs.md` | Presens, perfectum ('t ex-kofschip rule, zijn-verbs, participles without ge-), imperfectum (regular + irregular), plusquamperfectum, separable / non-separable verbs, reflexive verbs, giving instructions (4 politeness levels), modal verbs (all forms), verb + (te +) infinitive, *zijn aan het* / *zitten te*, *om … te*, *zou(den)* (polite / unreal / wish / advice), passive (all tenses) | correcting verb forms, explaining a tense |
| `02-grammar-sentences.md` | Word order (V2, inversion, questions, T-M-P), conjunctions (function table), indirect speech and indirect questions, relative clauses (die/dat/waar+prep/prep+wie) | correcting word order, building complex sentences |
| `03-grammar-words.md` | Comparative and superlative (+ irregulars, *even … als*, *hoe … hoe*), referring words hij/hem/het/ze, er/daar + prep., *waar* + prep. questions, die/dat short answers, the full list of fixed prepositions | everyday precision: prepositions, short answers |
| `04-phrasebook.md` | **F1–F12 communicative functions**: work/study, personal situation, neighbourhood, complaining + responding, opinions, discussing (agree, disagree, interrupt, clarify), phone calls (informal/formal, caller/receiver), emotions (10 categories), weather small talk, making plans, describing a picture, politeness ladder | **role-plays and real-life situations: the core of daily conversation** |
| `05-conversation-prompts.md` | **P0–P12**: speaking questions (≈300), tagged by target grammar, plus topic discussions and role-play scenarios | generating practice conversations |
| `06-vocabulary-themes.md` | **V1–V10** vocabulary by topic: neighbourhood, provinces, compass directions, seasons, weather, media, politics, art, energy, daily-life chunks, definition exercises | vocabulary work, topic-based chats |
| `data/irregular-verbs.csv` | 164 irregular verbs: infinitive, past sg/pl, participle, auxiliary (hebben/zijn) | look-ups and drills |
| `data/verbs-with-fixed-preposition.csv` | 109 fixed verb/adjective/noun + preposition combinations, with core, preposition(s), reflexive flag, pattern type | look-ups and drills |
| `data/reflexive-verbs.csv` | 37 reflexive verbs with preposition and an example sentence where one exists | look-ups and drills |
| `curriculum.csv` | **Index of everything the flashcards must cover**: every item of this knowledge base has one row with a stable ID and priority `core` / `extra` / `skip`: functions (`F1`), grammar points (`G1.5`), phrases (`F4-03`), grammar drills (`G1.5-02`), verbs (`IV-`, `PV-`, `RV-`), conversation questions (`P0-01`), words and chunks (`V1-01`), scenarios (`S-01`). `parent` links an item to its function, grammar point or theme. | creating flashcards (read by `tools/check_flashcards.py`) |

## Conventions (for the AI)
- Dutch example text is plain; added English glosses and explanations are marked **EN:**, **AI note**, or "AI-derived".
- Register tags in the phrasebook: **[I]** informal (je/jij), **[F]** formal (u), **[N]** neutral.
- `…` = slot to fill in a sentence pattern.

## Suggested tutoring approach (AI note)
1. **Situation first:** pick a function from `04` (e.g. F4 complaining to a neighbour) → role-play it → the learner must use the phrases in that table.
2. **Grammar in context:** each prompt block in `05` names its target structure. Ask one question at a time and expect a full sentence. If the target form is wrong, recast it correctly (*"Ah, je bent gisteren naar de markt gegaan!"*), then point to the rule in `01`–`03`.
3. **High-frequency error areas** at this level: verb at the end of a bijzin · inversion after a fronted element · *zijn* vs. *hebben* in the perfectum · separable verbs splitting · reflexive pronoun position · *er/daar + prep.* · *die* vs *dat* · *om … te* · *hij/hem* for *de*-word things · *toen / als / wanneer*.
4. **Politeness ladder** (F12): teach the learner to move up a level when talking to strangers or officials (*Zou u … willen …? / Kunt u me vertellen …?*).

## Adding material
Add new content to the matching file here, then run `python3 tools/build_curriculum.py b1` from the repo root. It gives every new item a curriculum row (existing IDs never change). `python3 tools/build_curriculum.py b1 --check` confirms that nothing here is missing from the curriculum. Only items with a curriculum row reach the flashcards.
