#!/usr/bin/env python3
"""Check flashcards against the curriculum: overlap, even coverage, and what comes next.

Usage:  python3 tools/check_flashcards.py flashcards/b1
        (the curriculum is read from knowledge-base/<level>/curriculum.csv)

A card is identified by its front matter (`function: F4 …`, `grammar: G1.5 …`, `scene: …`,
optional `focus: …`) and by its tables: every table row whose first cell is a curriculum ID
counts. A card has four item slots:

  slot      curriculum type   per card   min fresh   source in the knowledge base
  pattern   pattern           8          6           04-phrasebook + daily-life phrases
  verb      verb              6          4           data/*.csv (irregular, fixed preposition, reflexive)
  question  question          4          3           05-conversation-prompts
  word      word              8          6           06-vocabulary-themes

Rules — errors make the exit code 1:
  R1  each slot has exactly its count of items; every ID exists and is not `skip`
  R2  each slot has at least its minimum of fresh items
      fresh = a core item used least so far (so every core item is used once before any
              is used twice); an extra item only once every core item of its pool is used
  R3  overlap with any other card stays below 60% (all items + function + grammar + scene)
  R4  function is a core function used least so far   (skipped when `focus:` is set)
  R5  grammar is a core grammar point used least so far (skipped when `focus:` is set)
  R6  questions belong to the card's grammar point or function (the question's `parent`);
      freshness for questions is counted inside that group.
      If neither group has questions, any question is allowed.
Warnings: function + grammar pair repeated; fewer than 4 fresh patterns from the card's
function; card text far from the curriculum text for an ID (wrong ID?).
Standard library only.
"""
import csv
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

SLOTS = {  # type: (count per card, minimum fresh)
    "pattern": (8, 6),
    "verb": (6, 4),
    "question": (4, 3),
    "word": (8, 6),
}
MAX_OVERLAP = 0.60


def norm(text):
    return " ".join(re.sub(r"[^\w' ]+", " ", text.lower()).split())


def load_curriculum(level):
    path = Path("knowledge-base") / level / "curriculum.csv"
    with path.open(encoding="utf-8") as f:
        return {row["id"]: row for row in csv.DictReader(f)}


def parse_card(path, cur):
    text = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    items = {t: [] for t in SLOTS}  # type -> [(id, [other cells])]
    unknown = []
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        first = cells[0]
        if first in cur and cur[first]["type"] in SLOTS:
            items[cur[first]["type"]].append((first, cells[1:]))
        elif re.fullmatch(r"(F\d+|P\d+[A-Za-z]?|V\d+)-\d+|(IV|PV|RV)-\d+", first):
            unknown.append(first)
    return {
        "file": path.name,
        "id": meta.get("id", path.stem),
        "function": meta.get("function", "").split(" ")[0],
        "grammar": meta.get("grammar", "").split(" ")[0],
        "scene": norm(meta.get("scene", "")),
        "focus": meta.get("focus", ""),
        "items": items,
        "unknown": unknown,
        "ids": [i for t in SLOTS for i, _ in items[t]],
    }


def matches(cell, target):
    """Card text is close enough to the curriculum text (lightly adapted, shortened or filled in)."""
    a, b = norm(cell), norm(target)
    head = norm(re.split(r" – |\(", target)[0])
    if len(a) >= 4 and (a in b or (head and head in a)):
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.5


def overlap(a, b):
    shared = len(set(a["ids"]) & set(b["ids"]))
    shared += sum(a[f] == b[f] and a[f] != "" for f in ("function", "grammar", "scene"))
    return shared / (max(len(a["ids"]), len(b["ids"])) + 3)


def least_used(ids, counts):
    if not ids:
        return 0, []
    low = min(counts[i] for i in ids)
    return low, [i for i in ids if counts[i] == low]


