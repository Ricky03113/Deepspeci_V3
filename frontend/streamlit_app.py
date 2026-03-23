import sys
import os
# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import streamlit as st
import requests
import json
import time
import threading
from tools.document_processing import process_document

BACKEND = "http://localhost:8000"

st.set_page_config(page_title="DeepSpeci — AI Requirement Intelligence", layout="wide", page_icon="🔍")

# ── Custom CSS ──────────────────────────────────────────────────
st.markdown("""
<style>
:root {
    --ds-primary: #818cf8;
    --ds-success: #4ade80;
    --ds-warn: #fbbf24;
    --ds-danger: #f87171;
    --ds-bg-card: #1e1e2e;
    --ds-border: #3b3b52;
    --ds-text: #e2e8f0;
    --ds-text-muted: #94a3b8;
}
.score-badge {
    display: inline-block; padding: 4px 14px; border-radius: 20px;
    font-weight: 700; font-size: 0.95rem; color: #0f172a;
}
.score-high  { background: var(--ds-success); }
.score-mid   { background: var(--ds-warn); }
.score-low   { background: var(--ds-danger); }
.story-card {
    background: var(--ds-bg-card); border: 1px solid var(--ds-border);
    border-radius: 10px; padding: 18px 20px; margin-bottom: 14px;
}
.story-card h4 { margin: 0 0 8px; color: var(--ds-primary); }
.metric-row { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.metric-tile {
    flex: 1; min-width: 120px; background: var(--ds-bg-card);
    border: 1px solid var(--ds-border); border-radius: 10px;
    padding: 14px 18px; text-align: center;
}
.metric-tile .label { font-size: 0.78rem; color: var(--ds-text-muted); text-transform: uppercase; letter-spacing: 0.5px; font-weight: 600; }
.metric-tile .value { font-size: 1.35rem; font-weight: 700; color: var(--ds-text); margin-top: 2px; }
.section-hdr { font-size: 1.15rem; font-weight: 700; margin: 20px 0 8px; color: var(--ds-text); }
.invest-flag { display: inline-block; padding: 2px 7px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; margin-right: 3px; }
.invest-pass { background: #166534; color: #bbf7d0; }
.invest-fail { background: #7f1d1d; color: #fecaca; }
.nlp-tag { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; margin: 1px 2px; background: #78350f; color: #fde68a; }
.diff-add { background: #166534; color: #bbf7d0; padding: 4px 10px; border-radius: 6px; font-weight: 600; }
.diff-orig { background: #7f1d1d; color: #fecaca; padding: 4px 10px; border-radius: 6px; font-weight: 600; }
.ac-block {
    background: #14532d; border-left: 4px solid #4ade80;
    padding: 12px 16px; border-radius: 6px; margin-top: 10px;
    color: var(--ds-text);
}
.ac-block li { margin-bottom: 6px; color: var(--ds-text); line-height: 1.5; }
.ac-block .ac-id { font-weight: 700; color: #a5b4fc; }
.desc-block {
    background: #1e3a5f; border-left: 4px solid #60a5fa;
    padding: 12px 16px; border-radius: 6px; margin-top: 6px;
    color: var(--ds-text); font-size: 0.95rem; line-height: 1.6;
}
.gwt-label { font-weight: 600; color: #a5b4fc; }
</style>
""", unsafe_allow_html=True)

st.title("🔍 DeepSpeci: AI Requirement Intelligence")
st.caption("Convert enterprise BRDs, technical specs, or user stories into structured, validated, INVEST-compliant requirements.")

tab1, tab2, tab3 = st.tabs(["📝 Paste Text", "📄 Upload Document", "🔗 Jira"])

if "input_text" not in st.session_state:
    st.session_state.input_text = ""

with tab1:
    content = st.text_area("Paste requirement artifact here:", height=200, placeholder="Paste your BRD, technical specification, or user stories here…")
    if content:
        st.session_state.input_text = content

with tab2:
    uploaded_file = st.file_uploader("Upload a document (PDF, TXT, DOCX, PNG, JPG)", type=['pdf', 'txt', 'docx', 'png', 'jpg', 'jpeg'])
    if uploaded_file is not None:
        temp_path = f"temp_{uploaded_file.name}"
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        with st.spinner("Extracting text and running OCR..."):
            extracted = process_document(temp_path)
            st.session_state.input_text = extracted
            st.success("Text extracted successfully.")
            with st.expander("Preview extracted text", expanded=False):
                st.text(st.session_state.input_text[:2000] + ("…" if len(st.session_state.input_text) > 2000 else ""))
        if os.path.exists(temp_path):
            os.remove(temp_path)

