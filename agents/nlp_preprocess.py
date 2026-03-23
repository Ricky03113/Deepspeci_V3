"""Fast deterministic NLP pre-processing layer.

Runs *before* any LLM call to cheaply detect:
- ambiguous / vague words
- missing measurable acceptance criteria
- duplicate or highly similar stories
- basic requirement contradictions

Results are stored in the pipeline state and used to reduce unnecessary
LLM work and provide instant feedback.
"""

import re
from difflib import SequenceMatcher

# ── Ambiguity detection ─────────────────────────────────────────

_VAGUE_WORDS = [
    "quickly", "fast", "easily", "simple", "efficient", "scalable",
    "user-friendly", "intuitive", "flexible", "robust", "seamless",
    "various", "appropriate", "adequate", "reasonable", "significant",
    "optimal", "better", "improved", "enhanced", "good", "nice",
    "proper", "effective", "etc", "and so on", "and more",
    "as needed", "as required", "as appropriate", "timely",
    "high-quality", "performant", "modern", "state-of-the-art",
    "minimal", "maximum", "sufficient", "large", "small",
]

_VAGUE_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in _VAGUE_WORDS) + r")\b",
    re.IGNORECASE,
)


def detect_vague_language(stories: list) -> list:
    """Return per-story list of vague words found (fast regex scan)."""
    results = []
    for s in stories:
        if not isinstance(s, dict):
            continue
        sid = s.get("story_id", "?")
        text = f"{s.get('description', '')} {' '.join(s.get('acceptance_criteria', []))}"
        matches = _VAGUE_RE.findall(text)
        if matches:
            unique = list(dict.fromkeys(m.lower() for m in matches))
            results.append({
                "story_id": sid,
                "vague_words": unique,
                "message": f"Vague terms found: {', '.join(unique)}",
            })
    return results


# ── Acceptance criteria completeness ────────────────────────────

_GWT_RE = re.compile(r"\bgiven\b.*\bwhen\b.*\bthen\b", re.IGNORECASE | re.DOTALL)
_AC_ID_RE = re.compile(r"AC\d+\s*[:\-]", re.IGNORECASE)
_MEASURABLE_RE = re.compile(
    r"\b(\d+\s*(%|seconds?|minutes?|ms|MB|GB|items?|rows?|users?|requests?))\b",
    re.IGNORECASE,
)


def parse_acceptance_criteria(text: str) -> list:
    """Parse AC entries from a text block into structured list.

    Detects patterns like 'AC1:', 'AC2 -', etc. and returns
    [{"id": "AC1", "text": "..."}, ...]
    """
    parts = re.split(r'(?i)(?=AC\d+\s*[:\-])', text)
    results = []
    for part in parts:
        m = re.match(r'(?i)(AC\d+)\s*[:\-]\s*(.*)', part.strip(), re.DOTALL)
        if m:
            results.append({"id": m.group(1).upper(), "text": m.group(2).strip()})
    return results


def check_acceptance_criteria(stories: list) -> list:
    """Check each story's acceptance criteria for structure and measurability."""
    results = []
    for s in stories:
        if not isinstance(s, dict):
            continue
        sid = s.get("story_id", "?")
        acs = s.get("acceptance_criteria", [])
        issues = []

        if not acs:
            issues.append("No acceptance criteria defined")
        elif len(acs) < 2:
            issues.append("Fewer than 2 acceptance criteria")

        has_gwt = False
        has_measurable = False
        ac_count = 0
        for ac in (acs if isinstance(acs, list) else []):
            if isinstance(ac, str):
                if _GWT_RE.search(ac):
                    has_gwt = True
                if _MEASURABLE_RE.search(ac):
                    has_measurable = True
                if _AC_ID_RE.search(ac):
                    ac_count += 1

        if acs and not has_gwt:
            issues.append("No criteria use Given/When/Then format")
        if acs and not has_measurable:
            issues.append("No criteria contain measurable thresholds (numbers/units)")

        if issues:
            results.append({"story_id": sid, "issues": issues, "ac_detected": max(ac_count, len(acs))})
    return results


# ── Duplicate / similar story detection ─────────────────────────

_SIMILARITY_THRESHOLD = 0.75


def detect_duplicates(stories: list) -> list:
    """Find pairs of stories with highly similar descriptions."""
    duplicates = []
    descs = []
    for s in stories:
        if isinstance(s, dict):
            descs.append((s.get("story_id", "?"), s.get("description", "").lower()))
        else:
            descs.append(("?", str(s).lower()))

    for i in range(len(descs)):
        for j in range(i + 1, len(descs)):
            sim = SequenceMatcher(None, descs[i][1], descs[j][1]).ratio()
            if sim >= _SIMILARITY_THRESHOLD:
                duplicates.append({
                    "story_ids": [descs[i][0], descs[j][0]],
                    "similarity": round(sim * 100),
                    "message": f"{descs[i][0]} and {descs[j][0]} are {round(sim*100)}% similar — consider merging",
                })
    return duplicates


# ── Basic contradiction detection ───────────────────────────────

_CONTRADICTION_PAIRS = [
    (r"\bmust\b.*\bnot\b", r"\bmust\b(?!.*\bnot\b)"),
    (r"\benable\b", r"\bdisable\b"),
    (r"\ballow\b", r"\bblock\b"),
    (r"\bpublic\b", r"\bprivate\b"),
    (r"\bsynchronous\b", r"\basynchronous\b"),
    (r"\breal[- ]?time\b", r"\bbatch\b"),
    (r"\bencrypt\b", r"\bplain[- ]?text\b"),
    (r"\brequired\b", r"\boptional\b"),
]


def detect_contradictions(stories: list) -> list:
    """Basic contradiction detection between story pairs."""
    contradictions = []
    items = []
    for s in stories:
        if isinstance(s, dict):
            items.append((s.get("story_id", "?"), s.get("description", "")))
        else:
            items.append(("?", str(s)))

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            sid_a, desc_a = items[i]
            sid_b, desc_b = items[j]
            for pat_a, pat_b in _CONTRADICTION_PAIRS:
                if (re.search(pat_a, desc_a, re.IGNORECASE) and re.search(pat_b, desc_b, re.IGNORECASE)) or \
                   (re.search(pat_b, desc_a, re.IGNORECASE) and re.search(pat_a, desc_b, re.IGNORECASE)):
                    contradictions.append({
                        "story_ids": [sid_a, sid_b],
                        "message": f"Possible contradiction between {sid_a} and {sid_b}",
                    })
                    break  # one contradiction per pair is enough
    return contradictions


# ── Combined pre-processing ─────────────────────────────────────

def run_nlp_preprocess(stories: list) -> dict:
    """Run all NLP checks and return a summary dict.

    Returns:
        {
            "vague_language": [...],
            "criteria_issues": [...],
            "duplicates": [...],
            "contradictions": [...],
            "total_issues": int,
        }
    """
    vague = detect_vague_language(stories)
    criteria = check_acceptance_criteria(stories)
    dups = detect_duplicates(stories)
    contras = detect_contradictions(stories)
    total = len(vague) + len(criteria) + len(dups) + len(contras)
    return {
        "vague_language": vague,
        "criteria_issues": criteria,
        "duplicates": dups,
        "contradictions": contras,
        "total_issues": total,
    }
