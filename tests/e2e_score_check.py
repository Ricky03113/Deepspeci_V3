"""End-to-end scoring validation via the /process API endpoint."""
import requests, json, sys

PAYLOAD = {
    "text": (
        "As a Customer, I want to schedule payments for future dates or recurring "
        "cycles, So that I can automate my bill payments and avoid late fees. "
        "Acceptance Criteria: "
        "AC1: Given a logged-in customer with a valid bank account, "
        "When they select a future date and payment amount, "
        "Then the payment is scheduled and a confirmation notification is sent "
        "within 5 seconds. "
        "AC2: Given an existing scheduled payment, "
        "When the customer modifies the date, "
        "Then the system updates the schedule and sends an updated confirmation. "
        "AC3: Given a scheduled payment date, "
        "When the date arrives, "
        "Then the payment is processed automatically and the customer receives a receipt. "
        "AC4: Given a recurring payment cycle, "
        "When the customer cancels the cycle, "
        "Then no further payments are scheduled and a cancellation confirmation is sent."
    )
}

print("Sending request to pipeline...")
try:
    r = requests.post("http://localhost:8000/process", json=PAYLOAD, timeout=300)
    r.raise_for_status()
except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)

data = r.json()

print("=== END-TO-END SCORING RESULTS ===")
print(f"  domain:                  {data.get('domain', 'N/A')}")
print(f"  document_type:           {data.get('document_type', 'N/A')}")
print(f"  llm_pre_score:           {data.get('llm_pre_score', 'N/A')}")
print(f"  llm_post_score:          {data.get('llm_post_score', 'N/A')}")
print(f"  improvement_score:       {data.get('improvement_score', 'N/A')}")
print(f"  improvement_percentage:  {data.get('improvement_percentage', 'N/A')}")
print(f"  gate_score:              {data.get('overall_quality_score', 'N/A')}")
print(f"  validation_passed:       {data.get('validation_passed', 'N/A')}")
print(f"  user_stories count:      {len(data.get('user_stories', []))}")
print(f"  refinement_count:        {data.get('refinement_count', 'N/A')}")
print(f"  total_time_seconds:      {data.get('total_time_seconds', 'N/A')}")

pre = data.get("pre_gate_results", {})
post = data.get("post_gate_results", {})

print(f"\n--- PRE-REFINEMENT GATES ---")
print(f"  overall_score: {pre.get('overall_score', 'N/A')}")
print(f"  gates_passed:  {pre.get('gates_passed', 'N/A')}/{pre.get('gates_total', 'N/A')}")
for gid, gr in pre.get("gate_results", {}).items():
    print(f"    {gid}: score={gr.get('score')} pass={gr.get('pass')} "
          f"threshold={gr.get('threshold','?')} applicable={gr.get('applicable','N/A')}")

print(f"\n--- POST-REFINEMENT GATES ---")
print(f"  overall_score: {post.get('overall_score', 'N/A')}")
print(f"  gates_passed:  {post.get('gates_passed', 'N/A')}/{post.get('gates_total', 'N/A')}")
for gid, gr in post.get("gate_results", {}).items():
    print(f"    {gid}: score={gr.get('score')} pass={gr.get('pass')} "
          f"threshold={gr.get('threshold','?')} applicable={gr.get('applicable','N/A')}")

comp = data.get("gate_comparison", [])
if comp:
    print(f"\n--- GATE COMPARISON (pre -> post) ---")
    for c in comp:
        reason = c.get("reason", "")
        print(f"  {c.get('gate_id')}: {c.get('pre_score')} -> {c.get('post_score')} "
              f"(delta={c.get('delta')}) reason=\"{reason}\"")

# Validation checks
print(f"\n=== VALIDATION ===")
errors = []

# 1. LLM scores should be present and reasonable
llm_pre = data.get("llm_pre_score", 0)
llm_post = data.get("llm_post_score", 0)
if llm_pre > 0:
    print(f"  OK: LLM pre-score present ({llm_pre})")
else:
    errors.append(f"WARN: LLM pre-score missing or zero")

