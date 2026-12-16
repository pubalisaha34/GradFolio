"""Line-by-line feedback on bullet points (part of module 4).

Recruiters read a resume one bullet point at a time, so the most useful feedback is
about each point, not only about the resume as a whole. `review_bullet()` checks one
point against the habits of strong resume writing:

    strong start   it begins with an action verb ("Built", "Reduced"), not "Worked on"
                   or "Responsible for", and not "Developing" (use the past tense)
    numbers        it shows scale or impact with a number (users, %, time, rank, accuracy)
    result         it says what changed because of the work ("cut load time by 35%")
    length         8 to 32 words: one or two lines on the page
    plain words    no vague filler ("various", "successfully", "etc.")
    active voice   "Designed the schema", not "The schema was designed"
    no "I"         resumes leave out "I", "me" and "my"

Each point gets a score from 0 to 100, a verdict and a list of issues, each with a
concrete fix. Everything is rule-based and explainable: no AI model is involved, so
it runs instantly and the same text always gets the same feedback.
"""

import re
from collections import Counter

# Strong verbs that start a good bullet point, in lower case and past tense.
ACTION_VERBS = {
    "accelerated", "achieved", "acquired", "adapted", "added", "addressed", "administered", "advised", "analysed",
    "analyzed", "annotated", "applied", "architected", "arranged", "assembled", "assessed", "assisted", "audited",
    "authored", "automated", "awarded", "balanced", "benchmarked", "boosted", "built", "calculated", "calibrated",
    "captained", "championed", "cleaned", "coached", "co-authored", "coded", "collaborated", "collected", "compared",
    "compiled", "completed", "composed", "compressed", "computed", "conceived", "conceptualised", "conceptualized",
    "conducted", "configured", "consolidated", "constructed", "containerised", "containerized", "contributed",
    "converted", "coordinated", "co-founded", "created", "curated", "customised", "customized", "cut", "debugged",
    "decreased", "defined", "delivered", "demonstrated", "deployed", "derived", "designed", "detected", "developed",
    "devised", "diagnosed", "digitised", "digitized", "directed", "discovered", "documented", "doubled", "drafted",
    "drove", "earned", "edited", "eliminated", "enabled", "engineered", "enhanced", "established", "estimated",
    "evaluated", "examined", "executed", "expanded", "experimented", "explored", "extended", "extracted",
    "fabricated", "facilitated", "finalised", "finalized", "fine-tuned", "fixed", "forecast", "forecasted",
    "formulated", "founded", "gained", "gathered", "generated", "grew", "guided", "halved", "handled", "headed",
    "hosted", "identified", "illustrated", "implemented", "improved", "increased", "influenced", "initiated",
    "innovated", "inspected", "installed", "instituted", "instrumented", "integrated", "interviewed", "introduced",
    "invented", "investigated", "launched", "led", "leveraged", "lifted", "localised", "localized", "maintained",
    "managed", "mapped", "marketed", "maximised", "maximized", "measured", "mentored", "merged", "migrated",
    "minimised", "minimized", "mobilised", "mobilized", "modelled", "modeled", "modernised", "modernized",
    "modified", "monitored", "motivated", "negotiated", "obtained", "onboarded", "operated", "optimised",
    "optimized", "orchestrated", "organised", "organized", "outperformed", "overhauled", "oversaw", "owned",
    "parallelised", "parallelized", "partnered", "performed", "piloted", "pioneered", "planned", "predicted",
    "prepared", "presented", "prioritised", "prioritized", "processed", "produced", "profiled", "programmed",
    "promoted", "proposed", "prototyped", "proved", "provisioned", "published", "qualified", "quantified",
    "raised", "ranked", "rebuilt", "recommended", "reconciled", "recruited", "redesigned", "reduced", "refactored",
    "refined", "reimplemented", "remodelled", "rendered", "reorganised", "reorganized", "replaced", "replicated",
    "reported", "represented", "researched", "resolved", "restructured", "revamped", "reviewed", "revised",
    "rewrote", "saved", "scaled", "scheduled", "scoped", "scraped", "screened", "scripted", "secured", "segmented",
    "selected", "served", "set", "shipped", "showcased", "simplified", "simulated", "slashed", "solved", "sourced",
    "spearheaded", "specified", "sped", "standardised", "standardized", "steered", "streamlined", "strengthened",
    "structured", "studied", "submitted", "succeeded", "supervised", "supported", "surveyed", "synthesised",
    "synthesized", "systematised", "systematized", "tackled", "taught", "tested", "threat-modelled",
    "threat-modeled", "tracked", "trained", "transformed", "translated", "trimmed", "tripled", "troubleshot",
    "tuned", "uncovered", "unified", "upgraded", "used", "utilised", "utilized", "validated", "verified",
    "visualised", "visualized", "volunteered", "won", "wrote",
}

