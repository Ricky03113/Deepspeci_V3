"""Gate 7: Duplicate Elimination — enhanced duplicate detection with resolution.

Extends the existing nlp_preprocess duplicate detection with:
  - Exact match (100% similarity) → merge recommendation
  - Near match (>85%) → combine recommendation
  - Partial overlap (60-85%) → consolidate recommendation
  - Related but distinct (<60%) → keep separate

Pass threshold: zero unresolved duplicates after recommendations
"""

from difflib import SequenceMatcher


def evaluate_duplicates(stories: list, nlp_data: dict = None) -> dict:
    """Run Gate 7: Duplicate elimination evaluation.

    Args:
        stories: List of user story dicts
        nlp_data: Existing NLP preprocess results (reuses duplicate detection)

    Returns:
        {
            "gate_name": "Duplicate Elimination",
            "gate_id": "gate_7_duplicate",
            "score": 0-100,
            "pass": True/False,
            "threshold": 100,
            "duplicates": [...],
            "resolution_plan": [...],
            "details": str,
        }
    """
    duplicates = []
    descs = []

    for s in stories:
        if isinstance(s, dict):
            descs.append((
                s.get("story_id", "?"),
                s.get("description", "").lower(),
                s.get("title", "").lower(),
            ))

    # Pairwise similarity check
    for i in range(len(descs)):
        for j in range(i + 1, len(descs)):
            # Compare descriptions
            desc_sim = SequenceMatcher(None, descs[i][1], descs[j][1]).ratio()
            # Also compare titles
            title_sim = SequenceMatcher(None, descs[i][2], descs[j][2]).ratio()
            # Use max of both
            sim = max(desc_sim, title_sim * 0.8 + desc_sim * 0.2)
            sim_pct = round(sim * 100)

            if sim >= 0.60:
                if sim >= 1.0:
                    dup_type = "exact"
                    resolution = "merge"
                elif sim >= 0.85:
                    dup_type = "near"
                    resolution = "combine"
                elif sim >= 0.60:
                    dup_type = "partial"
                    resolution = "consolidate"
                else:
                    continue

                duplicates.append({
                    "story_ids": [descs[i][0], descs[j][0]],
                    "similarity": sim_pct,
                    "type": dup_type,
                    "resolution": resolution,
                    "message": f"{descs[i][0]} and {descs[j][0]} ({sim_pct}% similar) — recommend: {resolution}",
                })

    # Score: 100 if no duplicates >= 85%, penalize for near/exact matches
    critical_dups = [d for d in duplicates if d["similarity"] >= 85]
    score = 100 if len(critical_dups) == 0 else max(0, 100 - len(critical_dups) * 25)

    # Build reason and suggested_fix
    if critical_dups:
        top = critical_dups[0]
        reason = f"{len(critical_dups)} critical duplicate pairs (>=85% similar); highest: {top['story_ids'][0]} & {top['story_ids'][1]} ({top['similarity']}%)"
        fix_parts = [f"{d['resolution']} {d['story_ids'][0]} & {d['story_ids'][1]}" for d in critical_dups[:3]]
        suggested_fix = "; ".join(fix_parts)
    elif duplicates:
        reason = f"{len(duplicates)} partial duplicate pairs found (all <85%)"
        suggested_fix = "Review partial overlaps but no critical action needed"
    else:
        reason = "No duplicate stories detected"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Duplicate Elimination",
        "gate_id": "gate_7_duplicate",
        "score": score,
        "pass": len(critical_dups) == 0,
        "threshold": 100,
        "duplicates": duplicates,
        "critical_count": len(critical_dups),
        "total_pairs": len(duplicates),
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Duplicates: {len(critical_dups)} critical (>=85%), {len(duplicates)} total pairs found",
    }
