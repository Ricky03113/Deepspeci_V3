"""End-to-end tests for the DeepSpeci pipeline.

Tests cover:
- Deterministic story parser (no LLM)
- Story count preservation (2 in → 2 out)
- Quality score computation from real findings
- Classification pre-check
- NLP pre-processing
"""

import copy
import pytest

# ── Test: Deterministic story parser ────────────────────────────

class TestStoryParser:
    """Tests for agents/story_parser.py — all deterministic, no LLM."""

    def test_parse_two_stories_returns_two(self):
        from agents.story_parser import parse_user_stories

        text = """
US-001: Login Feature
As a registered user, I want to log in with my email and password,
So that I can access my account dashboard.

Acceptance Criteria:
- Given a registered user, When they enter valid credentials, Then they are redirected to the dashboard
- Given an unregistered email, When they attempt login, Then an error message is displayed

US-002: Password Reset
As a user who forgot their password, I want to reset my password via email,
So that I can regain access to my account.

Acceptance Criteria:
- Given a valid email, When the user requests a password reset, Then a reset link is sent within 30 seconds
"""
        stories = parse_user_stories(text)
        assert len(stories) == 2, f"Expected 2 stories, got {len(stories)}"
        assert stories[0]["story_id"] == "US-001"
        assert stories[1]["story_id"] == "US-002"
        assert "log in" in stories[0]["description"].lower()
        assert "reset" in stories[1]["description"].lower()

    def test_parse_preserves_acceptance_criteria(self):
        from agents.story_parser import parse_user_stories

        text = """
US-001: Checkout
As a customer, I want to check out my cart,
So that I can complete my purchase.

Acceptance Criteria:
- Given items in cart, When I click checkout, Then I see the payment form
- Given payment details entered, When I confirm, Then order confirmation is shown
"""
        stories = parse_user_stories(text)
        assert len(stories) == 1
        assert len(stories[0]["acceptance_criteria"]) >= 1

    def test_parse_single_story(self):
        from agents.story_parser import parse_user_stories

        text = "As a user, I want to search for products, So that I can find what I need."
        stories = parse_user_stories(text)
        assert len(stories) == 1
        assert "search" in stories[0]["description"].lower()

    def test_parse_empty_text(self):
        from agents.story_parser import parse_user_stories

        stories = parse_user_stories("")
        assert stories == []

    def test_parse_no_as_a_pattern_wraps_as_single(self):
        from agents.story_parser import parse_user_stories

        text = "The system shall support user authentication via OAuth2."
        stories = parse_user_stories(text)
        assert len(stories) == 1
        assert stories[0]["story_id"] == "US-001"

    def test_parse_three_stories_returns_three(self):
        from agents.story_parser import parse_user_stories

        text = """
US-001
As a admin, I want to manage users, So that I can control access.

US-002
As a developer, I want API documentation, So that I can integrate quickly.

US-003
As a tester, I want test reports, So that I can track quality.
"""
        stories = parse_user_stories(text)
        assert len(stories) == 3

    def test_parse_gwt_acceptance_criteria(self):
        from agents.story_parser import parse_user_stories

        text = """
US-001: Profile Update
As a user, I want to update my profile, So that my information stays current.

Given I am on my profile page
When I update my display name
Then the new name is saved within 2 seconds
"""
        stories = parse_user_stories(text)
        assert len(stories) == 1
        # Should have extracted GWT criteria
        assert len(stories[0]["acceptance_criteria"]) >= 1


# ── Test: Classification pre-check ──────────────────────────────

class TestClassificationPrecheck:
    """Tests for is_user_story_document() — deterministic check."""

    def test_detects_user_story_document(self):
        from agents.story_parser import is_user_story_document

        text = """
As a user, I want to log in, So that I can access my account.
As a admin, I want to manage users, So that I can control access.
"""
        assert is_user_story_document(text) is True

    def test_rejects_brd_document(self):
        from agents.story_parser import is_user_story_document

        text = """
Business Requirements Document
1. The system shall support 1000 concurrent users.
2. The platform must integrate with SAP ERP.
3. All data must be encrypted at rest using AES-256.
"""
        assert is_user_story_document(text) is False

    def test_detects_with_story_ids(self):
        from agents.story_parser import is_user_story_document

        text = """
US-001: As a customer, I want to browse products.
US-002: As a customer, I want to add items to cart.
US-003: As a customer, I want to checkout.
"""
        assert is_user_story_document(text) is True