with tab3:
    st.subheader("🔌 Jira Connector")
    st.caption("Credentials are loaded from `.env` — no tokens needed in the UI.")

    # Cache Jira status in session state — refresh at most every 60 seconds
    _JIRA_POLL_INTERVAL = 60  # seconds
    _now = time.time()
    if (
        "_jira_status" not in st.session_state
        or _now - st.session_state.get("_jira_status_ts", 0) > _JIRA_POLL_INTERVAL
    ):
        try:
            status_resp = requests.get(f"{BACKEND}/jira/status", timeout=5)
            st.session_state._jira_status = status_resp.json()
        except requests.exceptions.ConnectionError:
            st.session_state._jira_status = {"_conn_error": True}
        except Exception as e:
            st.session_state._jira_status = {"_error": str(e)}
        st.session_state._jira_status_ts = _now

    jira_connected = False
    status = st.session_state._jira_status
    if status.get("_conn_error"):
        st.error("Backend not running. Start FastAPI on port 8000.")
    elif status.get("_error"):
        st.error(f"Status check failed: {status['_error']}")
    elif status.get("connected"):
        jira_connected = True
        st.success(f"Connected to **{status.get('server')}** as **{status.get('user', 'unknown')}**")
    elif status.get("configured"):
        st.warning(f"Jira configured ({status.get('server')}) but connection failed: {status.get('error', 'unknown')}")
    else:
        st.info(f"Jira not configured. {status.get('message', 'Set credentials in .env')}")

    if st.button("🔄 Refresh Jira Status"):
        st.session_state._jira_status_ts = 0  # force re-check on next rerun
        st.rerun()
    st.divider()
    issue_key = st.text_input("Jira Issue Key", placeholder="PROJ-123")
    if st.button("📥 Fetch Issue", disabled=not jira_connected):
        if not issue_key.strip():
            st.error("Enter a Jira issue key.")
        else:
            with st.spinner(f"Fetching {issue_key}..."):
                try:
                    resp = requests.post(f"{BACKEND}/jira/fetch", json={"issue_key": issue_key.strip()}, timeout=30)
                    if resp.status_code == 200:
                        data = resp.json()
                        summary = data.get("summary", "")
                        description = data.get("description", "")
                        st.session_state.input_text = f"{summary}\n\n{description}" if description else summary
                        st.session_state._jira_preview = data
                    else:
                        st.error(f"Error: {resp.json().get('detail', resp.text)}")
                        st.session_state.pop("_jira_preview", None)
                except Exception as e:
                    st.error(f"Fetch failed: {e}")
                    st.session_state.pop("_jira_preview", None)

    # ── Preview fetched issue (persists across reruns) ────────────────
    if "_jira_preview" in st.session_state:
        data = st.session_state._jira_preview
        summary = data.get("summary", "")
        description = data.get("description", "")
        st.success(f"Fetched **{data.get('key')}** ({data.get('issue_type', '')}) — {data.get('status', '')}  ·  Description: {len(description)} chars")
        with st.expander(f"📋 Preview: {data.get('key', '')} — {summary[:60]}", expanded=True):
            pcol1, pcol2 = st.columns([1, 1])
            with pcol1:
                st.markdown(f"**Issue Key:** {data.get('key', '')}")
                st.markdown(f"**Type:** {data.get('issue_type', '—')}")
            with pcol2:
                st.markdown(f"**Status:** {data.get('status', '—')}")
                st.markdown(f"**Source:** {data.get('source', '—')}")
            st.markdown("---")
            st.markdown(f"**Summary:** {summary}")
            if description:
                st.markdown("**Description:**")
                # Render full description preserving newlines as <br>
                desc_html = description.replace("\n", "<br>")
                st.markdown(desc_html, unsafe_allow_html=True)
            else:
                st.caption("No description available.")

st.divider()

# ── Helper renderers ────────────────────────────────────────────

def _score_badge(score) -> str:
    score = int(score) if score else 0
    cls = "score-high" if score >= 80 else ("score-mid" if score >= 60 else "score-low")
    return f'<span class="score-badge {cls}">{score}/100</span>'


def _invest_flags(item: dict) -> str:
    dims = ["independent", "negotiable", "valuable", "estimable", "small", "testable"]
    html = ""
    for d in dims:
        ok = item.get(d, True)
        cls = "invest-pass" if ok else "invest-fail"
        html += f'<span class="invest-flag {cls}">{d[0].upper()}</span>'
    return html


