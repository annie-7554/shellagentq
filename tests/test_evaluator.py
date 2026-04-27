"""
Tests for the assignment evaluator feature.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from shell_agent_q.features.evaluator import (
    CRITERIA,
    CriterionScore,
    ScoreResult,
    _extract_json,
    build_prompt,
    collect_evidence,
    detect_type,
    parse_scores,
    render_report,
    save_report,
)


# ─────────────────────────── Fixtures ──────────────────────────────────

@pytest.fixture()
def laravel_repo(tmp_path: Path) -> Path:
    """Minimal Laravel project structure."""
    (tmp_path / "artisan").touch()
    (tmp_path / "composer.json").write_text(
        json.dumps({"require": {"laravel/framework": "^10.0"}})
    )
    routes = tmp_path / "routes"
    routes.mkdir()
    (routes / "web.php").write_text(
        "<?php\nRoute::resource('tasks', TaskController::class);\n"
    )
    return tmp_path


@pytest.fixture()
def react_repo(tmp_path: Path) -> Path:
    """Minimal React project structure."""
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"react": "^18.0.0", "react-dom": "^18.0.0"}})
    )
    src = tmp_path / "src"
    src.mkdir()
    pages = src / "pages"
    pages.mkdir()
    (pages / "LoginPage.jsx").write_text(
        "import React from 'react';\nexport default function LoginPage() { return <div>Login</div>; }\n"
    )
    (src / "App.jsx").write_text(
        "import React from 'react';\nexport default function App() { return <div>App</div>; }\n"
    )
    return tmp_path


@pytest.fixture()
def sample_result() -> ScoreResult:
    scores = {key: CriterionScore(score=7, notes=f"Good {key}.") for key in CRITERIA}
    return ScoreResult(
        submission_type="react",
        scores=scores,
        bonus={"unit_test": True, "localstorage_auth": False},
        readme_present=True,
        overall_notes="Solid submission. The login flow is complete and the API integration works.",
        recommendation="pass",
    )


# ─────────────────────────── detect_type ───────────────────────────────

def test_detect_type_laravel_via_artisan(laravel_repo: Path) -> None:
    assert detect_type(laravel_repo) == "laravel"


def test_detect_type_laravel_via_composer(tmp_path: Path) -> None:
    (tmp_path / "composer.json").write_text("{}")
    assert detect_type(tmp_path) == "laravel"


def test_detect_type_react(react_repo: Path) -> None:
    assert detect_type(react_repo) == "react"


def test_detect_type_unknown_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Cannot auto-detect"):
        detect_type(tmp_path)


def test_detect_type_package_json_without_react(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"vue": "^3.0"}}))
    with pytest.raises(ValueError):
        detect_type(tmp_path)


# ─────────────────────────── collect_evidence ──────────────────────────

def test_collect_evidence_always_has_git_log(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    assert "[git log]" in evidence


def test_collect_evidence_react_reads_package_json(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    assert "package.json" in evidence
    assert "react" in evidence["package.json"].lower()


def test_collect_evidence_react_reads_app_jsx(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    assert any("App.jsx" in k for k in evidence)


def test_collect_evidence_laravel_reads_composer(laravel_repo: Path) -> None:
    evidence = collect_evidence(laravel_repo, "laravel")
    assert "composer.json" in evidence


def test_collect_evidence_laravel_reads_routes(laravel_repo: Path) -> None:
    evidence = collect_evidence(laravel_repo, "laravel")
    assert "routes/web.php" in evidence


def test_collect_evidence_truncates_long_files(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"react": "^18.0.0"}})
    )
    src = tmp_path / "src"
    src.mkdir()
    big_file = src / "App.jsx"
    big_file.write_text("\n".join(f"// line {i}" for i in range(500)))
    evidence = collect_evidence(tmp_path, "react")
    app_content = evidence.get("src/App.jsx", "")
    assert "truncated" in app_content


# ─────────────────────────── build_prompt ──────────────────────────────

def test_build_prompt_react_contains_all_criteria(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    prompt = build_prompt(evidence, "react")
    for criterion in CRITERIA:
        assert criterion in prompt, f"Criterion '{criterion}' missing from React prompt"


def test_build_prompt_laravel_contains_all_criteria(laravel_repo: Path) -> None:
    evidence = collect_evidence(laravel_repo, "laravel")
    prompt = build_prompt(evidence, "laravel")
    for criterion in CRITERIA:
        assert criterion in prompt, f"Criterion '{criterion}' missing from Laravel prompt"


def test_build_prompt_laravel_mentions_bootstrap(laravel_repo: Path) -> None:
    evidence = collect_evidence(laravel_repo, "laravel")
    prompt = build_prompt(evidence, "laravel")
    assert "Bootstrap" in prompt


def test_build_prompt_react_mentions_phone_validation(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    prompt = build_prompt(evidence, "react")
    assert "+254" in prompt or "country code" in prompt


def test_build_prompt_contains_json_schema(react_repo: Path) -> None:
    evidence = collect_evidence(react_repo, "react")
    prompt = build_prompt(evidence, "react")
    assert "strong_pass" in prompt
    assert "recommendation" in prompt


# ─────────────────────────── _extract_json ─────────────────────────────

def test_extract_json_plain() -> None:
    raw = '{"scores": {}, "recommendation": "pass"}'
    assert _extract_json(raw) == raw


def test_extract_json_strips_markdown_fences() -> None:
    raw = '```json\n{"scores": {}, "recommendation": "pass"}\n```'
    result = _extract_json(raw)
    assert result.startswith("{")
    assert "pass" in result


def test_extract_json_strips_plain_fences() -> None:
    raw = '```\n{"a": 1}\n```'
    result = _extract_json(raw)
    assert result == '{"a": 1}'


# ─────────────────────────── parse_scores ──────────────────────────────

def _make_raw_scores(score: int = 8, recommendation: str = "strong_pass") -> str:
    data = {
        "scores": {key: {"score": score, "notes": f"Note for {key}."} for key in CRITERIA},
        "bonus": {"unit_test": True, "localstorage_auth": False},
        "readme_present": True,
        "overall_notes": "Good job overall.",
        "recommendation": recommendation,
    }
    return json.dumps(data)


def test_parse_scores_valid_json() -> None:
    result = parse_scores(_make_raw_scores(score=8, recommendation="strong_pass"), "react")
    assert result.total == 48  # 8 × 6
    assert result.max_total == 60
    assert result.recommendation == "strong_pass"
    assert result.scores["code_quality"].score == 8
    assert result.readme_present is True


def test_parse_scores_clamps_to_10() -> None:
    data = {
        "scores": {key: {"score": 15, "notes": "too high"} for key in CRITERIA},
        "bonus": {},
        "readme_present": False,
        "overall_notes": "",
        "recommendation": "pass",
    }
    result = parse_scores(json.dumps(data), "laravel")
    for cs in result.scores.values():
        assert cs.score == 10


def test_parse_scores_clamps_negative() -> None:
    data = {
        "scores": {key: {"score": -5, "notes": "too low"} for key in CRITERIA},
        "bonus": {},
        "readme_present": False,
        "overall_notes": "",
        "recommendation": "fail",
    }
    result = parse_scores(json.dumps(data), "laravel")
    for cs in result.scores.values():
        assert cs.score == 0


def test_parse_scores_invalid_json_raises() -> None:
    with pytest.raises(ValueError, match="invalid JSON"):
        parse_scores("this is not json", "react")


def test_parse_scores_missing_criterion_defaults_to_zero() -> None:
    data = {
        "scores": {},  # all missing
        "bonus": {},
        "readme_present": False,
        "overall_notes": "",
        "recommendation": "fail",
    }
    result = parse_scores(json.dumps(data), "react")
    assert result.total == 0


# ─────────────────────────── ScoreResult properties ────────────────────

def test_score_result_total(sample_result: ScoreResult) -> None:
    assert sample_result.total == 42  # 7 × 6


def test_score_result_max_total(sample_result: ScoreResult) -> None:
    assert sample_result.max_total == 60


def test_score_result_recommendation_label_pass(sample_result: ScoreResult) -> None:
    label, style = sample_result.recommendation_label
    assert "Pass" in label
    assert "green" in style


def test_score_result_recommendation_label_fail() -> None:
    scores = {key: CriterionScore(score=3, notes="poor") for key in CRITERIA}
    result = ScoreResult(
        submission_type="laravel",
        scores=scores,
        bonus={},
        readme_present=False,
        overall_notes="",
        recommendation="fail",
    )
    label, style = result.recommendation_label
    assert "Fail" in label
    assert "red" in style


# ─────────────────────────── save_report ───────────────────────────────

def test_save_report_creates_file(sample_result: ScoreResult, tmp_path: Path) -> None:
    report_path = tmp_path / "evaluation_report.md"
    save_report(sample_result, report_path)
    assert report_path.exists()


def test_save_report_contains_scores(sample_result: ScoreResult, tmp_path: Path) -> None:
    report_path = tmp_path / "evaluation_report.md"
    save_report(sample_result, report_path)
    content = report_path.read_text()
    assert "## Scores" in content
    assert "7/10" in content


def test_save_report_contains_recommendation(sample_result: ScoreResult, tmp_path: Path) -> None:
    report_path = tmp_path / "evaluation_report.md"
    save_report(sample_result, report_path)
    content = report_path.read_text()
    assert "Pass" in content


def test_save_report_contains_bonus_section(sample_result: ScoreResult, tmp_path: Path) -> None:
    report_path = tmp_path / "evaluation_report.md"
    save_report(sample_result, report_path)
    content = report_path.read_text()
    assert "## Bonus Features" in content
    assert "Unit Test" in content


def test_save_report_overall_notes(sample_result: ScoreResult, tmp_path: Path) -> None:
    report_path = tmp_path / "evaluation_report.md"
    save_report(sample_result, report_path)
    content = report_path.read_text()
    assert "## Overall Notes" in content
    assert "login flow" in content


# ─────────────────────────── render_report ─────────────────────────────

def test_render_report_does_not_raise(sample_result: ScoreResult) -> None:
    """Ensure the Rich rendering path runs without exceptions."""
    render_report(sample_result)


def test_render_report_with_applicant_name(sample_result: ScoreResult) -> None:
    render_report(sample_result, applicant_name="Jane Doe")