def main(folder):
    level = Path(folder).name
    cur = load_curriculum(level)

    def ids_of(t, prio=None, parent=None):
        return [i for i, r in cur.items() if r["type"] == t
                and (prio is None or r["priority"] == prio)
                and (parent is None or r["parent"] == parent)]

    core_f, core_g = ids_of("function", "core"), ids_of("grammar", "core")
    order = lambda g: int(cur[g]["order"] or 99)
    q_groups = {r["parent"] for r in cur.values() if r["type"] == "question" and r["priority"] == "core"}

    def pool(t, group=None):
        """(core ids, extra ids) of a slot; questions are pooled per parent group."""
        return ids_of(t, "core", group), ids_of(t, "extra", group)

    def fresh(pid, used, group=None):
        core, extra = pool(cur[pid]["type"], group)
        low, _ = least_used(core, used)
        if pid in core:
            return used[pid] == low
        return pid in extra and low >= 1 and used[pid] == 0

    def question_groups(function, grammar):
        return [g for g in (grammar, function) if g in q_groups]

    cards = [parse_card(p, cur) for p in sorted(Path(folder).glob("card-*.md"))]
    used = Counter()  # uses of every curriculum ID by earlier cards
    errors, warnings, pairs = [], [], set()

    for i, c in enumerate(cards):
        name = c["file"]
        for bad in c["unknown"]:
            errors.append(f"{name}: R1 ID {bad} is not in the curriculum")
        for field in ("function", "grammar"):
            if c[field] not in cur or cur[c[field]]["type"] != field:
                errors.append(f"{name}: front matter {field} '{c[field]}' is not a curriculum {field} ID")
        groups = question_groups(c["function"], c["grammar"])
        c["fresh"] = {}

        for t, (count, min_fresh) in SLOTS.items():
            rows = c["items"][t]
            # R1
            if len(rows) != count:
                errors.append(f"{name}: R1 has {len(rows)} {t}s, needs {count}")
            for pid, cells in rows:
                if cur[pid]["priority"] == "skip":
                    errors.append(f"{name}: R1 {pid} is marked skip")
                elif cells and not any(matches(x, cur[pid]["nl"]) for x in cells):
                    warnings.append(f"{name}: {pid} text is far from the curriculum '{cur[pid]['nl'][:50]}' (wrong ID?)")
            # R6 + R2
            fresh_ids = []
            for pid, _ in rows:
                group = None
                if t == "question":
                    group = cur[pid]["parent"]
                    if groups and group not in groups:
                        errors.append(f"{name}: R6 question {pid} belongs to {group}, not to {' or '.join(groups)}")
                        continue
                if fresh(pid, used, group):
                    fresh_ids.append(pid)
            if rows and len(fresh_ids) < min_fresh:
                review = [p for p, _ in rows if p not in fresh_ids]
                errors.append(f"{name}: R2 only {len(fresh_ids)} fresh {t}s (needs {min_fresh}); review/not allowed: {review}")
            c["fresh"][t] = len(fresh_ids)
            if t == "pattern":
                own = [p for p in fresh_ids if cur[p]["parent"] == c["function"]]
                if len(own) < 4:
                    warnings.append(f"{name}: only {len(own)} fresh patterns belong to {c['function']}")

        # R3 overlap
        for other in cards[:i]:
            ov = overlap(c, other)
            if ov >= MAX_OVERLAP:
                errors.append(f"{name}: R3 {ov:.0%} overlap with {other['file']}")

        # R4 / R5 round-robin
        for field, ids, rule in (("function", core_f, "R4"), ("grammar", core_g, "R5")):
            low, allowed = least_used(ids, used)
            if c[field] in cur and used[c[field]] != low:
                msg = f"{name}: {rule} {field} {c[field]} used {used[c[field]]}× but least-used is {low}× ({', '.join(allowed[:6])}…)"
                (warnings if c["focus"] else errors).append(msg + (" [focus]" if c["focus"] else ""))
        pair = (c["function"], c["grammar"])
        if pair in pairs:
            warnings.append(f"{name}: function+grammar {pair} already used")
        pairs.add(pair)

        used.update(c["ids"] + [c["function"], c["grammar"]])

    # ---- report
    def cov(ids):
        if not ids:
            return "-"
        done = sum(used[i] > 0 for i in ids)
        return f"{done}/{len(ids)} ({done / len(ids):.0%}), uses per item {min(used[i] for i in ids)}–{max(used[i] for i in ids)}"

    print(f"Level {level}: {len(cards)} cards\n")
    print("Coverage (core):")
    print(f"  functions  {cov(core_f)}")
    print(f"  grammar    {cov(core_g)}")
    for t in SLOTS:
        core, extra = pool(t)
        print(f"  {t + 's':10} {cov(core)}   (extra used: {sum(used[i] > 0 for i in extra)}/{len(extra)})")
    print("\nCards:")
    for c in cards:
        fr = " ".join(f"{t[0]}={c['fresh'].get(t, 0)}/{len(c['items'][t])}" for t in SLOTS)
        print(f"  {c['id']:8} {c['function']:4} {c['grammar']:6} fresh {fr}  {c['scene']}{'  [focus]' if c['focus'] else ''}")

    def fresh_list(t, group=None, limit=None):
        core, extra = pool(t, group)
        low, open_ = least_used(core, used)
        if low >= 1:  # all core used at least once: unused extras are fresh too
            open_ += [p for p in extra if used[p] == 0]
        return open_[:limit] if limit else open_

    def show(ids):
        return "; ".join(f"{p} {cur[p]['nl']}" for p in ids)

    _, next_f = least_used(core_f, used)
    _, next_g = least_used(core_g, used)
    next_g.sort(key=order)
    print("\nNEXT CARD (no focus):")
    print("  function: one of " + ", ".join(f"{f} ({cur[f]['nl']})" for f in next_f))
    print(f"  grammar:  {next_g[0]} ({cur[next_g[0]]['nl']}); allowed: {', '.join(next_g)}")

    open_p = fresh_list("pattern")
    print(f"  patterns — pick 8: ≥6 fresh, ≥4 of them from the chosen function. Fresh ({len(open_p)}):")
    for f in next_f:
        ids = [p for p in open_p if cur[p]["parent"] == f]
        if ids:
            print(f"    {f}: {show(ids)}")
    others = sorted({cur[p]["parent"] for p in open_p if cur[p]["parent"] not in next_f}, key=lambda x: int(x[1:]))
    if others:
        print(f"    other functions: {', '.join(others)}")

    open_v = fresh_list("verb")
    print(f"  verbs — pick 6: ≥4 fresh; prefer verbs that fit the grammar point. Fresh ({len(open_v)}):")
    for kind in ("irregular", "preposition", "reflexive"):
        ids = [p for p in open_v if cur[p]["parent"] == kind]
        if ids:
            print(f"    {kind}: {show(ids)}")

    print("  questions — pick 4, all from ONE group: the chosen grammar point's or the chosen function's. ≥3 fresh:")
    for g in [x for x in next_g if x in q_groups] + [f for f in next_f if f in q_groups]:
        ids = fresh_list("question", g, 8)
        print(f"    {g} ({cur[g]['nl']}): {show(ids)}")
    if not any(x in q_groups for x in next_g + next_f):
        print(f"    (no group for these; any question) {show(fresh_list('question', None, 8))}")

    open_w = fresh_list("word")
    print(f"  words — pick 8 that fit the scene: ≥6 fresh. Fresh ({len(open_w)}):")
    for sec in sorted({cur[p]["parent"] for p in open_w}, key=lambda x: int(x[1:])):
        print(f"    {sec}: {show([p for p in open_w if cur[p]['parent'] == sec])}")
    print("  review items (any slot): any already-used ID, preferably from cards ≥3 numbers back")

    for w in warnings:
        print(f"WARNING {w}")
    for e in errors:
        print(f"ERROR {e}")
    print("\nRESULT:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "flashcards/b1"))
