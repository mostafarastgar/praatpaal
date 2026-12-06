# praatpaal

A free daily speaking trainer for Dutch, from **A2 to fluent B1**.

The goal is not to know many words. It's to say **everyday sentences quickly, in the right tense and word order**, when you're talking to a native speaker. Things like *Ik ben het met je eens*, *Zet de tv uit*, *Kan ik pinnen?*, *Ik heb last van …*.

Each **card** is one 30-minute speaking session. You paste it into any free AI chat (Claude, ChatGPT …) and the AI becomes your coach. No apps, no subscriptions, no cost.

---

## Daily use

### 1. Pick today's card
Cards are in [`flashcards/b1/`](flashcards/b1/), numbered in order. Do them one per day (about 5 per week), starting at `card-001`.

### 2. Start the session
1. Open the card, click **Raw**, and copy **everything from `## INSTRUCTIONS FOR THE AI` downwards**. Paste the text itself, not a link: with a link the AI treats the card as a document to discuss and doesn't follow it. The small header block above it is for the tools, not for the AI.
2. If you did a session before, paste your **error note** from that session into the last section of the card, `MY ERROR NOTE FROM LAST SESSION`.
3. Open a **new chat** in a free AI app and paste it. The AI starts straight away.

### 3. Do the session (about 30 minutes)
Every step starts with a short **recap**: 2–3 easy example sentences that you read aloud slowly. Then the exercises go from easy to harder. The AI is told to speak slowly and simply (A2–B1), to be patient, to wait for your answer, and to go through all 6 steps without stopping.

| step | what you do | trains |
|---|---|---|
| 1. Warm-up | The AI gives 8 English sentences; you say them in Dutch | quick recall |
| 2. Grammar gym | 6 drill sentences to change (tense, word order, polite form), then 6 verbs from the card in short answers | accuracy, verb forms |
| 3. Gesprek | 4 conversation questions, each with one follow-up | talking about yourself |
| 4. City scene | A role-play with a "real" Dutch person: neighbour, GP, shop, NS desk …, often based on a ready-made scenario, using the card's 8 words | fluency under pressure |
| 5. Listening | A short text, 2 questions, then read it aloud twice (shadowing) | listening + pronunciation |
| 6. Debrief | At most 3 corrections, 1 compliment, and your **error note** | fixing your real mistakes |

Tips:
- **Speak, don't type.** Use your phone keyboard's microphone with the keyboard set to Dutch (free on iOS and Android). Saying it out loud is the whole point.
- Use the chat's **read-aloud** button to hear the AI's Dutch. Voices differ per app; try a few and keep the one that sounds most natural to you.
- Answer in **full sentences**, even when you're not sure. Mistakes are fine; the debrief fixes them.
- The AI doesn't correct you during the conversation, on purpose. Keep talking.
- If the AI stops halfway or asks "Wil je meer?", type `Ga door met de volgende stap.` In voice mode, ask it to speak slower if it rushes: `Praat alsjeblieft langzamer.`

### 4. Keep your error note
At the end, the AI writes a 3-line **error note** in a code block. Save it (a notes app is fine) and paste it into the next card. The next session then rechecks those points. That's the whole memory system.

### 5. Once a week: real life
Use a sentence from this week's cards **for real**: at the bakery, the NS desk, with a neighbour or a colleague. Then tell the AI how it went, in Dutch.

---

## Generating new cards

Cards are generated with [Claude Code](https://claude.com/claude-code) in this repo. Claude writes the card; a script decides what it must cover, so the cards stay varied and cover everything evenly.

### Generate
Open Claude Code in this folder and run:

```
/create-flashcards [count] [level] [focus]
```

| example | result |
|---|---|
| `/create-flashcards` | 1 new B1 card, topic chosen automatically |
| `/create-flashcards 5` | the next 5 B1 cards |
| `/create-flashcards 3 b1 telefoneren` | 3 cards focused on phone calls |
| `/create-flashcards 2 b1 huisarts` | 2 cards for a GP visit (e.g. when you have an appointment coming up) |

**Focus** is optional. Leave it out and the topics are chosen automatically. Add it when something real is coming up and you want to practise for it.

### How the cards stay varied and even
[`knowledge-base/b1/curriculum.csv`](knowledge-base/b1/curriculum.csv) is the index of the whole knowledge base: **every** phrase, example sentence, question, word, verb and role-play has a row with an ID and a priority (`core`, `extra` or `skip`):

| kind | IDs | from | per card |
|---|---|---|---|
| situations | `F1`–`F17` | phrasebook + daily life | 1 |
| grammar points | `G1.1` … | grammar files | 1 |
| everyday phrases | `F4-03` … | phrasebook + daily life | 8 (≥6 new) |
| grammar drills | `G1.5-02` … | example sentences in the grammar files | 6 (≥4 new), from the card's grammar point |
| verbs | `IV-…` irregular, `PV-…` with preposition, `RV-…` reflexive | verb lists | 6 (≥4 new) |
| conversation questions | `P0-01` … | conversation prompts, linked to a grammar point or situation | 4 (≥3 new) |
| words and chunks | `V1-01` … | vocabulary themes | 8 (≥6 new) |
| scenarios | `S-01` … | role-plays, dialogues and tasks | 1 when the situation has one |

The checker script enforces these rules:
- Each card has those counts, with enough **new** items; the rest are for review.
- **Round-robin:** no item, situation or grammar point is used twice until all core ones of its kind have been used once. `extra` items come after that.
- Drills match the card's grammar point, questions its grammar point or situation, the scenario its situation.
- A card overlaps **less than 60%** with any other card.

Run it yourself to see coverage and what the next card should use:

```bash
python3 tools/check_flashcards.py flashcards/b1
```

It prints coverage per kind (e.g. `verbs 6/143 (4%)`), a list of every card, the **NEXT CARD** suggestion and `PASS` or `FAIL`. Plain Python 3, nothing to install.

### Adding your own material
Put new material in the knowledge-base files (a phrase in the phrasebook, a question in the conversation prompts, a verb in `data/` …), then sync the curriculum:

```bash
python3 tools/build_curriculum.py b1
```

It adds a row for every new item with the next free ID (existing IDs never change) and a default priority; set `core` by hand for very common items. To check that nothing in the knowledge base is missing from the curriculum:

```bash
python3 tools/build_curriculum.py b1 --check
```

A single everyday phrase (something you heard at work, say) can also go straight into `curriculum.csv` as a new pattern row under the right situation.

---

## Repository layout

```
praatpaal/
├── flashcards/
│   └── b1/                    daily cards: card-001-….md, card-002-….md, …
├── knowledge-base/
│   └── b1/
│       ├── curriculum.csv     index of everything the cards must cover (IDs + priorities)
│       ├── 01–06 *.md         grammar, phrasebook, conversation prompts, vocabulary
│       ├── data/*.csv         irregular verbs, verbs with fixed prepositions, reflexive verbs
│       └── README.md          sources and how the knowledge base is organised
├── tools/
│   ├── build_curriculum.py    keeps curriculum.csv in sync with the knowledge base
│   └── check_flashcards.py    overlap + coverage checker
└── .claude/skills/
    └── create-flashcards/     the /create-flashcards skill + card template
```

Levels are folders (`b1/`), so `b2/` can be added next to it later.

## Sources
The B1 knowledge base is a general collection of B1 Dutch grammar, everyday phrases, conversation prompts and vocabulary. See [`knowledge-base/b1/README.md`](knowledge-base/b1/README.md) for how it is organised.
