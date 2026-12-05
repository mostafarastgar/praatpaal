#!/usr/bin/env python3
"""Keep curriculum.csv in sync with the knowledge base, so every piece of it can reach a card.

Usage:  python3 tools/build_curriculum.py b1            add a row for every knowledge-base item that has none
        python3 tools/build_curriculum.py b1 --check    only report; exit code 1 if any item has no row

It extracts every item from the knowledge-base files and matches it to curriculum.csv:
  type       IDs            source
  pattern    F4-12          04-phrasebook.md: every phrase, per function
  drill      G1.5-03        01/02/03 grammar files: every Dutch example and practice sentence, per grammar point
  scenario   S-04           04 + 05: role-plays, dialogues, writing and speaking tasks, per function
  question   P1-07          05-conversation-prompts.md: every question, per grammar point or function
  word       V5-12          06-vocabulary-themes.md: every word and chunk, per theme
  verb       IV/PV/RV-012   data/*.csv: every verb

Existing rows are never renumbered or changed: an item that already has a row (same type and
text) keeps its ID and priority. New items get the next free ID and a default priority, which
you can edit by hand. Rows that are not in the knowledge base (e.g. hand-added daily-life
phrases F13–F17) are kept. Function and grammar rows are maintained by hand.
Standard library only.
"""
import csv
import io
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

COLUMNS = ["id", "type", "priority", "order", "parent", "nl", "en", "kb_ref"]


def norm(text):
    return " ".join(re.sub(r"[^\w' ]+", " ", text.lower()).split())


def clean(text):
    text = re.sub(r"\*\*|\*|`", "", text)
    return " ".join(text.split()).strip()


def item(type_, prefix, parent, nl, ref, priority, en=""):
    return {"type": type_, "prefix": prefix, "parent": parent, "nl": clean(nl), "en": clean(en),
            "kb_ref": ref, "priority": priority}