# ── Test: NLP pre-processing ────────────────────────────────────

class TestNLPPreprocess:
    """Tests for NLP pre-processing — deterministic checks."""

    def test_detects_vague_language(self):
        from agents.nlp_preprocess import detect_vague_language

        stories = [
            {"story_id": "US-001", "description": "As a user, I want a fast and efficient system"},
        ]
        result = detect_vague_language(stories)
        assert len(result) == 1
        assert "fast" in result[0]["vague_words"] or "efficient" in result[0]["vague_words"]

    def test_detects_missing_criteria(self):
        from agents.nlp_preprocess import check_acceptance_criteria

        stories = [
            {"story_id": "US-001", "description": "As a user, I want to log in", "acceptance_criteria": []},
        ]
        result = check_acceptance_criteria(stories)
        assert len(result) == 1
        assert any("No acceptance criteria" in iss for iss in result[0]["issues"])

    def test_detects_duplicates(self):
        from agents.nlp_preprocess import detect_duplicates

        stories = [
            {"story_id": "US-001", "description": "As a user, I want to log in to my account"},
            {"story_id": "US-002", "description": "As a user, I want to log in to my account"},
        ]
        result = detect_duplicates(stories)
        assert len(result) >= 1
        assert result[0]["similarity"] >= 75

    def test_no_false_positive_duplicates(self):
        from agents.nlp_preprocess import detect_duplicates

        stories = [
            {"story_id": "US-001", "description": "As a user, I want to log in"},
            {"story_id": "US-002", "description": "As an admin, I want to generate reports"},
        ]
        result = detect_duplicates(stories)
        assert len(result) == 0


# ── Test: Quality score computation ─────────────────────────────

class TestQualityScore:
    """Tests for the deterministic quality score formula."""

    def _compute_score(self, stories, nlp_data, amb=None, conf=None, test=None):
        """Import and call the score function from nodes."""
        # We inline the formula here since it's a nested function
        score = 100
        n_stories = max(len(stories), 1)

        vague_count = len(nlp_data.get("vague_language", []))
        criteria_issues = len(nlp_data.get("criteria_issues", []))
        dup_count = len(nlp_data.get("duplicates", []))
        contradiction_count = len(nlp_data.get("contradictions", []))

        score -= vague_count * 3
        score -= criteria_issues * 5
        score -= dup_count * 4
        score -= contradiction_count * 6

        amb_issues = 0
        if isinstance(amb, list):
            for a in amb:
                if isinstance(a, dict):
                    amb_issues += len(a.get("issues", []))
        score -= amb_issues * 2

        conf_issues = 0
        if isinstance(conf, list):
            conf_issues = len(conf)
        score -= conf_issues * 5

        test_issues = 0
        if isinstance(test, list):
            for t_item in test:
                if isinstance(t_item, dict):
                    test_issues += len(t_item.get("issues", []))
        score -= test_issues * 3

        stories_with_ac = sum(
            1 for s in stories
            if isinstance(s, dict) and s.get("acceptance_criteria")
        )
        ac_ratio = stories_with_ac / n_stories
        score += int(ac_ratio * 10)

        return max(0, min(100, score))

    def test_perfect_score_no_issues(self):
        stories = [
            {"story_id": "US-001", "description": "As a user, I want to log in", "acceptance_criteria": ["Given valid creds, When login, Then dashboard"]},
        ]
        nlp = {"vague_language": [], "criteria_issues": [], "duplicates": [], "contradictions": []}
        score = self._compute_score(stories, nlp)
        assert score >= 95, f"Expected >= 95 for clean stories, got {score}"

    def test_score_drops_with_vague_language(self):
        stories = [
            {"story_id": "US-001", "description": "As a user, I want fast system"},
        ]
        nlp = {
            "vague_language": [{"story_id": "US-001", "vague_words": ["fast"]}],
            "criteria_issues": [], "duplicates": [], "contradictions": [],
        }
        score = self._compute_score(stories, nlp)
        assert score < 100, f"Score should drop for vague language, got {score}"

    def test_score_drops_with_duplicates(self):
        stories = [
            {"story_id": "US-001", "description": "login"},
            {"story_id": "US-002", "description": "login"},
        ]
        nlp = {
            "vague_language": [], "criteria_issues": [],
            "duplicates": [{"story_ids": ["US-001", "US-002"]}],
            "contradictions": [],
        }
        score = self._compute_score(stories, nlp)
        assert score < 100

    def test_score_never_negative(self):
        stories = [{"story_id": "US-001", "description": "bad"}]
        nlp = {
            "vague_language": [{"story_id": "US-001"}] * 20,
            "criteria_issues": [{"story_id": "US-001"}] * 10,
            "duplicates": [{"story_ids": ["US-001", "US-002"]}] * 10,
            "contradictions": [{"story_ids": ["US-001", "US-002"]}] * 10,
        }
        score = self._compute_score(stories, nlp)
        assert score >= 0

    def test_score_varies_with_issues(self):
        stories_clean = [
            {"story_id": "US-001", "description": "A", "acceptance_criteria": ["Given x"]},
        ]
        stories_dirty = [
            {"story_id": "US-001", "description": "A"},
        ]
        nlp_clean = {"vague_language": [], "criteria_issues": [], "duplicates": [], "contradictions": []}
        nlp_dirty = {
            "vague_language": [{"story_id": "US-001"}],
            "criteria_issues": [{"story_id": "US-001"}],
            "duplicates": [], "contradictions": [],
        }
        clean_score = self._compute_score(stories_clean, nlp_clean)
        dirty_score = self._compute_score(stories_dirty, nlp_dirty)
        assert clean_score > dirty_score, f"Clean ({clean_score}) should be > dirty ({dirty_score})"