# Openers that describe a duty instead of an achievement, with better verbs to use instead.
WEAK_OPENERS = {
    "worked on": "Built, Developed or Implemented",
    "working on": "Built, Developed or Implemented",
    "responsible for": "Led, Owned or Managed",
    "helped": "Contributed to, Supported or Built",
    "helping": "Contributed to, Supported or Built",
    "assisted in": "Contributed to or Supported",
    "assisted with": "Contributed to or Supported",
    "involved in": "Contributed to, Built or Led",
    "participated in": "Contributed to, Competed in or Presented",
    "was part of": "Contributed to or Collaborated on",
    "part of": "Contributed to or Collaborated on",
    "tasked with": "Delivered, Built or Led",
    "duties included": "Delivered, Built or Managed",
    "in charge of": "Led, Owned or Managed",
    "did": "Built, Completed or Delivered",
    "made": "Built, Created or Designed",
    "got": "Earned, Achieved or Won",
    "learned": "Applied, Used or Built (show what you did with it)",
    "learnt": "Applied, Used or Built (show what you did with it)",
    "tried": "Tested, Experimented with or Evaluated",
    "attended": "Completed, Presented at or Competed in",
    "handled": "Managed, Resolved or Processed",
    "used": "Built, Implemented or Automated (lead with what you achieved)",
    "utilized": "Built, Implemented or Automated (lead with what you achieved)",
    "utilised": "Built, Implemented or Automated (lead with what you achieved)",
    "studied": "Analysed, Researched or Evaluated",
    "was": "a verb that says what you did",
    "were": "a verb that says what you did",
    "am": "a verb that says what you did",
    "is": "a verb that says what you did",
    "have": "a verb that says what you did",
    "has": "a verb that says what you did",
}

# Vague or filler words that take space without saying anything specific.
FILLER = {
    "various": "name the actual things",
    "several": "give the number",
    "many": "give the number",
    "multiple": "give the number",
    "numerous": "give the number",
    "a lot of": "give the number",
    "lots of": "give the number",
    "etc": "list the important items and drop 'etc.'",
    "successfully": "show success with a result instead",
    "effectively": "show it with a result instead",
    "efficiently": "show it with a number instead",
    "hard-working": "show it with an achievement instead",
    "hardworking": "show it with an achievement instead",
    "passionate": "show it with what you built instead",
    "team player": "describe what you did in the team",
    "synergy": "say what the collaboration achieved",
    "dynamic": "be specific",
    "go-getter": "be specific",
    "detail-oriented": "show it with an example instead",
    "responsible for": "say what you achieved, not the duty",
    "very": "drop it or use a stronger word",
    "really": "drop it",
    "basically": "drop it",
}