def table_cells(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return None if set("".join(cells)) <= set("-: ") else cells


# ---------------------------------------------------------------- verbs (data/*.csv)
CORE_IV = set("""beginnen begrijpen bewegen bezoeken bieden blijken blijven brengen breken denken doen dragen
drinken eten gaan genieten geven hangen hebben helpen heten houden kiezen kijken komen kopen krijgen kunnen
lachen laten lezen liggen lijken lopen meten moeten mogen nemen opschieten rijden roepen ruiken schrijven
schrikken slapen sluiten snijden spreken springen staan sterven stijgen trekken vallen verbieden verdwijnen
vergelijken vergeten verliezen vertrekken vinden vliegen vragen vriezen waaien wassen wegen weten willen
winnen worden zeggen zien zijn zingen zitten zoeken zullen zwemmen""".split())
CORE_PV = {"zich aanpassen aan", "afhangen van", "akkoord gaan met", "bang zijn voor", "beginnen aan / met",
           "behoefte hebben aan", "bezig zijn met", "blij zijn met", "boos zijn op", "deelnemen aan",
           "denken aan / over", "dol zijn op", "het eens zijn met", "zich ergeren aan", "gek zijn op",
           "geïnteresseerd zijn in", "genieten van", "gewend zijn aan", "goed zijn in", "een hekel hebben aan",
           "houden van", "kijken naar", "lijken op", "luisteren naar", "meedoen met", "ophouden met",
           "passen op / bij", "reageren op", "rekening houden met", "schrikken van", "slagen voor",
           "solliciteren naar", "spijt hebben van", "stoppen met", "tevreden zijn met / over", "trek hebben in",
           "trots zijn op", "vragen naar / om / over", "wachten op", "wennen aan", "zich zorgen maken over",
           "zin hebben in", "zoeken naar", "zorgen voor", "zich voorbereiden op", "zich aanmelden voor",
           "zich inschrijven voor", "zich verheugen op", "op de hoogte zijn van", "gebruik maken van",
           "informeren naar", "zich houden aan"}
CORE_RV = {"zich afvragen", "zich douchen", "zich haasten", "zich herinneren", "zich scheren", "zich verslapen",
           "zich vervelen", "zich voelen", "zich voorstellen", "zich wassen", "zich storen aan", "zich vermaken"}


def verbs(kb):
    out = []
    with open(kb / "data/irregular-verbs.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            nl = f"{r['infinitief']} – {r['imperfectum_singularis']} – {r['participium']} ({r['perfectum_hulpwerkwoord']})"
            out.append(item("verb", "IV", "irregular", nl, "data/irregular-verbs.csv",
                            "core" if r["infinitief"] in CORE_IV else "extra"))
    pv = set()
    with open(kb / "data/verbs-with-fixed-preposition.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pv.add(r["expression"])
            out.append(item("verb", "PV", "preposition", r["expression"], "data/verbs-with-fixed-preposition.csv",
                            "core" if r["expression"] in CORE_PV else "extra"))
    with open(kb / "data/reflexive-verbs.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            e = f"{r['verb']} {r['preposition']}".strip()
            prio = "skip" if e in pv else ("core" if e in CORE_RV else "extra")
            out.append(item("verb", "RV", "reflexive", e, "data/reflexive-verbs.csv", prio, r["example"]))
    return out


# ---------------------------------------------------------------- questions (05)
Q_GRAMMAR = {"P0": "G1.1", "P1": "G1.2", "P1b": "G1.3", "P1c": "G1.4", "P2": "G1.5", "P3": "G1.6", "P4": "G1.9",
             "P5": "G1.11", "P6": "G1.12", "P7": "G1.13", "P8": "G4", "P9": "G5", "P10": "G6", "P11": "G2.2"}
CLASSROOM = re.compile(r"\b(les|lessen|cursus|cursist\w*|medecursist\w*|docent|leslokaal|lokalen|huiswerk|"
                       r"grammaticaregels|uitdrukkingen|corona\w*|coronabesmettingen|2020|2022)\b", re.I)


def questions(kb):
    out = []
    ref = "05-conversation-prompts.md#"

    def q(block, parent, text, prio=None):
        text = clean(text.strip().strip("*"))
        if text:
            out.append(item("question", block, parent, text, ref + block,
                            prio or ("extra" if CLASSROOM.search(text) else "core")))

    block = parent = theme = sub = None
    for line in open(kb / "05-conversation-prompts.md", encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^## (P\d+[a-z]?) ", line)
        if m:
            block, theme = m.group(1), None
            parent = Q_GRAMMAR.get(block)
            continue
        m = re.match(r"^### ([ABC]) ", line)
        if m and block == "P6":
            sub = "P6" + m.group(1)
            continue
        if block == "P12":
            m = re.match(r"^### (.+)", line)
            if m:
                theme = m.group(1).strip()
                continue
        if block is None:
            continue
        b = sub if block == "P6" else block
        if re.match(r"^\d+\. ", line):
            text = line.split(". ", 1)[1]
            if block == "P12":
                q("P12", "F5" if theme == "Kunst" else "F3", text)
            else:
                q(b, parent, text)
        elif block == "P6" and b == "P6B" and line.startswith("Als "):
            for it in line.split(" · "):
                q("P6B", "G1.12", it)
        elif block == "P4" and line.startswith("Completion frames"):
            for it in line.split(":", 1)[1].split(" · "):
                q("P4", "G1.9", it)
        elif block == "P12" and line.startswith("- "):
            t = line[2:]
            if theme == "Woonomgeving":
                if t.startswith("**Stellingen**"):
                    for it in t.split("*): ", 1)[1].split(" · "):
                        q("P12", "F5", it.rstrip(".") + ". (eens of oneens?)")
                elif "?" in t and not t.startswith(("Discussion", "Listening")):
                    q("P12", "F3", t, "extra" if re.search(r"Basisregistratie|economische groei|corona", t) else None)
            elif theme == "Weer en geografie":
                if t.startswith("Geography quiz"):
                    for it in t.split(":", 1)[1].split(" *(")[0].split(" · "):
                        q("P12", "F9", it, "extra")
                elif t.startswith("Wat is je favoriete seizoen"):
                    for it in t.split(" · "):
                        q("P12", "F9", it)
                elif t.startswith(("In welke", "Welke")):
                    q("P12", "F17", t)
            elif theme == "Politiek" and t.startswith(("Election", "Bedenk")):
                q("P12", "F6", re.sub(r"^Election slogans \(.*?\): ", "", t), "extra")
        elif block == "P12" and theme == "Energie" and line.startswith("*") and ":*" in line:
            label, rest = line[1:].split(":*", 1)
            par = {"Over je eigen energie": "F2", "Over energiebronnen en energieverbruik": "F13"}.get(label, "F15")
            for it in rest.split(" · "):
                if "?" in it:
                    q("P12", par, it, "extra" if re.search(r"kWh|m³|fysiotherapeut", it) else None)
    return out


# ---------------------------------------------------------------- words (06)
WORD_SECTION_PRIORITY = {"V1": "core", "V2": "extra", "V3": "extra", "V4": "core", "V5": "core", "V6": "core",
                         "V7": "extra", "V8": "extra", "V9": "core", "V10": "core"}


def words(kb):
    out = []
    sec = sub = None
    for line in open(kb / "06-vocabulary-themes.md", encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^## (V\d+) ", line)
        if m:
            sec, sub = m.group(1), ""
            continue
        m = re.match(r"^### (.+)", line)
        if m:
            sub = m.group(1)
            continue
        if not sec or not line.strip() or line.startswith((">", "¹", "---", "*(", "Theme title", "Facts used",
                                                           "Small-talk", "Listening text", "- *", "- Hoeveel")):
            continue
        prio = WORD_SECTION_PRIORITY[sec]
        if sub.startswith(("Matching", "Weather and news", "Energiebronnen")) or \
                line.startswith(("Geography words", "More politics", "**Exam")) or "Useful vocabulary" in line:
            prio = "extra"
        ref = "06-vocabulary-themes.md#" + sec

        def w(text, en=""):
            text = text.strip().strip("*").strip()
            if text:
                out.append(item("word", sec, sec, text, ref, prio, en))

        if line.startswith("|"):
            cells = table_cells(line)
            if not cells or cells[0] in ("woord / combinatie", "woord", "provincie", "pattern", "seizoen",
                                         "politieke systemen", "verkiezingen", "De schilderkunst", "Het theater"):
                continue
            if sec == "V4":
                for s in re.split(r"(?<=\.) ", cells[1]):
                    if s != f"Het is {cells[0].strip('*')}.":
                        w(s)
            elif sec == "V2":
                w(f"De hoofdstad van {cells[0]} is {cells[1]}.")
            elif sec == "V3":
                for s in cells[1].split(" · "):
                    w(s)
            elif sub.startswith(("Matching", "Weather and news")):
                w(cells[0], "= " + cells[1])
            else:
                for c in cells:
                    w(c)
            continue
        text = re.sub(r"^- ", "", line)
        text = re.sub(r"^\*\*[^*]+:\*\* ?", "", text)
        text = re.sub(r"^(Geography words from the quiz|More politics words in the grammar examples|Also|"
                      r"Useful vocabulary): ", "", text)
        text = re.sub(r"\. Picture-description words: .*", "", text)
        text = re.sub(r"(?<=\.)[¹²³]", "", text).replace("**", "")
        if text.startswith(("*De hoofdstad", "Picture")):
            continue
        for it in text.split(" · "):
            it = it.strip()
            w(it if it[:1].isupper() else it.rstrip("."))
    return out


# ---------------------------------------------------------------- phrases (04)
# phrases from the phrasebook that are among the most frequent in daily life; all others start as extra
CORE_PHRASES = {norm(x) for x in """Ik studeer … | Ik doe / volg een cursus … | Ik ben … | Ik werk voor … |
Ik woon samen. | Ik woon alleen. | Ik woon nog bij mijn ouders. | Ik werk vanuit huis. | Ik werk in een team. |
Kan ik je even spreken? | Waar gaat het over? | Hoezo (dan)? Is er iets? | Echt waar? Wat vervelend. |
Sorry, daar heb ik niet aan gedacht. | Ik begrijp dat … maar … | Kan je … (misschien) …? | Ik wil je vragen om … |
Ja, dat is misschien wel een goed idee. | Wat vind je daarvan? | Wat denk jij? | Ik vind … | Ik denk dat … |
Dat vind ik ook. | Dat denk ik ook. | Dat vind ik niet. | Ik ben het er niet mee eens. | Dat is waar. |
Ik ben het niet met je eens. | Ik ben nog niet klaar. | Hoi, met Diana. | Doei. | Tot gauw. | Tot morgen. |
Is meneer Alvarez aanwezig? | Kunt u me doorverbinden met …? | Ik heb een vraag over mijn bestelling. Misschien kunt u mij helpen. |
Weet u misschien wanneer ik haar kan bereiken? | Dank u wel voor uw hulp. | Tot ziens. | Wat kan ik voor u doen? |
Waar kan ik u mee helpen? | Kan ik een boodschap van u aannemen? | Wat is uw nummer? | Graag gedaan. |
Ik vind het vervelend dat je … | Ik houd niet zo van spinazie. | Sorry! | Het spijt me. | Ik deed het niet expres. |
Dat durf ik niet. | Ik ben heel tevreden! | Top! | Super! | Geweldig! | Is er iets met je? | Kan ik je helpen? |
Wil je erover praten? | Dat kan ik me voorstellen. | Helaas! | Dat valt tegen! | Dat valt (best) mee! |
Ik ben verdrietig. | Heel goed. | Prima! | Hoe is het weer bij jullie? | Lekker! | Het is lekker weer. |
Het gaat wel. | Het is veel te warm. | Ja, lijkt me leuk, maar …? | Zullen we om … bij …? | Je kunt zien dat … |
Ja, dat kan. | Ja, dat mag. | Oh, dat wist ik niet. | Ik zou graag … (willen) … | Mag ik …? | Kun je / Wil je / Wilt u …? |
Ik wil graag weten …""".split("|")}

PHRASE_SKIP_HEADERS = {"pattern", "statement", "example", "EN", "klacht uiten (opener)", "reactie", "klacht uiten",
                       "reageren op de klacht", "oplossing voorstellen", "eens (agree)", "oneens (disagree)",
                       "instemmen (= dezelfde mening hebben)", "niet instemmen (= een andere mening hebben)",
                       "onderbreken", "de aandacht terugvragen", "opsommen", "uitleg vragen", "direct / boos",
                       "vriendelijk (softer)", "direct", "positief", "neutraal", "negatief", "function",
                       "most polite → direct", "source", "preposition point (AI note)"}


def phrases(kb):
    out = []
    fid = sub = None
    ref = "04-phrasebook.md#"

    def p(text, en=""):
        text = clean(re.sub(r"\(EN:[^)]*\)|\(strong[^)]*\)", "", text)).strip()
        if text and not text.startswith(("EN", "see ", "Weather description")):
            out.append(item("pattern", fid, fid, text, ref + fid,
                            "core" if norm(text) in CORE_PHRASES else "extra", en))

    for line in open(kb / "04-phrasebook.md", encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^## (F\d+) ", line)
        if m:
            fid, sub = m.group(1), ""
            continue
        m = re.match(r"^### (.+)", line)
        if m:
            sub = m.group(1)
            continue
        if not fid or not line.strip() or line.startswith((">", "---", "Task:", "Polite-request", "Model exchange")):
            continue
        if sub.startswith(("Model dialogue", "Dialogue skeletons", "Phone role-play", "Related:")):
            continue  # scenarios
        if line.startswith("Chat-dialogue frames") or (fid == "F10" and line.startswith("- ")):
            continue  # scenario
        if line.startswith("**Model description"):
            sub = "Model description"
            continue
        if line.startswith("|"):
            cells = table_cells(line)
            if not cells or cells[0] in PHRASE_SKIP_HEADERS:
                continue
            if fid in ("F1", "F5", "F6") and len(cells) >= 2 and sub.startswith(("Studie", "Beroep", "Taken", "Mening geven")):
                p(cells[0], cells[2] if len(cells) > 2 else "")  # pattern column; the example is a drill
                continue
            if fid == "F2":
                for it in cells[0].split(" · "):
                    p(it)
                continue
            if fid == "F12":
                for part in re.split(r" → | · ", cells[1]):
                    p("Doe maar even … (imperatief + maar even)" if part.startswith("Imperatief") else part)
                continue
            for c in cells:
                if c:
                    p(c)
            continue
        text = re.sub(r"^- ", "", line)
        text = re.sub(r"^(Opening|Closing): ", "", text)
        text = re.sub(r"^\*\*[^*]+:\*\* ?", "", text)
        text = re.sub(r"^Other plan-making chunks in the grammar section: ", "", text)
        for it in text.split(" · "):
            p(it)
    return out


# ---------------------------------------------------------------- grammar drills (01-03)
GRAMMAR_TERMS = re.compile(
    r"\b(verbum|verba|participium|infinitief|prefix|consonant\w*|syllab\w*|pronomen|subject|object|bijzin|hoofdzin|"
    r"inversie\w*|comparatief|superlatief|adjectief|substantief|antecedent|prepositie|constructie\w*|singularis|"
    r"pluralis|stam|accent|imperatief|presens|perfectum|imperfectum|passief|modaal|modale|reflexie\w*|relatie\w*|"
    r"definiet|indefiniet|conjunctie\w*|vocaal|vocalen|zinsdeel|finiete|agens|instructies?|rest|passief\w*|interrogatie\w*|plusquamperfectum|beschrijving|[AB]-zinnen|adverbia|vormen|woord kan)\b", re.I)
ENGLISH = re.compile(r"\b(the|is used|when|with|this|that is|you|use|means|after|before|only|always|never|not)\b")
DRILL_SKIP = ("EN:", "AI note", "Conventions", "See ", "Practice items", "Machine-readable", "Full list",
              "Points from the list", "164 verbs", "109 expressions")


def conjugation_drills(lines, ref):
    """Presens conjugation tables (header row starts with an empty cell): one drill per verb."""
    out, header, forms = [], None, {}

    def flush():
        for verb, fs in forms.items():
            out.append(item("drill", "G1.1", "G1.1", f"{verb}: " + " · ".join(fs), ref, "core"))
    for line in lines:
        cells = table_cells(line) if line.startswith("|") else None
        if line.startswith("|") and cells is None:
            continue
        if cells and cells[0] == "" and header is None:
            header = cells[1:]
            forms = {v: [] for v in header if v in ("werken", "spreken", "zitten", "komen", "gaan", "hebben", "zijn")}
            continue
        if cells and header:
            person = cells[0].split(" / ")[0].strip("()")
            for v, f in zip(header, cells[1:]):
                if v in forms and f and person in ("ik", "jij", "inversie", "hij", "wij"):
                    forms[v].append(f + "?" if person == "inversie" else f"{person} {f}")
            continue
        if header:
            flush()
            header, forms = None, {}
    flush()
    return out


def drills(kb):
    out = []
    files = ["01-grammar-verbs.md", "02-grammar-sentences.md", "03-grammar-words.md"]
    for fname in files:
        gid = None
        if fname.startswith("01"):
            text = open(kb / fname, encoding="utf-8").read()
            section = text[text.index("## 1.1 "):text.index("## 1.2 ")]
            out += conjugation_drills(section.splitlines(), f"{fname}#1.1")
        for line in open(kb / fname, encoding="utf-8"):
            line = line.rstrip("\n")
            m = re.match(r"^## (\d+(?:\.\d+)?) ", line)
            if m:
                num = m.group(1)
                gid = None if num == "1.14" else "G" + num
                continue
            if not gid or not line.strip() or line.startswith((">", "---", "#")) or line.lstrip("-* ").startswith(DRILL_SKIP):
                continue
            ref = f"{fname}#{gid[1:]}"
            text = re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", line)
            split = lambda t: re.split(r" · |(?<=[.?!]) (?=[A-Z'])| → | — ", clean(t))
            if line.startswith("|"):
                cells = [clean(c) for c in (table_cells(line) or [])]
                ends = [c.rstrip()[-1:] in ".?!" for c in cells if c]
                if len(cells) >= 3 and cells[0][:1].isupper() and ends and ends[-1] and not any(ends[:-1]):
                    parts = [" ".join(c for c in cells if c)]  # word-order table: one sentence per row
                else:
                    parts = [x for c in cells for x in split(c)]
            else:
                text = re.sub(r"^\*\*[^*]+\*\*:?\s*", lambda m: "" if m.group(0).rstrip().endswith((":", ":**")) else m.group(0), text)
                text = re.sub(r"^\**(Model|Models|Voorbeeld|Example|Examples|Model sentence|Sentence starters|Practice phrases|"
                              r"Transformation drill sentences|Completion frames|Contexts for natural inversion|"
                              r"Sentence-completion starters|Conversation comparison topics|More comparatives to recognise and learn|Gebruik|Let op)"
                              r"[^:]*:\s*", "", clean(text))
                parts = split(text)
            for part in parts:
                s = clean(re.sub(r"\(EN[^)]*\)|\([^)]*\)$|\[[^\]]*\]|←.*$", "", part)).strip(" ;:")
                if not s or GRAMMAR_TERMS.search(s) or ENGLISH.search(s) or "=" in s:
                    continue
                n_words = len(norm(s).split())
                pair = gid == "G3" and re.fullmatch(r"[\w ]+ – [\w ]+( – [\w ]+)?", s)
                if pair or (n_words >= 3 and s[:1].isupper() and s.rstrip("*")[-1:] in ".?!…"):
                    out.append(item("drill", gid, gid, s, ref, "core"))
    return out


# ---------------------------------------------------------------- scenarios (04, 05)
def scenarios(kb):
    out = []
    pb = open(kb / "04-phrasebook.md", encoding="utf-8").read()
    pr = open(kb / "05-conversation-prompts.md", encoding="utf-8").read()

    def s(fid, text, ref):
        out.append(item("scenario", "S", fid, text, ref, "core"))

    m = re.search(r"### Model dialogue\n((?:> .*\n)+)", pb)
    if m:
        s("F4", "Klacht over de hond van de buurvrouw (model dialogue): " +
          " ".join(l[2:] for l in m.group(1).splitlines()), "04-phrasebook.md#F4")
    for name, text in re.findall(r"\*\*(Dialoog \d+[^*]*):\*\* (.*)", pb):
        s("F4", f"{name}: {text}", "04-phrasebook.md#F4")
    m = re.search(r"Task: (.*)", pb)
    if m:
        s("F4", "Appje aan de buren: " + m.group(1), "04-phrasebook.md#F4")
    for text in re.findall(r"^\d\. \*\*(\[[IF]\] [^*]+)\*\* (.*)$", pb, re.M):
        s("F7", f"{text[0]} {text[1]}", "04-phrasebook.md#F7")
    m = re.search(r"Chat-dialogue frames.*\n((?:- .*\n)+)", pb)
    if m:
        s("F10", "Afspreken via de app (chat dialogue): " + " / ".join(l[2:] for l in m.group(1).splitlines()),
          "04-phrasebook.md#F10")
    m = re.search(r"\*\*Model description:\*\*\n((?:> .*\n)+)", pb)
    if m:
        s("F11", "Een schilderij beschrijven (model): " + " ".join(l[2:] for l in m.group(1).splitlines()),
          "04-phrasebook.md#F11")
    m = re.search(r"- Discussion format: (.*)", pr)
    if m:
        s("F5", "Discussie in twee kringen: " + m.group(1), "05-conversation-prompts.md#P12")
    m = re.search(r"- Map statements, true or false: (.*)", pr)
    if m:
        s("F16", "Waar ligt het? (true/false statements on a map): " + m.group(1), "05-conversation-prompts.md#P12")
    m = re.search(r"- Advice letter\..*?\n\n?  > (.*?)\n\n  Answer frame: (.*?)\n", pr, re.S)
    if m:
        s("F12", f"Advies geven op een forumvraag: {m.group(1)} Answer frame: {m.group(2)}",
          "05-conversation-prompts.md#P12")
    m = re.search(r"- Listening task framing.*?: (.*)", pr)
    if m:
        s("F4", "Gesprek tussen buren over overlast (luistertaak): " + m.group(1), "05-conversation-prompts.md#P12")
    return out


# ---------------------------------------------------------------- sync
def main(level, check):
    kb = Path("knowledge-base") / level
    path = kb / "curriculum.csv"
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by_key = {(r["type"], norm(r["nl"])) for r in rows}
    patterns_by_parent = {}
    for r in rows:
        if r["type"] == "pattern":
            patterns_by_parent.setdefault(r["parent"], []).append(norm(r["nl"]))
            patterns_by_parent.setdefault("*alt", []).extend(norm(x) for x in r["nl"].split(" / "))

    def known(it):
        key = (it["type"], norm(it["nl"]))
        if key in by_key:
            return True
        if it["type"] == "pattern":  # curated patterns may be worded slightly differently
            n = norm(it["nl"])
            if n in patterns_by_parent.get("*alt", []):
                return True
            return any(SequenceMatcher(None, n, o).ratio() >= 0.85 for o in patterns_by_parent.get(it["parent"], []))
        return False

    def next_id(prefix, width):
        nums = [int(r["id"].rsplit("-", 1)[1]) for r in rows
                if "-" in r["id"] and r["id"].rsplit("-", 1)[0] == prefix and r["id"].rsplit("-", 1)[1].isdigit()]
        return f"{prefix}-{(max(nums) + 1 if nums else 1):0{width}}"

    width = {"verb": 3, "scenario": 2}
    new, seen = [], set()
    for it in verbs(kb) + phrases(kb) + drills(kb) + scenarios(kb) + questions(kb) + words(kb):
        key = (it["type"], it["parent"], norm(it["nl"]))
        if key in seen or known(it):
            seen.add(key)
            continue
        seen.add(key)
        rid = next_id(it["prefix"], width.get(it["type"], 2))
        row = {"id": rid, "type": it["type"], "priority": it["priority"], "order": "", "parent": it["parent"],
               "nl": it["nl"], "en": it["en"], "kb_ref": it["kb_ref"]}
        rows.append(row)
        by_key.add((it["type"], norm(it["nl"])))
        if it["type"] == "pattern":
            patterns_by_parent.setdefault(it["parent"], []).append(norm(it["nl"]))
        new.append(row)

    if check:
        for r in new:
            print(f"MISSING {r['type']:9} {r['parent']:12} {r['nl'][:90]}")
        print(f"\n{len(new)} knowledge-base items have no curriculum row." if new else
              "OK: every knowledge-base item has a curriculum row.")
        return 1 if new else 0

    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.write_text(out.getvalue(), encoding="utf-8")
    from collections import Counter
    added = Counter((r["type"], r["priority"]) for r in new)
    print(f"Added {len(new)} rows: " + (", ".join(f"{t} {p} {n}" for (t, p), n in sorted(added.items())) or "none"))
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(main(args[0] if args else "b1", "--check" in sys.argv))
