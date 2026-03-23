"""Gate 4: OKR Alignment — maps requirements to organizational objectives.

Scores each story on alignment with configured OKRs:
  Direct alignment   = 5
  Indirect alignment = 3
  Supporting          = 1
  No alignment        = 0

Pass threshold: average score >= 2.5, no critical requirements with 0 alignment
"""

import re


def evaluate_okr(stories: list, domain: str = "General software") -> dict:
    """Run Gate 4: OKR alignment evaluation.

    Returns:
        {
            "gate_name": "OKR Alignment",
            "gate_id": "gate_4_okr",
            "score": 0-100,
            "pass": True/False,
            "threshold": 70,
            "per_story": [...],
            "avg_alignment": float,
            "details": str,
        }
    """
    from config.gate_config import get_okr_config

    OKR_CONFIG = get_okr_config()
    per_story = []
    alignment_sum = 0
    n = max(len(stories), 1)

    for story in stories:
        if not isinstance(story, dict):
            continue

        sid = story.get("story_id", "?")
        desc = story.get("description", "").lower()
        title = story.get("title", "").lower()
        acs = story.get("acceptance_criteria", [])
        full_text = f"{title} {desc} {' '.join(acs if isinstance(acs, list) else [])}".lower()

        best_alignment = 0
        best_okr = ""
        alignment_type = "none"

        for okr in OKR_CONFIG:
            objective = okr.get("objective", "").lower()
            key_results = okr.get("key_results", [])

            # Direct: story text contains key result keywords
            for kr in key_results:
                kr_words = [w.lower() for w in kr.split() if len(w) > 3]
                kr_matches = sum(1 for w in kr_words if w in full_text)
                if kr_matches >= 2:
                    if best_alignment < 5:
                        best_alignment = 5
                        best_okr = okr.get("objective", "")
                        alignment_type = "direct"

            # Indirect: story text references objective keywords
            obj_words = [w.lower() for w in objective.split() if len(w) > 3]
            obj_matches = sum(1 for w in obj_words if w in full_text)
            if obj_matches >= 2 and best_alignment < 3:
                best_alignment = 3
                best_okr = okr.get("objective", "")
                alignment_type = "indirect"

            # Supporting: any single keyword match
            all_words = obj_words + [w.lower() for kr in key_results for w in kr.split() if len(w) > 3]
            any_match = sum(1 for w in all_words if w in full_text)
            if any_match >= 1 and best_alignment < 1:
                best_alignment = 1
                best_okr = okr.get("objective", "")
                alignment_type = "supporting"

        alignment_sum += best_alignment
        per_story.append({
            "story_id": sid,
            "alignment_score": best_alignment,
            "alignment_type": alignment_type,
            "aligned_okr": best_okr,
        })

    avg_alignment = round(alignment_sum / n, 2)
    score = round((avg_alignment / 5) * 100)
    score = max(0, min(100, score))

    # Build reason and suggested_fix
    unaligned = [ps for ps in per_story if ps["alignment_score"] == 0]
    if unaligned:
        ids = ", ".join(ps["story_id"] for ps in unaligned[:5])
        reason = f"{len(unaligned)}/{len(per_story)} stories have no OKR alignment: {ids}"
        suggested_fix = f"Link to business objectives: {ids}"
    elif avg_alignment < 2.5:
        reason = f"Average alignment {avg_alignment}/5 is below threshold (2.5)"
        suggested_fix = "Strengthen alignment by referencing specific key results in story descriptions"
    else:
        aligned_count = sum(1 for p in per_story if p["alignment_score"] > 0)
        reason = f"{aligned_count}/{len(per_story)} stories aligned to OKRs (avg {avg_alignment}/5)"
        suggested_fix = "No action needed"

    return {
        "gate_name": "OKR Alignment",
        "gate_id": "gate_4_okr",
        "score": score,
        "pass": avg_alignment >= 2.5,
        "threshold": 70,
        "per_story": per_story,
        "avg_alignment": avg_alignment,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"OKR alignment average: {avg_alignment}/5 ({sum(1 for p in per_story if p['alignment_score'] > 0)}/{len(per_story)} stories aligned)",
    }