# A number that measures something. Digits inside names such as "EC2", "S3" or "5G" do not count.
NUMBER = re.compile(
    r"(?<![A-Za-z\d])\d+(?![A-Za-z]\b)|(?<![A-Za-z\d])\d+(?:x|k|m|ms|s|gb|mb|tb|hrs?)\b|"
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|hundred|"
    r"hundreds|thousand|thousands|million|millions|lakh|lakhs|crore|crores|dozen|dozens|double|doubled|"
    r"triple|tripled|half|halved)\b",
    re.IGNORECASE,
)
# Words that show an outcome: a change, a comparison or a recognition.
RESULT = re.compile(
    r"\b(reduc\w*|improv\w*|increas\w*|decreas\w*|cut|cutting|sav\w*|boost\w*|grew|grow\w*|rais\w*|"
    r"accelerat\w*|speed\w*|sped|faster|slower|lower\w*|higher|fewer|more than|less than|achiev\w*|"
    r"won|winning|ranked|rank|top|placed|award\w*|accuracy|precision|recall|f1|latency|throughput|uptime|"
    r"adopted|used by|serving|served|users|customers|students|downloads|stars|revenue|cost|profit|"
    r"resulting|resulted|leading to|led to|enabling|enabled|so that|which|allowing|eliminat\w*|prevent\w*|"
    r"matched|beat|outperform\w*|record|qualif\w*|finalist|winner|runner|selected)\b",
    re.IGNORECASE,
)
FIRST_PERSON = re.compile(r"\b(i|me|my|myself|we|our)\b", re.IGNORECASE)
PASSIVE = re.compile(
    r"\b(was|were|been|being|is|are|got)\s+(?:\w+ly\s+)?(\w+ed|built|done|made|written|given|taken|shown|"
    r"chosen|run|set|led|taught|won|drawn|held|kept|sent|spent|found)\b",
    re.IGNORECASE,
)
# "Hult Prize Runner-Up: Developed ..." - a label before the real start of the point.
LABEL = re.compile(r"^[^:]{2,60}:\s+(?=\S)")

MIN_WORDS, MAX_WORDS = 8, 32


def _first_words(text: str) -> tuple[str, str]:
    """The opening word and two words of a point, lower case, skipping a 'Label:' prefix."""
    body = LABEL.sub("", text.strip()) if LABEL.match(text.strip()) else text.strip()
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", body)
    first = words[0].lower() if words else ""
    two = " ".join(w.lower() for w in words[:2])
    return first, two


def opening_verb(text: str) -> str | None:
    """The action verb the point starts with, or None."""
    first, _ = _first_words(text)
    return first if first in ACTION_VERBS else None