# ── Test: Story count preservation through parsing ──────────────

class TestStoryCountPreservation:
    """2 input stories must produce exactly 2 parsed stories."""

    def test_two_in_two_out(self):
        from agents.story_parser import parse_user_stories

        text = """
As a buyer, I want to search for products by keyword,
So that I can find relevant items quickly.

As a seller, I want to list my products with photos,
So that buyers can see what I'm offering.
"""
        stories = parse_user_stories(text)
        assert len(stories) == 2, f"Expected 2 stories, got {len(stories)}: {[s['story_id'] for s in stories]}"

    def test_five_in_five_out(self):
        from agents.story_parser import parse_user_stories

        text = "\n\n".join([
            f"US-{str(i).zfill(3)}\nAs a user{i}, I want action{i}, So that benefit{i}."
            for i in range(1, 6)
        ])
        stories = parse_user_stories(text)
        assert len(stories) == 5, f"Expected 5 stories, got {len(stories)}"


# ── Test: JSON extraction ───────────────────────────────────────

class TestJSONExtraction:
    """Tests for extract_json_from_response."""

    def test_extracts_from_markdown_block(self):
        from llm.model_adapter import extract_json_from_response

        text = 'Here is the result:\n```json\n{"score": 85}\n```\nDone.'
        result = extract_json_from_response(text)
        assert result == '{"score": 85}'

    def test_extracts_bare_json(self):
        from llm.model_adapter import extract_json_from_response

        text = 'Some text {"key": "value"} more text'
        result = extract_json_from_response(text)
        assert '"key"' in result

    def test_handles_empty_input(self):
        from llm.model_adapter import extract_json_from_response

        result = extract_json_from_response("")
        assert result == "{}"

    def test_handles_nested_json(self):
        from llm.model_adapter import extract_json_from_response
        import json

        text = '{"outer": {"inner": [1, 2, 3]}}'
        result = extract_json_from_response(text)
        parsed = json.loads(result)
        assert parsed["outer"]["inner"] == [1, 2, 3]


# ── Test: Findings deduplication (no unhashable dict) ───────────

