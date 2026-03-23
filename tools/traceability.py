"""Pipeline Traceability — snapshot + audit trail for each pipeline stage.

Creates a JSON trace file per pipeline run with:
  - Input hash (for reproducibility)
  - Per-stage state snapshots (stories, scores, gate results)
  - Timestamps and timings
  - Final gate comparison (pre vs. post refinement)

Can be exported as a ZIP bundle for download.
"""

import json
import hashlib
import time
import io
import zipfile
from datetime import datetime, timezone


class PipelineTrace:
    """Accumulates stage snapshots during a single pipeline run."""

    def __init__(self, raw_input: str = ""):
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.input_hash = hashlib.sha256(raw_input.encode()).hexdigest()[:12]
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.stages: list[dict] = []

    def record(self, stage_name: str, data: dict):
        """Record a snapshot for a pipeline stage."""
        self.stages.append({
            "stage": stage_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": _safe_serialize(data),
        })

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "input_hash": self.input_hash,
            "created_at": self.created_at,
            "stage_count": len(self.stages),
            "stages": self.stages,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)


def build_gate_comparison(pre_gates: dict, post_gates: dict) -> list:
    """Build a comparison table of pre- vs. post-refinement gate scores.

    Returns list of dicts: [{gate_id, gate_name, pre_score, post_score, delta, status}, ...]
    """
    comparison = []
    all_gate_ids = set(list(pre_gates.keys()) + list(post_gates.keys()))

    for gate_id in sorted(all_gate_ids):
        pre = pre_gates.get(gate_id, {})
        post = post_gates.get(gate_id, {})
        pre_score = pre.get("score", 0)
        post_score = post.get("score", 0)
        delta = post_score - pre_score

        # Build delta reason from gate diagnostic data
        reason = _build_delta_reason(gate_id, pre, post, delta)

        comparison.append({
            "gate_id": gate_id,
            "gate_name": pre.get("gate_name", post.get("gate_name", gate_id)),
            "pre_score": pre_score,
            "post_score": post_score,
            "delta": delta,
            "pre_pass": pre.get("pass", False),
            "post_pass": post.get("pass", False),
            "status": "improved" if delta > 0 else ("unchanged" if delta == 0 else "regressed"),
            "reason": reason,
        })

    return comparison


def _build_delta_reason(gate_id: str, pre: dict, post: dict, delta: int) -> str:
    """Build a human-readable explanation of why a gate score changed."""
    if delta == 0:
        return "No change"

    direction = "improved" if delta > 0 else "regressed"

    if gate_id == "gate_1_6cs":
        pre_issues = sum(len(ps.get("issues", [])) for ps in pre.get("per_story", []))
        post_issues = sum(len(ps.get("issues", [])) for ps in post.get("per_story", []))
        return f"6Cs issues: {pre_issues}→{post_issues} ({direction} by {abs(delta)} pts)"

    if gate_id == "gate_2_regulatory":
        pre_passed = sum(1 for c in pre.get("checks", []) if c.get("found"))
        post_passed = sum(1 for c in post.get("checks", []) if c.get("found"))
        return f"Regulatory checks passed: {pre_passed}→{post_passed} ({direction})"

    if gate_id == "gate_3_moscow":
        return f"Avg clarity: {pre.get('avg_clarity', '?')}→{post.get('avg_clarity', '?')} ({direction})"

    if gate_id == "gate_4_okr":
        return f"Avg alignment: {pre.get('avg_alignment', '?')}→{post.get('avg_alignment', '?')} ({direction})"

    if gate_id == "gate_5_feasibility":
        pre_dims = pre.get("dimensions", {})
        post_dims = post.get("dimensions", {})
        changes = [f"{k}: {pre_dims.get(k, '?')}→{post_dims.get(k, '?')}" for k in pre_dims if pre_dims.get(k) != post_dims.get(k)]
        return "; ".join(changes[:3]) if changes else f"{direction} by {abs(delta)} pts"

    if gate_id == "gate_6_security":
        pre_found = sum(1 for v in pre.get("categories", {}).values() if v.get("found"))
        post_found = sum(1 for v in post.get("categories", {}).values() if v.get("found"))
        return f"Security controls addressed: {pre_found}→{post_found} ({direction})"

    if gate_id == "gate_7_duplicate":
        return f"Critical duplicates: {pre.get('critical_count', '?')}→{post.get('critical_count', '?')} ({direction})"

    if gate_id == "gate_8_test_readiness":
        return f"Test readiness: {pre.get('score', '?')}→{post.get('score', '?')} ({direction})"

    if gate_id == "gate_9_risk":
        return f"Risk level: {pre.get('overall_risk_level', '?')}→{post.get('overall_risk_level', '?')} ({direction})"

    return f"{direction} by {abs(delta)} pts"


def build_trace_zip(trace: PipelineTrace, gate_comparison: list = None) -> bytes:
    """Create an in-memory ZIP containing the trace JSON and optional comparison CSV."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"trace_{trace.run_id}.json", trace.to_json())

        if gate_comparison:
            lines = ["gate_id,gate_name,pre_score,post_score,delta,status,reason"]
            for row in gate_comparison:
                reason_escaped = row.get('reason', '').replace('"', "'").replace(',', ';')
                lines.append(
                    f"{row['gate_id']},{row['gate_name']},{row['pre_score']},"
                    f"{row['post_score']},{row['delta']},{row['status']},\"{reason_escaped}\""
                )
            zf.writestr(f"gate_comparison_{trace.run_id}.csv", "\n".join(lines))

    return buf.getvalue()


def _safe_serialize(data: dict) -> dict:
    """Serialize data, truncating large string fields for trace storage."""
    result = {}
    for k, v in data.items():
        if isinstance(v, str) and len(v) > 500:
            result[k] = v[:500] + "...[truncated]"
        elif isinstance(v, list) and len(v) > 50:
            result[k] = v[:50]
        elif isinstance(v, dict):
            result[k] = _safe_serialize(v)
        else:
            result[k] = v
    return result
