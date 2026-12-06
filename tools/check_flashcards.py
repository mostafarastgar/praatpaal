#!/usr/bin/env python3
"""Check flashcards against the curriculum: overlap, even coverage, and what comes next.

Usage:  python3 tools/check_flashcards.py flashcards/b1
        python3 tools/check_flashcards.py flashcards/b1 --function F7 --grammar G1.2
            (the second form lists the fresh items for that function + grammar choice)
        The curriculum is read from knowledge-base/<level>/curriculum.csv.

A card is identified by its front matter (`function: F4 …`, `grammar: G1.5 …`, `scene: …`,
optional `focus: …`) and by its tables: every table row whose first cell is a curriculum ID
counts. Item slots per card:

  slot      per card   min fresh   taken from                         source in the knowledge base
  pattern   8          6           any function (≥4 from the card's)  04-phrasebook + daily-life phrases
  drill     6          4           the card's grammar point           01–03 grammar examples
  verb      6          4           any                                data/*.csv
  question  4          3           the card's grammar point or function   05-conversation-prompts
  word      8          6           any                                06-vocabulary-themes
  scenario  1 or 0     1           the card's function (1 if it has any, else 0)   04 + 05 role-plays and tasks

Rules — errors make the exit code 1:
  R1  each slot has exactly its count of items; every ID exists and is not `skip`
  R2  each slot has at least its minimum of fresh items
      fresh = a core item used least so far (so every core item is used once before any is
              used twice); an extra item only once every core item of its pool is used.
              When fewer least-used items are left than the slot's minimum, the next tier
              (items used once more, or unused extras) counts as fresh too.
      Grouped slots (drill, question, scenario) count freshness inside their group.
      A pattern of the card's own function is also fresh when it is least used within
      that function (so a function keeps fresh patterns while other functions' are unused).
  R3  overlap with any other card stays below 60% (all items + function + grammar + scene)
  R4  function is a core function used least so far   (skipped when `focus:` is set)
  R5  grammar is a core grammar point used least so far (skipped when `focus:` is set)
  R6  grouped items belong to the card's group (see table). If that group has no items,
      any item of the type is allowed (scenario: none is needed).
Warnings: function + grammar pair repeated; fewer than 4 fresh patterns from the card's
function (or fewer than it has fresh); card text far from the curriculum text for an ID (wrong ID?).
Standard library only.
"""
import csv
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

# type: (count per card, minimum fresh, group the items must come from)
SLOTS = {
    "pattern": (8, 6, None),
    "drill": (6, 4, ("grammar",)),
    "verb": (6, 4, None),
    "question": (4, 3, ("grammar", "function")),
    "word": (8, 6, None),
    "scenario": (1, 1, ("function",)),
}
MAX_OVERLAP = 0.60
ID_SHAPE = re.compile(r"(F\d+|P\d+[A-Za-z]?|V\d+|G\d+(\.\d+)?|IV|PV|RV|S)-\d+")


def norm(text):
    return " ".join(re.sub(r"[^\w' ]+", " ", text.lower()).split())


def matches(cell, target):
    """Card text is close enough to the curriculum text (lightly adapted, shortened or filled in)."""
    a, b = norm(cell), norm(target)
    head = norm(re.split(r" – |\(|:", target)[0])
    if len(a) >= 4 and (a in b or (head and head in a)):
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.5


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
        elif ID_SHAPE.fullmatch(first):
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


def overlap(a, b):
    shared = len(set(a["ids"]) & set(b["ids"]))
    shared += sum(a[f] == b[f] and a[f] != "" for f in ("function", "grammar", "scene"))
    return shared / (max(len(a["ids"]), len(b["ids"])) + 3)


def least_used(ids, counts):
    if not ids:
        return 0, []
    low = min(counts[i] for i in ids)
    return low, [i for i in ids if counts[i] == low]