def _render_quality_gates(result: dict):
    """Render the 9-gate quality dashboard with pre/post comparison."""
    post_gates = result.get("post_gate_results", {})
    pre_gates = result.get("pre_gate_results", {})
    comparison = result.get("gate_comparison", [])

    if not post_gates and not pre_gates:
        return

    overall = post_gates.get("overall_score", result.get("overall_quality_score", 0))
    passed = post_gates.get("gates_passed", 0)
    total = post_gates.get("gates_total", 9)
    blocking = post_gates.get("blocking_gates", [])

    st.markdown(f'<div class="section-hdr">🏛️ Quality Gate Dashboard &nbsp;&nbsp;{_score_badge(overall)}&nbsp;&nbsp;({passed}/{total} gates passed)</div>', unsafe_allow_html=True)

    if blocking:
        st.warning(f"Blocking gates: {', '.join(blocking)}")

    # Gate comparison table with reason column
    if comparison:
        import pandas as pd
        df = pd.DataFrame(comparison)
        cols = ["gate_name", "pre_score", "post_score", "delta", "post_pass", "status"]
        if "reason" in df.columns:
            cols.append("reason")
        df = df[cols]
        col_names = ["Gate", "Pre-Score", "Post-Score", "Delta", "Pass", "Status"]
        if "reason" in cols:
            col_names.append("Reason")
        df.columns = col_names
        df["Pass"] = df["Pass"].map({True: "✅", False: "❌"})
        df["Delta"] = df["Delta"].apply(lambda d: f"+{d}" if d > 0 else str(d))
        st.dataframe(df, width='stretch', hide_index=True)

    # Expandable per-gate details with reason, suggested_fix, and sub-scores
    gate_results = post_gates.get("gate_results", {})
    pre_gate_results = pre_gates.get("gate_results", {}) if isinstance(pre_gates, dict) else {}
    if gate_results:
        for gate_id in sorted(gate_results.keys()):
            gr = gate_results[gate_id]
            pre_gr = pre_gate_results.get(gate_id, {})
            status_icon = "✅" if gr.get("pass") else "❌"
            post_score = gr.get("score", 0)
            pre_score = pre_gr.get("score", post_score)
            delta = post_score - pre_score
            delta_str = f"(+{delta})" if delta > 0 else f"({delta})" if delta < 0 else ""
            label = f"{status_icon} {gr.get('gate_name', gate_id)} — {post_score}/100 {delta_str}"

            with st.expander(label, expanded=not gr.get("pass", True)):
                col_pre, col_post = st.columns(2)
                with col_pre:
                    st.metric("Pre-Score", pre_score)
                with col_post:
                    st.metric("Post-Score", post_score, delta=delta if delta != 0 else None)

                # Show reason and suggested fix
                reason = gr.get("reason", "")
                fix = gr.get("suggested_fix", "")
                if reason:
                    st.caption(f"💡 {reason}")
                if fix and fix != "No action needed":
                    st.caption(f"🔧 Fix: {fix}")

                # Show rich sub-scores per gate type
                _render_gate_subscore(gate_id, gr)

                # Show per-story breakdown if available
                per_story = gr.get("per_story", [])
                if per_story and len(per_story) <= 20:
                    for ps in per_story[:10]:
                        sid = ps.get("story_id", "?")
                        if "risk_level" in ps:
                            st.caption(f"  {sid}: risk={ps['risk_level']} (score={ps.get('risk_score', '?')})")
                        elif "moscow" in ps:
                            st.caption(f"  {sid}: {ps['moscow']} (clarity={ps.get('clarity', '?')})")
                        elif "issues" in ps and ps["issues"]:
                            st.caption(f"  {sid}: {'; '.join(ps['issues'][:3])}")
                        elif "score" in ps:
                            st.caption(f"  {sid}: score={ps['score']}")


def _render_gate_subscore(gate_id: str, gr: dict):
    """Render gate-specific sub-score details."""
    if gate_id == "gate_1_6cs":
        dims = gr.get("dimensions", {})
        if dims:
            parts = [f"{k.title()}={v}/5" for k, v in dims.items()]
            st.caption(f"  Dimensions: {', '.join(parts)}")
    elif gate_id == "gate_2_regulatory":
        checks = gr.get("checks", [])
        if checks:
            failed = [c["check"] for c in checks if not c.get("found")]
            if failed:
                st.caption(f"  Missing: {'; '.join(failed[:3])}")
    elif gate_id == "gate_5_feasibility":
        dims = gr.get("dimensions", {})
        if dims:
            parts = [f"{k.replace('_', ' ').title()}={v}/5" for k, v in dims.items()]
            st.caption(f"  Dimensions: {', '.join(parts)}")
    elif gate_id == "gate_6_security":
        cats = gr.get("categories", {})
        if cats:
            missing = [k.replace('_', ' ').title() for k, v in cats.items() if not v.get("found")]
            if missing:
                st.caption(f"  Missing controls: {', '.join(missing)}")
    elif gate_id == "gate_7_duplicate":
        dups = gr.get("duplicates", [])
        for d in dups[:3]:
            st.caption(f"  {d.get('message', '')}")
    elif gate_id == "gate_8_test_readiness":
        per_story = gr.get("per_story", [])
        if per_story:
            dim_names = ["ac_quality", "test_data", "environment", "automation"]
            avgs = {d: round(sum(ps.get(d, 0) for ps in per_story) / max(len(per_story), 1), 1) for d in dim_names}
            parts = [f"{k.replace('_', ' ').title()}={v}/5" for k, v in avgs.items()]
            st.caption(f"  Avg dimensions: {', '.join(parts)}")