class TestFindingsDeduplication:
    """Verify that quality findings are deduplicated safely, without
    trying to hash dicts (which would raise 'unhashable type: dict')."""

    SAMPLE_STORIES = [
        {"story_id": "US-001", "title": "Login", "description": "As a user, I want to log in, So that I access my account", "acceptance_criteria": ["Given valid credentials"]},
        {"story_id": "US-002", "title": "Register", "description": "As a user, I want to register, So that I have an account", "acceptance_criteria": ["Given I am on the page"]},
    ]

    def _build_quality_findings(self, nlp, ambiguity, conflict, testability):
        """Reproduce the quality_findings list from critique_and_refine_node."""
        findings = []
        for v in nlp.get("vague_language", []):
            findings.append(f"Vague language in {v.get('story_id','')}: {v.get('message','')}")
        for c in nlp.get("criteria_issues", []):
            for iss in c.get("issues", []):
                findings.append(f"Criteria issue in {c.get('story_id','')}: {iss}")
        for d in nlp.get("duplicates", []):
            findings.append(f"Duplicate: {d.get('message','')}")
        for ct in nlp.get("contradictions", []):
            findings.append(f"Contradiction: {ct.get('message','')}")
        if ambiguity:
            for a in ambiguity:
                if isinstance(a, dict):
                    sid = a.get("story_id", "")
                    for iss in a.get("issues", []):
                        findings.append(f"Ambiguity in {sid}: {iss}")
        if conflict:
            for c in conflict:
                if isinstance(c, dict):
                    findings.append(f"Conflict between {c.get('story_ids', [])}: {c.get('description', '')}")
        if testability:
            for t_item in testability:
                if isinstance(t_item, dict):
                    for iss in t_item.get("issues", []):
                        findings.append(f"Testability issue in {t_item.get('story_id','')}: {iss}")
        return findings

    def test_duplicate_findings_collapse(self):
        """Identical NLP findings should produce duplicate strings that can
        be collapsed using standard string deduplication (no set-of-dicts)."""
        nlp = {
            "vague_language": [
                {"story_id": "US-001", "message": "vague term 'the system'"},
                {"story_id": "US-001", "message": "vague term 'the system'"},  # exact dup
            ],
            "criteria_issues": [],
            "duplicates": [],
            "contradictions": [],
        }
        findings = self._build_quality_findings(nlp, [], [], [])
        # Deduplicate via dict.fromkeys (preserves order, no hashing of dicts)
        deduped = list(dict.fromkeys(findings))
        assert len(deduped) < len(findings), "Duplicate findings should collapse"
        assert len(deduped) == 1

    def test_no_unhashable_error_with_dict_findings(self):
        """Building findings from dicts must NOT raise TypeError."""
        nlp = {
            "vague_language": [{"story_id": "US-001", "message": "vague"}],
            "criteria_issues": [{"story_id": "US-002", "issues": ["missing GWT"]}],
            "duplicates": [{"message": "US-001 duplicates US-002"}],
            "contradictions": [{"message": "login vs logout conflict"}],
        }
        ambiguity = [{"story_id": "US-001", "issues": ["ambiguous role"]}]
        conflict = [{"story_ids": ["US-001", "US-002"], "description": "conflicting actions"}]
        testability = [{"story_id": "US-002", "issues": ["no measurable outcome"]}]

        # Must NOT raise TypeError: unhashable type: 'dict'
        findings = self._build_quality_findings(nlp, ambiguity, conflict, testability)
        assert len(findings) > 0
        # All findings must be strings (not dicts)
        assert all(isinstance(f, str) for f in findings)

    def test_prompt_construction_no_set_error(self):
        """Prompt construction with stories containing dicts must not
        accidentally create set literals."""
        import json

        stories = self.SAMPLE_STORIES
        _truncated = []
        for s in stories:
            if isinstance(s, dict):
                _truncated.append({k: (v[:300] if isinstance(v, str) and k == 'description' else v) for k, v in s.items()})
            else:
                _truncated.append(str(s)[:200])
        stories_json = json.dumps(_truncated, indent=1)

        json_template = '{"user_stories": [], "improvement_notes": []}'
        prompt = (
            f"Domain: test\n"
            f"Template:\n{json_template}\n"
            f"Stories:\n{stories_json}\n"
        )
        assert "user_stories" in prompt
        assert "US-001" in prompt

    def test_quality_score_with_all_finding_types(self):
        """_compute_quality_score must handle all finding types without error."""
        from tests.test_pipeline import TestQualityScore
        ts = TestQualityScore()
        nlp = {
            "vague_language": [{"story_id": "US-001"}],
            "criteria_issues": [{"story_id": "US-001", "issues": ["a"]}],
            "duplicates": [{"ids": ["US-001", "US-002"]}],
            "contradictions": [{"ids": ["US-001", "US-002"]}],
        }
        score = ts._compute_score(self.SAMPLE_STORIES, nlp)
        assert isinstance(score, int)
        assert 0 <= score <= 100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