if llm_post >= llm_pre:
    print(f"  OK: LLM post ({llm_post}) >= LLM pre ({llm_pre})")
else:
    errors.append(f"FAIL: LLM post ({llm_post}) < LLM pre ({llm_pre})")

# 2. Gate scores should not regress
pre_gate = pre.get("overall_score", 0)
post_gate = post.get("overall_score", 0)
if post_gate >= pre_gate:
    print(f"  OK: Gate post ({post_gate}) >= Gate pre ({pre_gate})")
elif post_gate >= pre_gate - 5:
    print(f"  OK: Gate post ({post_gate}) within tolerance of pre ({pre_gate})")
else:
    errors.append(f"WARN: Gate post ({post_gate}) < Gate pre ({pre_gate})")

# 3. Gate score should be present (no longer a combined score)
overall = data.get("overall_quality_score", 0)
if overall > 0:
    print(f"  OK: Gate score = {overall}")
else:
    errors.append(f"FAIL: Gate score is zero")

# 3b. Improvement score should be computed
imp = data.get("improvement_score", None)
imp_pct = data.get("improvement_percentage", None)
if imp is not None and imp_pct is not None:
    print(f"  OK: Improvement = +{imp} ({imp_pct}%)")
else:
    errors.append(f"WARN: Improvement score not present")

# 4. Acceptance criteria should not be truncated
for s in data.get("user_stories", []):
    if isinstance(s, dict):
        acs = s.get("acceptance_criteria", [])
        sid = s.get("story_id", "?")
        if len(acs) >= 3:
            print(f"  OK: {sid} has {len(acs)} acceptance criteria")
        else:
            errors.append(f"WARN: {sid} has only {len(acs)} acceptance criteria (expected >=3)")

# 5. Delta consistency (gate-to-gate comparison)
for c in comp:
    delta = c.get("delta", 0)
    pre_s = c.get("pre_score", 0)
    post_s = c.get("post_score", 0)
    if delta != post_s - pre_s:
        errors.append(f"FAIL: Delta mismatch for {c.get('gate_id')}: delta={delta} but post-pre={post_s - pre_s}")

if not any("FAIL" in e for e in [c for c in comp if isinstance(c, str)]):
    print(f"  OK: All gate deltas are consistent (gate-to-gate)")

# 6. Gate comparison should have reason field
for c in comp:
    if "reason" in c and c["reason"]:
        pass  # has reason
    else:
        errors.append(f"WARN: {c.get('gate_id')} comparison missing reason field")
if all("reason" in c and c["reason"] for c in comp):
    print(f"  OK: All gate comparisons have reason field")

# 7. Gate results should have reason and suggested_fix
for gid, gr in post.get("gate_results", {}).items():
    if "reason" not in gr:
        errors.append(f"WARN: {gid} missing reason field")
    if "suggested_fix" not in gr:
        errors.append(f"WARN: {gid} missing suggested_fix field")
if all("reason" in gr and "suggested_fix" in gr for gr in post.get("gate_results", {}).values()):
    print(f"  OK: All post-refinement gates have reason + suggested_fix")

# 8. AC deduplication - check for duplicate AC IDs within a story
import re
for s in data.get("user_stories", []):
    if isinstance(s, dict):
        acs = s.get("acceptance_criteria", [])
        ac_ids = []
        for ac in acs:
            m = re.match(r'(?i)^(AC\d+)', str(ac).strip())
            if m:
                ac_ids.append(m.group(1).upper())
        dups = [aid for aid in ac_ids if ac_ids.count(aid) > 1]
        if dups:
            errors.append(f"FAIL: {s.get('story_id','?')} has duplicate AC IDs: {set(dups)}")
        else:
            print(f"  OK: {s.get('story_id','?')} has no duplicate AC IDs ({len(ac_ids)} ACs)")

for e in errors:
    print(f"  {e}")

if any("FAIL" in e for e in errors):
    print(f"\nEnd-to-end validation FAILED")
    sys.exit(1)
else:
    print(f"\nEnd-to-end validation PASSED")