def _render_issues_detected(result: dict):
    """Render merged issues: NLP findings + pre-refinement gate diagnostics."""
    nlp = result.get("nlp_preprocess", {})
    pre_gates = result.get("pre_gate_results", {})
    gate_results = pre_gates.get("gate_results", {}) if isinstance(pre_gates, dict) else {}

    has_nlp = nlp and nlp.get("total_issues", 0) > 0
    has_gate_issues = any(
        not gr.get("pass", True) for gr in gate_results.values()
    )

    if not has_nlp and not has_gate_issues:
        return

    st.markdown('<div class="section-hdr">⚠️ Issues Detected (Pre-Refinement)</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        # NLP findings
        vague = nlp.get("vague_language", [])
        criteria = nlp.get("criteria_issues", [])
        if vague:
            st.markdown("**🔤 Vague Language**")
            for v in vague:
                words_html = " ".join(f'<span class="nlp-tag">{w}</span>' for w in v.get("vague_words", []))
                st.markdown(f"- **{v.get('story_id', '?')}**: {words_html}", unsafe_allow_html=True)
        if criteria:
            st.markdown("**📋 Acceptance Criteria Issues**")
            for c in criteria:
                for iss in c.get("issues", []):
                    st.markdown(f"- **{c.get('story_id', '?')}**: {iss}")

        # Gate 1 (6Cs) per-story issues
        g1 = gate_results.get("gate_1_6cs", {})
        if g1 and not g1.get("pass", True):
            g1_issues = [(ps["story_id"], ps["issues"]) for ps in g1.get("per_story", []) if ps.get("issues")]
            if g1_issues:
                st.markdown("**📏 6Cs Quality Issues**")
                for sid, issues in g1_issues[:5]:
                    st.markdown(f"- **{sid}**: {'; '.join(issues[:3])}")

    with col2:
        dups = nlp.get("duplicates", [])
        contras = nlp.get("contradictions", [])
        if dups:
            st.markdown("**🔁 Potential Duplicates**")
            for d in dups:
                st.markdown(f"- {d.get('message', '')}")
        if contras:
            st.markdown("**⚠️ Contradictions**")
            for ct in contras:
                st.markdown(f"- {ct.get('message', '')}")

        # Failing gate reasons
        failing = [(gid, gr) for gid, gr in gate_results.items() if not gr.get("pass", True)]
        if failing:
            st.markdown("**🚨 Failing Gate Diagnostics**")
            for gid, gr in failing[:6]:
                reason = gr.get("reason", gr.get("details", ""))
                fix = gr.get("suggested_fix", "")
                st.markdown(f"- **{gr.get('gate_name', gid)}**: {reason}")
                if fix and fix != "No action needed":
                    st.caption(f"  → {fix}")

    st.divider()


def _render_validation(result: dict):
    """Render the validation summary section with separated metrics."""
    critique = result.get("critique_feedback", "")
    llm_pre = result.get("llm_pre_score", 0)
    llm_post = result.get("llm_post_score", 0)
    gate_score = result.get("post_gate_results", {}).get("overall_score", 0)
    improvement = result.get("improvement_score", round(llm_post - llm_pre, 1))
    improvement_pct = result.get("improvement_percentage", 0)
    blocking = result.get("post_gate_results", {}).get("blocking_gates", [])
    compliance_passed = result.get("validation_passed", len(blocking) == 0)
    gates_passed = result.get("post_gate_results", {}).get("gates_passed", 0)
    gates_total = result.get("post_gate_results", {}).get("gates_total", 9)

    # Section header
    if compliance_passed:
        status_text = f"✅ All Quality Gates Passed ({gates_passed}/{gates_total})"
    else:
        status_text = f"⚠️ Compliance Blocked by {len(blocking)} Quality Gate{'s' if len(blocking) != 1 else ''}"

    st.markdown(f'<div class="section-hdr">📊 Validation Summary &nbsp;&nbsp;{status_text}</div>', unsafe_allow_html=True)

    # Improvement descriptor
    if improvement > 2:
        imp_label = "📈 Improved"
    elif improvement > 0:
        imp_label = "📊 Minor improvement"
    elif improvement == 0:
        imp_label = "➡️ No change"
    else:
        imp_label = "📉 Regression"

    # Requirement Quality Improvement
    imp_sign = "+" if improvement > 0 else ""
    st.markdown(f"**Requirement Quality:** Pre: {int(llm_pre)}/100 → Post: {int(llm_post)}/100 &nbsp;|&nbsp; {imp_label} ({imp_sign}{improvement}, {improvement_pct}%)")

    # Quality Gate Compliance
    st.markdown(f"**Quality Gate Compliance:** {gates_passed}/{gates_total} gates passed &nbsp;|&nbsp; Gate Score: {int(gate_score)}/100")

    # Blocking gate reasons
    if blocking:
        st.warning(f"**Blocking gates:** {', '.join(blocking)}")
        gate_results = result.get("post_gate_results", {}).get("gate_results", {})
        for gid in blocking:
            gr = gate_results.get(gid, {})
            reason = gr.get("reason", "")
            fix = gr.get("suggested_fix", "")
            name = gr.get("gate_name", gid)
            msg = f"**{name}** (score: {gr.get('score', 0)})"
            if reason:
                msg += f" — {reason}"
            if fix and fix != "No action needed":
                msg += f" → Fix: {fix}"
            st.caption(msg)

    if critique:
        st.caption(critique)

    # INVEST compliance
    invest = result.get("invest_compliance", [])
    if invest:
        st.markdown("**✅ INVEST Compliance**")
        for item in invest:
            if isinstance(item, dict):
                sid = item.get("story_id", "?")
                st.markdown(f"**{sid}**: {_invest_flags(item)}", unsafe_allow_html=True)
                for iss in item.get("issues", []):
                    st.markdown(f"&nbsp;&nbsp;&nbsp;↳ {iss}")
            else:
                st.markdown(f"- {item}")


def _format_ac_html(ac: str) -> str:
    """Format a single acceptance criterion with AC ID and BDD keyword highlighting."""
    import re
    # Bold the AC ID prefix (AC1:, AC2:, etc.)
    ac = re.sub(r'(?i)^(AC\d+)\s*[:\-]\s*', r'<span class="ac-id">\1:</span> ', ac)
    # Highlight Given/When/Then keywords
    ac = re.sub(r'(?i)\b(Given)\b', r'<span class="gwt-label">Given</span>', ac)
    ac = re.sub(r'(?i)\b(When)\b', r'<span class="gwt-label">When</span>', ac)
    ac = re.sub(r'(?i)\b(Then)\b', r'<span class="gwt-label">Then</span>', ac)
    return ac


def _render_ac_block(acs: list, label: str = "Acceptance Criteria") -> str:
    """Build HTML for an AC block with BDD formatting."""
    if not acs:
        return ""
    items = []
    for ac in (acs if isinstance(acs, list) else [str(acs)]):
        items.append(f"<li>{_format_ac_html(ac)}</li>")
    return f'<div class="ac-block"><strong>{label}:</strong><ul>{"".join(items)}</ul></div>'


def _render_stories(result: dict):
    """Render refined user stories with original/refined diff comparison."""
    stories = result.get("user_stories", [])
    original_stories = result.get("original_stories", [])
    improvement_notes = result.get("improvement_notes", [])

    orig_map = {s.get("story_id", ""): s for s in original_stories if isinstance(s, dict)}
    notes_map = {n.get("story_id", ""): n.get("changes", "") for n in improvement_notes if isinstance(n, dict)}

    st.markdown(f'<div class="section-hdr">📝 Refined User Stories ({len(stories)})</div>', unsafe_allow_html=True)

    if not isinstance(stories, list) or not stories:
        st.warning("No user stories generated.")
        return

    for idx, story in enumerate(stories):
        if not isinstance(story, dict):
            st.write(story)
            continue

        sid = story.get("story_id", f"US-{idx+1}")
        title = story.get("title", "User Story")
        desc = story.get("description", "")
        acs = story.get("acceptance_criteria", [])
        orig = orig_map.get(sid)
        note = notes_map.get(sid)

        with st.expander(f"**{sid}** — {title}", expanded=(idx < 8)):
            # Show diff view when description or acceptance criteria changed
            orig_desc = orig.get("description", "") if orig else ""
            orig_acs = orig.get("acceptance_criteria", []) if orig else []
            has_desc_change = orig and orig_desc != desc
            has_ac_change = orig and orig_acs != acs

            if has_desc_change or has_ac_change:
                ocol, rcol = st.columns(2)
                with ocol:
                    st.markdown('<span class="diff-orig">Original Story</span>', unsafe_allow_html=True)
                    st.markdown(f'<div class="desc-block">{orig_desc}</div>', unsafe_allow_html=True)
                    if orig_acs:
                        st.markdown(_render_ac_block(orig_acs, "Original Criteria"), unsafe_allow_html=True)
                with rcol:
                    st.markdown('<span class="diff-add">Refined Story</span>', unsafe_allow_html=True)
                    st.markdown(f'<div class="desc-block">{desc}</div>', unsafe_allow_html=True)
                    if acs:
                        st.markdown(_render_ac_block(acs, "Acceptance Criteria"), unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="desc-block"><strong>Description:</strong> {desc}</div>', unsafe_allow_html=True)
                if acs:
                    st.markdown(_render_ac_block(acs, "Acceptance Criteria"), unsafe_allow_html=True)

            if note:
                st.info(f"💡 **Improvements:** {note}")


def _build_txt_report(res: dict) -> str:
    llm_pre = res.get("llm_pre_score", 0)
    llm_post = res.get("llm_post_score", 0)
    improvement = res.get("improvement_score", round(llm_post - llm_pre, 1))
    improvement_pct = res.get("improvement_percentage", 0)
    gate_score = res.get("post_gate_results", {}).get("overall_score", 0)
    blocking = res.get("post_gate_results", {}).get("blocking_gates", [])
    gates_passed = res.get("post_gate_results", {}).get("gates_passed", 0)
    gates_total = res.get("post_gate_results", {}).get("gates_total", 9)
    compliance_passed = res.get("validation_passed", len(blocking) == 0)

    imp_sign = "+" if improvement > 0 else ""
    lines = [
        "=" * 60,
        "DeepSpeci Analysis Report",
        "=" * 60,
        f"\nDocument Type : {res.get('document_type', '—')}",
        f"Domain        : {res.get('domain', '—')}",
        f"\n--- Requirement Quality Improvement ---",
        f"LLM Pre-Score : {llm_pre} / 100",
        f"LLM Post-Score: {llm_post} / 100",
        f"Improvement   : {imp_sign}{improvement} ({improvement_pct}%)",
        f"\n--- Quality Gate Compliance ---",
        f"Gate Score    : {gate_score} / 100",
        f"Gates Passed  : {gates_passed} / {gates_total}",
        f"Compliance    : {'Passed' if compliance_passed else 'Blocked'}",
    ]
    if blocking:
        lines.append(f"Blocking Gates: {', '.join(blocking)}")
    tt = res.get("total_time_seconds")
    if tt:
        lines.append(f"Pipeline Time : {tt}s")

    # Quality Gate Summary
    comparison = res.get("gate_comparison", [])
    if comparison:
        lines += [f"\n{'─' * 40}", "QUALITY GATES", f"{'─' * 40}"]
        lines.append(f"{'Gate':<25} {'Pre':>5} {'Post':>5} {'Delta':>6} {'Pass':>5}  Reason")
        lines.append("─" * 90)
        for row in comparison:
            name = row.get("gate_name", "?")[:24]
            pre = row.get("pre_score", 0)
            post = row.get("post_score", 0)
            delta = row.get("delta", 0)
            passed = "✓" if row.get("post_pass") else "✗"
            d_str = f"+{delta}" if delta > 0 else str(delta)
            reason = row.get("reason", "")
            lines.append(f"{name:<25} {pre:>5} {post:>5} {d_str:>6} {passed:>5}  {reason}")

    # NLP pre-processing findings
    nlp = res.get("nlp_preprocess", {})
    if nlp.get("total_issues", 0) > 0:
        lines += [f"\n{'─' * 40}", "NLP PRE-PROCESSING", f"{'─' * 40}"]
        for v in nlp.get("vague_language", []):
            lines.append(f"  • {v.get('story_id','')}: Vague words — {', '.join(v.get('vague_words', []))}")
        for c in nlp.get("criteria_issues", []):
            for iss in c.get("issues", []):
                lines.append(f"  • {c.get('story_id','')}: {iss}")
        for d in nlp.get("duplicates", []):
            lines.append(f"  • {d.get('message', '')}")
        for ct in nlp.get("contradictions", []):
            lines.append(f"  • {ct.get('message', '')}")

    lines += [f"\n{'─' * 40}", "VALIDATION REPORT", f"{'─' * 40}"]
    if res.get("critique_feedback"):
        lines.append(f"\nCritique: {res['critique_feedback']}")

    lines.append("\nAmbiguities:")
    for a in res.get("ambiguity_report", []):
        if isinstance(a, dict):
            for iss in a.get("issues", []):
                lines.append(f"  • {a.get('story_id','')}: {iss}")
        else:
            lines.append(f"  • {a}")

    lines.append("\nConflicts:")
    for c in res.get("conflict_report", []):
        lines.append(f"  • {c.get('description', c) if isinstance(c, dict) else c}")

    lines.append("\nDuplications:")
    for d in res.get("duplication_report", []):
        lines.append(f"  • {d}")

    lines += [f"\n{'─' * 40}", "REFINED USER STORIES", f"{'─' * 40}"]
    n_map = {n.get("story_id", ""): n.get("changes", "") for n in res.get("improvement_notes", []) if isinstance(n, dict)}
    for s in res.get("user_stories", []):
        if isinstance(s, dict):
            sid = s.get("story_id", "?")
            lines.append(f"\n[{sid}] {s.get('title', '')}")
            lines.append(f"  {s.get('description', '')}")
            lines.append("  Acceptance Criteria:")
            for ac in s.get("acceptance_criteria", []):
                lines.append(f"    - {ac}")
            if sid in n_map:
                lines.append(f"  Improvements: {n_map[sid]}")
    return "\n".join(lines)


# ── SSE progress consumer ──────────────────────────────────────

def _consume_sse(input_text: str, result_container: dict, progress_updates: list, done_event: threading.Event):
    """Consume SSE stream from the backend in a background thread."""
    try:
        resp = requests.post(
            f"{BACKEND}/process/stream",
            json={"text": input_text},
            stream=True,
            timeout=600,
        )
        for line in resp.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data: "):
                continue
            payload = json.loads(line[6:])
            event = payload.get("event")
            if event == "started":
                result_container["task_id"] = payload.get("task_id", "")
            elif event == "progress":
                progress_updates.append(payload)
            elif event == "complete":
                result_container["result"] = payload.get("result", {})
                progress_updates.append({"event": "progress", "stage": "Pipeline complete", "percent": 100})
                break
            elif event == "cancelled":
                result_container["cancelled"] = True
                break
            elif event == "error":
                result_container["error"] = payload.get("detail", "Unknown error")
                break
    except requests.exceptions.ConnectionError:
        result_container["error"] = "Could not connect to the Backend API. Make sure FastAPI is running on port 8000."
    except Exception as e:
        result_container["error"] = str(e)
    finally:
        done_event.set()


# ── Main analysis button ────────────────────────────────────────

# Persistent session state for pipeline lifecycle
for _key, _default in [
    ("pipeline_running", False),
    ("active_task_id", None),
    ("_sse_result", {}),       # shared dict written by SSE thread
    ("_sse_progress", []),     # shared list written by SSE thread
    ("_sse_done", None),       # threading.Event
    ("pipeline_result", None), # final snapshot for rendering
]:
    if _key not in st.session_state:
        st.session_state[_key] = _default

col_run, col_cancel = st.columns([4, 1])
with col_run:
    run_clicked = st.button(
        "🚀 Run DeepSpeci Analysis",
        type="primary",
        width='stretch',
        disabled=st.session_state.pipeline_running,
    )
with col_cancel:
    cancel_clicked = st.button(
        "⛔ Cancel",
        type="secondary",
        width='stretch',
        disabled=not st.session_state.pipeline_running,
    )

# ── Handle Cancel click ─────────────────────────────────────────
if cancel_clicked and st.session_state.active_task_id:
    try:
        requests.post(
            f"{BACKEND}/process/cancel",
            params={"task_id": st.session_state.active_task_id},
            timeout=5,
        )
    except Exception:
        pass
    # Don't reset running state here — the SSE stream will report
    # "cancelled" and the polling block below handles cleanup.

# ── Handle Run click — launch SSE thread ────────────────────────
if run_clicked:
    if not st.session_state.input_text:
        st.error("Please provide input text via one of the methods above.")
    else:
        st.session_state.pipeline_running = True
        st.session_state.active_task_id = None
        st.session_state.pipeline_result = None
        # Shared mutable objects survive Streamlit reruns
        st.session_state._sse_result = {}
        st.session_state._sse_progress = []
        st.session_state._sse_done = threading.Event()

        sse_thread = threading.Thread(
            target=_consume_sse,
            args=(
                st.session_state.input_text,
                st.session_state._sse_result,
                st.session_state._sse_progress,
                st.session_state._sse_done,
            ),
            daemon=True,
        )
        sse_thread.start()
        st.rerun()  # immediately rerun so the polling block below kicks in

# ── Polling block — runs every rerun while pipeline is active ───
if st.session_state.pipeline_running and st.session_state._sse_done is not None:
    progress_bar = st.progress(0, text="Running pipeline…")
    stage_label = st.empty()

    # Capture task_id as soon as backend sends it
    tid = st.session_state._sse_result.get("task_id")
    if tid and not st.session_state.active_task_id:
        st.session_state.active_task_id = tid

    # Show latest progress
    if st.session_state._sse_progress:
        latest = st.session_state._sse_progress[-1]
        pct = latest.get("percent", 0)
        stage = latest.get("stage", "")
        progress_bar.progress(min(pct / 100.0, 0.99), text=f"{stage} ({pct}%)")
        stage_label.caption(f"🔄 {stage}")

    if st.session_state._sse_done.is_set():
        # ── Pipeline finished — determine outcome ───────────
        rc = st.session_state._sse_result
        st.session_state.pipeline_running = False
        st.session_state.active_task_id = None

        if rc.get("cancelled"):
            progress_bar.empty()
            stage_label.empty()
            st.warning("⛔ Pipeline was cancelled.")
        elif "error" in rc:
            progress_bar.empty()
            stage_label.empty()
            st.error(rc["error"])
        elif "result" in rc:
            st.session_state.pipeline_result = rc["result"]
            progress_bar.progress(1.0, text="✅ Complete!")
            stage_label.empty()
        else:
            progress_bar.empty()
            stage_label.empty()
            st.error("No result received from pipeline.")
    else:
        # Still running — schedule another rerun after a short delay
        time.sleep(0.5)
        st.rerun()

# ── Render results (persisted in session state) ─────────────────
if st.session_state.pipeline_result is not None:
    result = st.session_state.pipeline_result
    total_time = result.get("total_time_seconds")

    # ── Metadata tiles ──────────────────────────────
    pre_gate_score = result.get("pre_gate_results", {}).get("overall_score", 0)
    post_gate_score = result.get("post_gate_results", {}).get("overall_score", 0)
    llm_pre = result.get("llm_pre_score", 0)
    llm_post = result.get("llm_post_score", 0)
    improvement = result.get("improvement_score", round(llm_post - llm_pre, 1))
    improvement_pct = result.get("improvement_percentage", 0)
    blocking = result.get("post_gate_results", {}).get("blocking_gates", [])
    compliance_passed = result.get("validation_passed", len(blocking) == 0)
    gates_passed = result.get("post_gate_results", {}).get("gates_passed", 0)
    gates_total = result.get("post_gate_results", {}).get("gates_total", 9)

    # Improvement badge
    if improvement > 0:
        imp_display = f'+{improvement} ({improvement_pct}%)'
        imp_color = "score-high"
    elif improvement == 0:
        imp_display = 'No change'
        imp_color = "score-mid"
    else:
        imp_display = f'{improvement}'
        imp_color = "score-low"

    # Compliance badge
    if compliance_passed:
        comp_display = f"✅ {gates_passed}/{gates_total} Passed"
    else:
        comp_display = f"⚠️ {len(blocking)} Blocking"

    st.markdown(f"""
    <div class="metric-row">
        <div class="metric-tile"><div class="label">Document Type</div><div class="value">{result.get("document_type", "—")}</div></div>
        <div class="metric-tile"><div class="label">Domain</div><div class="value">{result.get("domain", "—")}</div></div>
        <div class="metric-tile"><div class="label">Pre-Refinement (LLM)</div><div class="value">{_score_badge(llm_pre)}</div></div>
        <div class="metric-tile"><div class="label">Post-Refinement (LLM)</div><div class="value">{_score_badge(llm_post)}</div></div>
        <div class="metric-tile"><div class="label">Improvement</div><div class="value"><span class="score-badge {imp_color}">{imp_display}</span></div></div>
        <div class="metric-tile"><div class="label">Gate Compliance</div><div class="value">{comp_display}</div></div>
        <div class="metric-tile"><div class="label">Gate Score</div><div class="value">{_score_badge(post_gate_score)}</div></div>
        <div class="metric-tile"><div class="label">Pipeline Time</div><div class="value">{f"{total_time}s" if total_time else "—"}</div></div>
        <div class="metric-tile"><div class="label">Stories</div><div class="value">{len(result.get("user_stories", []))}</div></div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ── 1. Input Requirement ────────────────────────
    raw_input = result.get("raw_input", "")
    if raw_input:
        with st.expander("📄 Input Requirement", expanded=False):
            st.text(raw_input[:3000] + ("…" if len(raw_input) > 3000 else ""))

    # ── 2. Issues Detected (NLP + pre-refinement gate issues) ──
    _render_issues_detected(result)

    # ── 3. Refined Requirement (user stories) ───────
    _render_stories(result)

    st.divider()

    # ── 4. Quality Analysis (gates + validation) ────
    _render_quality_gates(result)

    st.divider()

    _render_validation(result)

    st.divider()

    # ── Downloads ───────────────────────────────────
    dl1, dl2, dl3, dl4 = st.columns(4)
    with dl1:
        st.download_button(
            "📥 Download TXT Report",
            data=_build_txt_report(result),
            file_name="deepspeci_report.txt",
            mime="text/plain",
            width='stretch',
        )
    with dl2:
        st.download_button(
            "📥 Export Full JSON",
            data=json.dumps(result, indent=2),
            file_name="deepspeci_output.json",
            mime="application/json",
            width='stretch',
        )
    with dl3:
        stories_only = {
            "domain": result.get("domain", ""),
            "user_stories": result.get("user_stories", []),
        }
        st.download_button(
            "📥 Stories Only (JSON)",
            data=json.dumps(stories_only, indent=2),
            file_name="deepspeci_stories.json",
            mime="application/json",
            width='stretch',
        )
    with dl4:
        from tools.traceability import PipelineTrace, build_trace_zip
        trace = PipelineTrace(result.get("raw_input", ""))
        trace.record("final_result", {
            "gate_comparison": result.get("gate_comparison", []),
            "overall_quality_score": result.get("overall_quality_score", 0),
            "validation_passed": result.get("validation_passed", False),
            "improvement_score": result.get("improvement_score", 0),
            "improvement_percentage": result.get("improvement_percentage", 0),
            "story_count": len(result.get("user_stories", [])),
        })
        zip_bytes = build_trace_zip(trace, result.get("gate_comparison", []))
        st.download_button(
            "📥 Trace ZIP",
            data=zip_bytes,
            file_name="deepspeci_trace.zip",
            mime="application/zip",
            width='stretch',
        )

    # ── Jira push ───────────────────────────────────
    with st.expander("🚀 Push Stories to Jira", expanded=False):
        st.caption("Push refined user stories as Jira issues.")
        proj_key = st.text_input("Jira Project Key", placeholder="PROJ")
        if st.button("Push All Stories to Jira"):
            if not proj_key.strip():
                st.error("Enter a project key.")
            else:
                successes = 0
                for s in result.get("user_stories", []):
                    if not isinstance(s, dict):
                        continue
                    # Build full description with acceptance criteria in BDD format
                    import re as _re
                    desc_parts = [s.get("description", "")]
                    acs = s.get("acceptance_criteria", [])
                    if acs:
                        desc_parts.append("\nAcceptance Criteria")
                        for i, ac in enumerate(acs if isinstance(acs, list) else [str(acs)], 1):
                            # Avoid double-prefixing if AC already has an ID
                            if _re.match(r'(?i)^AC\d+\s*[:\-]', ac):
                                desc_parts.append(ac)
                            else:
                                desc_parts.append(f"AC{i}: {ac}")
                    full_desc = "\n".join(desc_parts)
                    print(f"[Jira Push] {s.get('story_id','?')}: desc_len={len(full_desc)}, ac_count={len(acs)}, payload_bytes={len(full_desc.encode('utf-8'))}")
                    try:
                        r = requests.post(f"{BACKEND}/jira/create", json={
                            "project_key": proj_key.strip(),
                            "summary": f"[{s.get('story_id','')}] {s.get('title','')}",
                            "description": full_desc,
                            "issue_type": "Story",
                        }, timeout=30)
                        if r.status_code == 200:
                            successes += 1
                    except Exception:
                        pass
                st.success(f"Created {successes}/{len(result.get('user_stories',[]))} Jira issues.")
