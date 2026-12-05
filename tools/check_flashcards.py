#!/usr/bin/env python3
"""Check flashcards against the curriculum: overlap, even coverage, and what comes next.

Usage:  python3 tools/check_flashcards.py flashcards/b1
        (the curriculum is read from knowledge-base/<level>/curriculum.csv)

A card is identified by its front matter (`function: F4 …`, `grammar: G1.5 …`, optional
`focus: …`) and its PATTERNS table, whose first column holds curriculum pattern IDs.

Rules — errors make the exit code 1:
  R1  exactly 8 patterns, every ID exists in the curriculum and is not `skip`
  R2  at least 6 patterns are fresh, at most 2 are review
      fresh = a core pattern used least so far (unused while unused ones remain);
              an extra pattern only once every core pattern has been used
  R3  overlap with any other card stays below 60% (8 patterns + function + grammar + scene)
  R4  function is a core function used least so far   (skipped when `focus:` is set)
  R5  grammar is a core grammar point used least so far (skipped when `focus:` is set)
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

PATTERNS_PER_CARD = 8
MIN_FRESH = 6
MAX_OVERLAP = 0.60


def norm(text):
    return " ".join(re.sub(r"[^\w' ]+", " ", text.lower()).split())


def load_curriculum(level):
    path = Path("knowledge-base") / level / "curriculum.csv"
    with path.open(encoding="utf-8") as f:
        return {row["id"]: row for row in csv.DictReader(f)}


def parse_card(path):
    text = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    rows = []
    section = re.search(r"## PATTERNS.*?\n(.*?)(?:\n## |\Z)", text, re.S)
    if section:
        for row in section.group(1).splitlines():
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if len(cells) >= 3 and re.fullmatch(r"F\d+-\d+", cells[0]):
                rows.append((cells[0], cells[2]))
    return {
        "file": path.name,
        "id": meta.get("id", path.stem),
        "function": meta.get("function", "").split(" ")[0],
        "grammar": meta.get("grammar", "").split(" ")[0],
        "scene": norm(meta.get("scene", "")),
        "focus": meta.get("focus", ""),
        "rows": rows,
        "patterns": [r[0] for r in rows],
    }


def overlap(a, b):
    shared = len(set(a["patterns"]) & set(b["patterns"]))
    shared += sum(a[f] == b[f] and a[f] != "" for f in ("function", "grammar", "scene"))
    return shared / (max(len(a["patterns"]), len(b["patterns"])) + 3)


def least_used(ids, counts):
    low = min(counts[i] for i in ids)
    return low, [i for i in ids if counts[i] == low]


def main(folder):
    level = Path(folder).name
    cur = load_curriculum(level)
    core = lambda t: [i for i, r in cur.items() if r["type"] == t and r["priority"] == "core"]
    core_f, core_g, core_p = core("function"), core("grammar"), core("pattern")
    extra_p = [i for i, r in cur.items() if r["type"] == "pattern" and r["priority"] == "extra"]
    order = lambda g: int(cur[g]["order"] or 99)

    cards = [parse_card(p) for p in sorted(Path(folder).glob("card-*.md"))]
    used = Counter()  # uses of every curriculum ID by earlier cards
    errors, warnings, pairs = [], [], set()

    for i, c in enumerate(cards):
        name = c["file"]
        # R1
        if len(c["patterns"]) != PATTERNS_PER_CARD:
            errors.append(f"{name}: R1 has {len(c['patterns'])} patterns, needs {PATTERNS_PER_CARD}")
        for pid, text in c["rows"]:
            if pid not in cur or cur[pid]["priority"] == "skip":
                errors.append(f"{name}: R1 pattern ID {pid} is not a usable curriculum ID")
            elif SequenceMatcher(None, norm(text), norm(cur[pid]["nl"])).ratio() < 0.5:
                warnings.append(f"{name}: '{text}' is far from {pid} '{cur[pid]['nl']}' (wrong ID?)")
        for field, kind in (("function", "function"), ("grammar", "grammar")):
            if c[field] not in cur or cur[c[field]]["type"] != kind:
                errors.append(f"{name}: front matter {field} '{c[field]}' is not a curriculum {kind} ID")

        # R2 fresh vs review
        low_p, _ = least_used(core_p, used)
        def fresh(pid):
            if pid not in cur:
                return False
            if cur[pid]["priority"] == "core":
                return used[pid] == low_p
            return cur[pid]["priority"] == "extra" and low_p >= 1 and used[pid] == 0
        fresh_ids = [p for p in c["patterns"] if fresh(p)]
        review_ids = [p for p in c["patterns"] if p not in fresh_ids]
        if len(fresh_ids) < MIN_FRESH:
            errors.append(f"{name}: R2 only {len(fresh_ids)} fresh patterns; review/not-allowed: {review_ids}")
        own = [p for p in fresh_ids if cur.get(p, {}).get("parent") == c["function"]]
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

        c["fresh"], c["review"] = len(fresh_ids), len(review_ids)
        used.update(c["patterns"] + [c["function"], c["grammar"]])

    # ---- report
    def cov(ids):
        done = sum(used[i] > 0 for i in ids)
        spread = f"{min(used[i] for i in ids)}–{max(used[i] for i in ids)}" if ids else "-"
        return f"{done}/{len(ids)} ({done / len(ids):.0%}), uses per item {spread}"

    print(f"Level {level}: {len(cards)} cards\n")
    print("Coverage (core):")
    print(f"  functions  {cov(core_f)}")
    print(f"  grammar    {cov(core_g)}")
    print(f"  patterns   {cov(core_p)}")
    print(f"  extra patterns used: {sum(used[i] > 0 for i in extra_p)}/{len(extra_p)}\n")
    print("Cards:")
    for c in cards:
        print(f"  {c['id']:8} {c['function']:4} {c['grammar']:6} fresh={c.get('fresh')} review={c.get('review')}  {c['scene']}{'  [focus]' if c['focus'] else ''}")

    _, next_f = least_used(core_f, used)
    _, next_g = least_used(core_g, used)
    next_g.sort(key=order)
    low_p, open_p = least_used(core_p, used)
    print(f"\nNEXT CARD (no focus):")
    print("  function: one of " + ", ".join(f + " (" + cur[f]["nl"] + ")" for f in next_f))
    print(f"  grammar:  {next_g[0]} ({cur[next_g[0]]['nl']}); allowed: {', '.join(next_g)}")
    print(f"  fresh patterns: {len(open_p)} core patterns used {low_p}× — pick 6, at least 4 from the chosen function:")
    for f in next_f:
        ids = [p for p in open_p if cur[p]["parent"] == f]
        print(f"    {f}: " + "; ".join(f"{p} {cur[p]['nl']}" for p in ids))
    others = [p for p in open_p if cur[p]["parent"] not in next_f]
    print(f"    other functions: {len(others)} patterns ({', '.join(sorted({cur[p]['parent'] for p in others}, key=lambda x: int(x[1:])))})")
    print(f"  review patterns: any 2 used ones, preferably from cards ≥3 numbers back")

    for w in warnings:
        print(f"WARNING {w}")
    for e in errors:
        print(f"ERROR {e}")
    print("\nRESULT:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "flashcards/b1"))