def review_bullet(text: str, where: str = "") -> dict:
    """Score one bullet point and say how to improve it."""
    text = " ".join(text.split())
    words = text.split()
    first, two = _first_words(text)
    issues: list[dict] = []
    strengths: list[str] = []
    score = 100

    # 1. Strong start.
    weak = WEAK_OPENERS.get(two) or WEAK_OPENERS.get(first)
    if first in ACTION_VERBS and not weak:
        strengths.append(f"Starts with a strong verb ({first.capitalize()})")
    elif weak:
        opener = two if two in WEAK_OPENERS else first
        score -= 25
        issues.append({"id": "weak_start", "message": f"Starts with “{opener.capitalize()}”, which describes a duty, "
                       f"not a result. Start with {weak}."})
    elif first.endswith("ing") and len(first) > 5 and (_past_tense(first).lower() in ACTION_VERBS
                                                      or first in ("building", "leading", "writing", "making")):
        score -= 15
        past = _past_tense(first)
        issues.append({"id": "tense", "message": f"Starts with “{first.capitalize()}”. Use the past tense "
                       f"(“{past}”) for finished work."})
    else:
        score -= 20
        issues.append({"id": "no_action_verb", "message": "Start with an action verb that says what you did, "
                       "such as Built, Designed, Reduced or Led."})

    # 2. Numbers and 3. a result.
    has_number = bool(NUMBER.search(text))
    has_result = bool(RESULT.search(text))
    if has_number:
        strengths.append("Shows scale or impact with a number")
    else:
        score -= 20
        issues.append({"id": "no_number", "message": "Add a number that shows scale or impact: how many users, "
                       "how much faster, what accuracy, what rank."})
    if has_result:
        strengths.append("Says what changed as a result")
    elif not has_number:
        score -= 10
        issues.append({"id": "no_result", "message": "Say what changed because of your work, e.g. "
                       "“… cutting load time by 40%” or “… used by 200 students”."})

    # 4. Length.
    if len(words) < MIN_WORDS:
        score -= 15
        issues.append({"id": "too_short", "message": f"Only {len(words)} words. Add how you did it (tools, method) "
                       "and what it achieved."})
    elif len(words) > MAX_WORDS:
        score -= 10
        issues.append({"id": "too_long", "message": f"{len(words)} words is long for one point. Keep it to one or "
                       "two lines, or split it into two points."})

    # 5. Filler words.
    lowered = text.lower()
    fillers = [w for w in FILLER if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", lowered)]
    if fillers:
        score -= min(20, 8 * len(fillers))
        issues.append({"id": "filler", "message": "Vague wording: " + "; ".join(
            f"“{w}” ({FILLER[w]})" for w in fillers[:3]) + "."})

    # 6. Active voice.
    if passive := PASSIVE.search(text):
        score -= 10
        issues.append({"id": "passive", "message": f"“{passive.group(0)}” is passive. Put the action first: "
                       "“Designed the schema”, not “The schema was designed”."})

    # 7. No "I" or "my".
    if FIRST_PERSON.search(text):
        score -= 10
        issues.append({"id": "first_person", "message": "Drop “I”, “my” and “we”: start "
                       "with the verb."})

    score = max(0, min(100, score))
    verdict = "strong" if score >= 80 else "good" if score >= 60 else "weak"
    return {"text": text, "where": where, "score": score, "verdict": verdict, "issues": issues,
            "strengths": strengths}


def _past_tense(word: str) -> str:
    """'developing' -> 'Developed';  'studying' -> 'Studied';  'building' -> 'Built'."""
    irregular = {"building": "Built", "leading": "Led", "writing": "Wrote", "making": "Made", "running": "Ran",
                 "teaching": "Taught", "driving": "Drove", "setting": "Set", "cutting": "Cut"}
    if word in irregular:
        return irregular[word]
    stem = word[:-3]
    return (stem[:-1] + "ied" if stem.endswith("y") and len(stem) > 2 and stem[-2] not in "aeiou"
            else stem + "ed").capitalize()


def resume_points(verified: dict) -> list[tuple[str, str]]:
    """(point, where it is) for every project, experience and achievement point in a verified resume."""
    points: list[tuple[str, str]] = []
    for item in verified.get("experience", []):
        where = " at ".join(x for x in (item.get("role_title"), item.get("organization")) if x) or "Experience"
        points += [(ln.strip(), where) for ln in (item.get("description") or "").splitlines() if ln.strip()]
    for item in verified.get("projects", []):
        where = f"Project: {item.get('title') or 'untitled'}"
        points += [(ln.strip(), where) for ln in (item.get("description") or "").splitlines() if ln.strip()]
    for text in verified.get("achievements", []):
        if text and text.strip():
            points.append((text.strip(), "Achievements"))
    return points


def review_points(verified: dict) -> dict:
    """Feedback on every point, a summary, and the verbs used too often."""
    reviews = [review_bullet(text, where) for text, where in resume_points(verified)]
    verbs = Counter(v for r in reviews if (v := opening_verb(r["text"])))
    repeated = [verb.capitalize() for verb, count in verbs.most_common() if count >= 3]
    return {
        "points": reviews,
        "summary": {
            "total": len(reviews),
            "strong": sum(r["verdict"] == "strong" for r in reviews),
            "good": sum(r["verdict"] == "good" for r in reviews),
            "weak": sum(r["verdict"] == "weak" for r in reviews),
            "average": round(sum(r["score"] for r in reviews) / len(reviews), 1) if reviews else 0.0,
            "repeated_verbs": repeated,
        },
    }