def main(folder, want_function=None, want_grammar=None):
    level = Path(folder).name
    cur = load_curriculum(level)

    def ids_of(t, prio=None, parent=None):
        return [i for i, r in cur.items() if r["type"] == t
                and (prio is None or r["priority"] == prio)
                and (parent is None or r["parent"] == parent)]

    core_f, core_g = ids_of("function", "core"), ids_of("grammar", "core")
    order = lambda g: int(cur[g]["order"] or 99)
    has_items = {(r["type"], r["parent"]) for r in cur.values() if r["priority"] in ("core", "extra")}

    def pool(t, group=None):
        return ids_of(t, "core", group), ids_of(t, "extra", group)

    def fresh(pid, used, group=None, need=0):
        core, extra = pool(cur[pid]["type"], group)
        low, tier = least_used(core, used)
        top = low + 1 if len(tier) < need else low  # nearly empty tier: the next one counts too
        if pid in core:
            return low <= used[pid] <= top
        return pid in extra and top >= 1 and used[pid] == 0

    def groups_for(t, function, grammar):
        """The groups a grouped slot must draw from for this card; [] = any group allowed."""
        spec = SLOTS[t][2]
        if not spec:
            return None
        chosen = {"function": function, "grammar": grammar}
        return [chosen[g] for g in spec if (t, chosen[g]) in has_items]

    def count_for(t, function, grammar):
        groups = groups_for(t, function, grammar)
        if t == "scenario":
            return 1 if groups else 0
        if groups:  # a small group caps the count (e.g. a grammar point with only 5 drills)
            size = max(len([i for i in ids_of(t, parent=g) if cur[i]["priority"] != "skip"]) for g in groups)
            return min(SLOTS[t][0], size)
        return SLOTS[t][0]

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
        c["fresh"] = {}

        for t, (_, min_fresh, spec) in SLOTS.items():
            rows = c["items"][t]
            count = count_for(t, c["function"], c["grammar"])
            groups = groups_for(t, c["function"], c["grammar"])
            # R1
            if len(rows) != count:
                errors.append(f"{name}: R1 has {len(rows)} {t}s, needs {count}")
            for pid, cells in rows:
                if cur[pid]["priority"] == "skip":
                    errors.append(f"{name}: R1 {pid} is marked skip")
                elif cells and not any(matches(x, cur[pid]["nl"]) for x in cells):
                    warnings.append(f"{name}: {pid} text is far from the curriculum '{cur[pid]['nl'][:50]}' (wrong ID?)")
            # R6 + R2
            need = min(min_fresh, count)
            fresh_ids = []
            for pid, _ in rows:
                group = cur[pid]["parent"] if spec else None
                if groups and group not in groups:
                    errors.append(f"{name}: R6 {t} {pid} belongs to {group}, not to {' or '.join(groups)}")
                    continue
                own_fresh = t == "pattern" and cur[pid]["parent"] == c["function"] and fresh(pid, used, c["function"], 4)
                if fresh(pid, used, group, need) or own_fresh:
                    fresh_ids.append(pid)
            for g in {cur[p]["parent"] if spec else None for p, _ in rows}:
                low, tier = least_used(pool(t, g)[0], used)
                ids = [p for p, _ in rows]
                via_tier = [p for p in fresh_ids if (cur[p]["parent"] if spec else None) == g and used[p] > low
                            and not (t == "pattern" and cur[p]["parent"] == c["function"])]
                if len(tier) < need and via_tier:
                    left = [p for p in tier if p not in ids]
                    if left:
                        errors.append(f"{name}: R2 counts next-tier {t}s as fresh but leaves least-used {left} out")
            if rows and len(fresh_ids) < need:
                review = [p for p, _ in rows if p not in fresh_ids]
                errors.append(f"{name}: R2 only {len(fresh_ids)} fresh {t}s (needs {need}); review/not allowed: {review}")
            c["fresh"][t] = len(fresh_ids)
            if t == "pattern":
                own = [p for p in fresh_ids if cur[p]["parent"] == c["function"]]
                f_core, f_extra = pool("pattern", c["function"])
                available = [p for p in f_core + f_extra if fresh(p, used, None, 6) or fresh(p, used, c["function"], 4)]
                if len(own) < min(4, len(available)):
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
        open_ = [p for p in core + extra if fresh(p, used, group)]
        if not core:
            open_ = [p for p in extra if used[p] == 0]
        return open_[:limit] if limit else open_

    def show(ids, width=None):
        return "; ".join(f"{p} {cur[p]['nl'][:width] if width else cur[p]['nl']}" for p in ids)

    def tier_note(t, group=None):
        low, tier = least_used(pool(t, group)[0], used)
        if len(tier) < SLOTS[t][1]:
            print(f"    (only {len(tier)} least-used left: use them all; then any core {t} used {low + 1}× (or unused extra) counts as fresh too)")

    _, next_f = least_used(core_f, used)
    _, next_g = least_used(core_g, used)
    next_g.sort(key=order)
    fn = [want_function] if want_function else next_f
    gr = want_grammar or next_g[0]

    print("\nNEXT CARD" + (f" for {want_function or '?'} + {gr}:" if (want_function or want_grammar) else " (no focus):"))
    print("  function: one of " + ", ".join(f"{f} ({cur[f]['nl']})" for f in next_f))
    print(f"  grammar:  {next_g[0]} ({cur[next_g[0]]['nl']}); allowed: {', '.join(next_g)}")
    if not want_function or not want_grammar:
        print("  (after choosing, rerun with --function F… --grammar G… to list that choice's drills, questions and scenario)")

    open_p = fresh_list("pattern")
    print(f"  patterns — pick 8: ≥6 fresh, ≥4 of them from the chosen function. Fresh ({len(open_p)}):")
    for f in fn:
        ids = list(dict.fromkeys([p for p in open_p if cur[p]["parent"] == f] + fresh_list("pattern", f)))
        if ids:
            print(f"    {f}: {show(ids)}")
    others = sorted({cur[p]["parent"] for p in open_p if cur[p]["parent"] not in fn}, key=lambda x: int(x[1:]))
    if others:
        print(f"    other functions: {', '.join(others)}")
    tier_note("pattern")

    ids = fresh_list("drill", gr) if ("drill", gr) in has_items else fresh_list("drill", None, 12)
    print(f"  drills — pick 6 for the grammar gym, ≥4 fresh, from {gr if ('drill', gr) in has_items else 'any grammar point'}:")
    print(f"    {show(ids)}")
    if ("drill", gr) in has_items:
        tier_note("drill", gr)

    open_v = fresh_list("verb")
    print(f"  verbs — pick 6: ≥4 fresh; prefer verbs that fit the grammar point. Fresh ({len(open_v)}):")
    for kind in ("irregular", "preposition", "reflexive"):
        ids = [p for p in open_v if cur[p]["parent"] == kind]
        if ids:
            print(f"    {kind}: {show(ids)}")
    tier_note("verb")

    print("  questions — pick 4, all from ONE group: the grammar point's or the function's. ≥3 fresh:")
    shown = False
    for g in [gr] + fn:
        if ("question", g) in has_items:
            print(f"    {g} ({cur[g]['nl']}): {show(fresh_list('question', g, 10))}")
            shown = True
    if not shown:
        print(f"    (no group for this choice; any question) {show(fresh_list('question', None, 10))}")

    print("  scenario — required when the function has one (1, fresh, from that function):")
    any_s = False
    for f in fn:
        if ("scenario", f) in has_items:
            print(f"    {f}: {show(fresh_list('scenario', f), 110)}")
            any_s = True
    if not any_s:
        print("    none for this function: invent the scene")

    open_w = fresh_list("word")
    print(f"  words — pick 8 that fit the scene: ≥6 fresh. Fresh ({len(open_w)}):")
    for sec in sorted({cur[p]["parent"] for p in open_w}, key=lambda x: int(x[1:])):
        print(f"    {sec}: {show([p for p in open_w if cur[p]['parent'] == sec])}")
    tier_note("word")
    print("  review items (any slot): any already-used ID, preferably from cards ≥3 numbers back")

    for w in warnings:
        print(f"WARNING {w}")
    for e in errors:
        print(f"ERROR {e}")
    print("\nRESULT:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = lambda name: args[args.index(name) + 1] if name in args else None
    folder = next((a for a in args if not a.startswith("--") and a not in (opt("--function"), opt("--grammar"))),
                  "flashcards/b1")
    sys.exit(main(folder, opt("--function"), opt("--grammar")))
