"""
evaluator.py — Evaluate React or Laravel applicant assignment submissions.

Usage (via CLI):
    saq evaluate /path/to/repo
    saq evaluate /path/to/repo --type react
    saq evaluate /path/to/repo --type laravel
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import anthropic
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..config import Config
from ..output.rich_formatter import console, print_error, print_info, print_success, print_warning

# ─────────────────────────── Constants ─────────────────────────────────

CRITERIA: list[str] = [
    "code_quality",
    "functionality",
    "ui_ux",
    "validation",
    "error_handling",
    "git_usage",
]

CRITERIA_LABELS: dict[str, str] = {
    "code_quality":   "Code Quality",
    "functionality":  "Functionality",
    "ui_ux":          "UI / UX",
    "validation":     "Validation",
    "error_handling": "Error Handling",
    "git_usage":      "Git Usage",
}

_RECOMMENDATION_STYLE: dict[str, tuple[str, str]] = {
    "strong_pass": ("Strong Pass ✓✓", "bold green"),
    "pass":        ("Pass ✓",         "green"),
    "borderline":  ("Borderline ⚠",   "yellow"),
    "fail":        ("Fail ✗",         "bold red"),
}

_MAX_LINES_PER_FILE = 200
_MAX_FILES_PER_GLOB = 5


# ─────────────────────────── Data classes ──────────────────────────────

@dataclass
class CriterionScore:
    score: int
    notes: str


@dataclass
class ScoreResult:
    submission_type: str
    scores: dict[str, CriterionScore]
    bonus: dict[str, bool]
    readme_present: bool
    overall_notes: str
    recommendation: str

    @property
    def total(self) -> int:
        return sum(c.score for c in self.scores.values())

    @property
    def max_total(self) -> int:
        return len(self.scores) * 10

    @property
    def recommendation_label(self) -> tuple[str, str]:
        return _RECOMMENDATION_STYLE.get(self.recommendation, ("Unknown", "white"))


# ─────────────────────────── Type detection ────────────────────────────

def detect_type(path: Path) -> str:
    """Auto-detect whether the repo is a React or Laravel project."""
    if (path / "artisan").exists() or (path / "composer.json").exists():
        return "laravel"
    pkg = path / "package.json"
    if pkg.exists():
        try:
            if "react" in pkg.read_text(errors="replace").lower():
                return "react"
        except OSError:
            pass
    raise ValueError(
        "Cannot auto-detect project type "
        "(no artisan / composer.json found, and no React dependency in package.json). "
        "Use --type react or --type laravel."
    )


# ─────────────────────────── Evidence collection ───────────────────────

def _read_snippet(fpath: Path, repo_root: Path) -> tuple[str, str]:
    """Return (relative_path_str, truncated_content)."""
    try:
        lines = fpath.read_text(errors="replace").splitlines()
        snippet = "\n".join(lines[:_MAX_LINES_PER_FILE])
        if len(lines) > _MAX_LINES_PER_FILE:
            snippet += f"\n... ({len(lines) - _MAX_LINES_PER_FILE} more lines truncated)"
        return str(fpath.relative_to(repo_root)), snippet
    except OSError as exc:
        return str(fpath.relative_to(repo_root)), f"[unreadable: {exc}]"


def _glob_files(path: Path, patterns: list[str]) -> dict[str, str]:
    """Collect files matching *patterns* under *path*, capping per-glob results."""
    collected: dict[str, str] = {}
    for pattern in patterns:
        for fpath in sorted(path.glob(pattern))[:_MAX_FILES_PER_GLOB]:
            if fpath.is_file():
                rel, content = _read_snippet(fpath, path)
                collected[rel] = content
    return collected


def _git_log(path: Path) -> str:
    """Return the last 25 git commit messages as a single string."""
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "-25"],
            cwd=path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip() or "(no commits found)"
    except Exception:
        return "(git log unavailable)"


def collect_evidence(path: Path, sub_type: str) -> dict[str, str]:
    """Read relevant files from the repo and return {rel_path: content}."""
    evidence: dict[str, str] = {}

    if sub_type == "laravel":
        # Explicit single files first
        for single in [
            "composer.json", "routes/web.php", "README.md", "readme.md", ".env.example"
        ]:
            p = path / single
            if p.is_file():
                rel, content = _read_snippet(p, path)
                evidence[rel] = content

        # Glob patterns — separate extensions since pathlib doesn't support {a,b}
        evidence.update(_glob_files(path, [
            "app/Http/Controllers/*.php",
            "app/Models/*.php",
            "database/migrations/*.php",
            "resources/views/*.blade.php",
            "resources/views/**/*.blade.php",
        ]))

    else:  # react
        for single in [
            "package.json", "README.md", "readme.md",
            "src/App.js", "src/App.jsx", "src/App.tsx",
            "src/index.js", "src/index.jsx", "src/index.tsx",
        ]:
            p = path / single
            if p.is_file():
                rel, content = _read_snippet(p, path)
                evidence[rel] = content

        evidence.update(_glob_files(path, [
            # pages
            "src/pages/*.js", "src/pages/*.jsx", "src/pages/*.tsx",
            "src/pages/**/*.js", "src/pages/**/*.jsx", "src/pages/**/*.tsx",
            # components
            "src/components/*.js", "src/components/*.jsx", "src/components/*.tsx",
            "src/components/**/*.js", "src/components/**/*.jsx", "src/components/**/*.tsx",
            # services / context / store
            "src/services/*.js", "src/services/*.ts",
            "src/context/*.js", "src/context/*.ts", "src/context/*.jsx", "src/context/*.tsx",
            "src/store/*.js", "src/store/*.ts",
            # tests
            "src/**/*.test.js", "src/**/*.test.jsx", "src/**/*.test.ts", "src/**/*.test.tsx",
            "src/**/*.spec.js", "src/**/*.spec.jsx",
        ]))

    # Always include git log
    evidence["[git log]"] = _git_log(path)
    return evidence


# ─────────────────────────── Rubrics ───────────────────────────────────

_SHARED_JSON_SCHEMA = """\
Respond ONLY with a single valid JSON object — no markdown fences, no prose, no extra text before \
or after the JSON:
{
  "scores": {
    "code_quality":   {"score": <integer 0-10>, "notes": "<2-3 sentences>"},
    "functionality":  {"score": <integer 0-10>, "notes": "<2-3 sentences>"},
    "ui_ux":          {"score": <integer 0-10>, "notes": "<2-3 sentences>"},
    "validation":     {"score": <integer 0-10>, "notes": "<2-3 sentences>"},
    "error_handling": {"score": <integer 0-10>, "notes": "<2-3 sentences>"},
    "git_usage":      {"score": <integer 0-10>, "notes": "<2-3 sentences>"}
  },
  "bonus": { "<bonus_key>": true|false },
  "readme_present": true|false,
  "overall_notes": "<3-5 sentence summary>",
  "recommendation": "strong_pass|pass|borderline|fail"
}

Score thresholds for recommendation:
  50-60 → strong_pass | 40-49 → pass | 30-39 → borderline | <30 → fail
"""

_LARAVEL_RUBRIC = """\
RUBRIC — Laravel Task Manager Assignment

Score each criterion 0–10 using ONLY the evidence in the submission files below.

1. code_quality (0-10)
   - Eloquent models used (no raw SQL)
   - RESTful controller: index / create / store / edit / update / destroy methods present
   - Blade templates use @extends / @section / @yield layout inheritance
   - No business logic in view files
   - Clean naming: PascalCase models, camelCase methods, kebab-case routes

2. functionality (0-10)
   - Task creation form: Title (required), Status (required: Completed/Pending), Description (optional)
   - Task list page shows: Title, Creation Date, Status
   - Task editing form pre-fills current values
   - Task deletion implemented
   - Status can be toggled between Completed and Pending
   - All routes covered in routes/web.php (resource or manual CRUD routes)

3. ui_ux (0-10)
   - Bootstrap 4 classes present in blade views (btn, card, badge, table, form-control, container, row, col-*)
   - Visual distinction between Completed and Pending tasks (badge colour, strikethrough, etc.)
   - Confirmation modal or confirm dialog before deletion
   - Layout is structured and readable (navbar, headings, spacing)

4. validation (0-10)
   - Server-side validation rules: title required, status required and in [Completed, Pending]
   - @old() / old() used to repopulate inputs on validation failure
   - Validation applied to BOTH store (create) AND update (edit) controller actions
   - Error display present in blade views ($errors->has() / @error directive)

5. error_handling (0-10)
   - Per-field validation error messages displayed next to inputs
   - Flash success/info messages after create, update, delete
   - No unhandled server errors visible to the user in views

6. git_usage (0-10)
   - At least 5 commits visible in git log
   - Commit messages are descriptive (not just "fix", "update", or a single "initial commit")
   - Commits appear incremental — different features committed separately

BONUS features (check true/false):
- search_filter: a search bar or filter input to find tasks by title or status
- pagination: paginated task list (Laravel paginate() / links())
- drag_and_drop: drag-and-drop reordering of tasks
"""

_REACT_RUBRIC = """\
RUBRIC — React Demo Application Assignment

Score each criterion 0–10 using ONLY the evidence in the submission files below.

1. code_quality (0-10)
   - Only functional components (no class components)
   - Modular folder structure: pages/, components/, services/ or equivalent separation
   - React Hooks used correctly (useState, useEffect, useContext, etc.)
   - No direct DOM manipulation (no document.getElementById style code)
   - Consistent naming and clean, readable code

2. functionality (0-10)
   - Login page: phone number input + login button present
   - On valid login: user is redirected to the Main Page
   - Main page: fetches and displays a list from a public REST API (JSONPlaceholder or similar)
   - Search bar filters the displayed list dynamically as user types
   - Clicking a list item navigates to a Detail page for that item
   - Detail page: shows full item information + has a back button/link to Main Page

3. ui_ux (0-10)
   - Uses Material UI, Tailwind CSS, or custom CSS (not unstyled plain HTML)
   - Responsive design evidence (Grid, flexbox, breakpoints, or media queries)
   - List items are styled as interactive / clickable elements
   - Clean visual hierarchy across all three pages

4. validation (0-10)
   - Phone number field is required (empty input rejected)
   - Validates starts with country code (+254 or similar international prefix)
   - Validates correct format / length
   - Error messages displayed near the field for invalid input
   - No navigation happens on invalid submission

5. error_handling (0-10)
   - Loading state shown while fetching API data (spinner, skeleton, or loading text)
   - Error state handled if API fetch fails (error message shown, not a blank page)
   - Invalid login shows a visible error message to the user (not just a console.log)
   - Graceful fallback for unexpected states

6. git_usage (0-10)
   - At least 5 commits visible in git log
   - Commit messages are descriptive (not just "fix", "update", or a single "initial commit")
   - Commits appear incremental — different features committed separately

BONUS features (check true/false):
- unit_test: at least one Jest / React Testing Library test file exists and tests a component or function
- localstorage_auth: localStorage used to persist login state across page refreshes
"""


# ─────────────────────────── Prompt builder ────────────────────────────

def build_prompt(evidence: dict[str, str], sub_type: str) -> str:
    rubric = _LARAVEL_RUBRIC if sub_type == "laravel" else _REACT_RUBRIC
    assignment_name = (
        "Laravel Task Manager" if sub_type == "laravel" else "React Demo Application"
    )
    evidence_block = "\n\n".join(
        f"--- {rel_path} ---\n{content}" for rel_path, content in evidence.items()
    )
    return (
        f"You are a senior software engineer evaluating a {assignment_name} "
        f"coding-assignment submission.\n\n"
        f"{rubric}\n\n"
        f"{_SHARED_JSON_SCHEMA}\n\n"
        f"SUBMISSION FILES (collected from the applicant's local repository):\n\n"
        f"{evidence_block}\n"
    )


# ─────────────────────────── Claude API call ───────────────────────────

def _extract_json(text: str) -> str:
    """Strip any markdown fences Claude may add despite instructions."""
    text = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return match.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        return text[start : end + 1]
    return text


def call_claude(config: Config, prompt: str) -> str:
    """Send the evaluation prompt to Claude and return the raw JSON string."""
    client = anthropic.Anthropic(api_key=config.api_key)
    response = client.messages.create(
        model=config.model,
        max_tokens=4096,
        system=(
            "You are a strict code evaluator. "
            "You always respond with valid JSON only — no prose, no markdown fences."
        ),
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.content[0].text if response.content else ""
    return _extract_json(raw)


# ─────────────────────────── Score parsing ─────────────────────────────

def parse_scores(json_str: str, sub_type: str) -> ScoreResult:
    """Parse Claude's JSON response into a ScoreResult dataclass."""
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Claude returned invalid JSON: {exc}\n\nRaw output (first 500 chars):\n{json_str[:500]}"
        ) from exc

    scores: dict[str, CriterionScore] = {}
    raw_scores = data.get("scores", {})
    for key in CRITERIA:
        entry = raw_scores.get(key, {})
        scores[key] = CriterionScore(
            score=max(0, min(10, int(entry.get("score", 0)))),
            notes=str(entry.get("notes", "")),
        )

    return ScoreResult(
        submission_type=sub_type,
        scores=scores,
        bonus=data.get("bonus", {}),
        readme_present=bool(data.get("readme_present", False)),
        overall_notes=str(data.get("overall_notes", "")),
        recommendation=str(data.get("recommendation", "borderline")),
    )


# ─────────────────────────── Terminal rendering ─────────────────────────

def render_report(result: ScoreResult, applicant_name: str = "") -> None:
    """Print a Rich-formatted evaluation table to the terminal."""
    title_suffix = f" · {applicant_name}" if applicant_name else ""
    rec_label, rec_style = result.recommendation_label

    table = Table(
        title=f"[bold]Evaluation Report · {result.submission_type.title()}{title_suffix}[/]",
        border_style="cyan",
        show_lines=True,
        min_width=82,
    )
    table.add_column("Criterion",  style="bold",     no_wrap=True, min_width=18)
    table.add_column("Score",      justify="center", no_wrap=True, min_width=8)
    table.add_column("Notes",      ratio=1)

    for key in CRITERIA:
        cs = result.scores[key]
        if cs.score >= 7:
            colour = "green"
        elif cs.score >= 5:
            colour = "yellow"
        else:
            colour = "red"
        table.add_row(
            CRITERIA_LABELS[key],
            f"[{colour}]{cs.score}/10[/]",
            cs.notes,
        )

    total = result.total
    total_colour = "green" if total >= 50 else ("yellow" if total >= 40 else "red")
    table.add_section()
    table.add_row(
        "[bold]TOTAL[/]",
        f"[bold {total_colour}]{total}/{result.max_total}[/]",
        f"[bold {rec_style}]{rec_label}[/]",
    )

    console.print()
    console.print(table)

    # Bonus features line
    if result.bonus:
        parts = [
            f"{'[green]✓[/]' if v else '[dim]✗[/]'} {k.replace('_', ' ')}"
            for k, v in result.bonus.items()
        ]
        console.print("  [dim]Bonus:[/] " + "  ".join(parts))

    # README indicator
    readme_icon = "[green]✓[/]" if result.readme_present else "[red]✗[/]"
    console.print(f"  [dim]README:[/] {readme_icon}")

    # Overall notes panel
    if result.overall_notes:
        console.print(
            Panel(
                Text(result.overall_notes, style="white"),
                title="[bold cyan]Overall Notes[/]",
                border_style="cyan",
                padding=(0, 1),
            )
        )
    console.print()


# ─────────────────────────── Markdown report ───────────────────────────

def save_report(result: ScoreResult, output_path: Path) -> None:
    """Write a markdown evaluation report to *output_path*."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    rec_label, _ = result.recommendation_label

    lines: list[str] = [
        f"# Evaluation Report — {result.submission_type.title()}",
        "",
        f"**Date:** {now}  ",
        f"**Recommendation:** {rec_label}  ",
        f"**Total Score:** {result.total}/{result.max_total}",
        "",
        "## Scores",
        "",
        "| Criterion | Score | Notes |",
        "|-----------|:-----:|-------|",
    ]
    for key in CRITERIA:
        cs = result.scores[key]
        safe_notes = cs.notes.replace("|", "\\|")
        lines.append(f"| {CRITERIA_LABELS[key]} | {cs.score}/10 | {safe_notes} |")

    lines += ["", "## Bonus Features", ""]
    for k, v in result.bonus.items():
        lines.append(f"- {'✓' if v else '✗'} {k.replace('_', ' ').title()}")

    lines += [
        "",
        f"**README present:** {'Yes' if result.readme_present else 'No'}",
        "",
        "## Overall Notes",
        "",
        result.overall_notes,
        "",
    ]
    output_path.write_text("\n".join(lines), encoding="utf-8")


# ─────────────────────────── Main entry point ──────────────────────────

def evaluate_submission(
    config: Config,
    path: Path,
    submission_type: Optional[str] = None,
) -> None:
    """End-to-end evaluation: detect type → collect evidence → call Claude → report."""
    if not path.exists() or not path.is_dir():
        print_error(f"Path not found or not a directory: {path}")
        raise SystemExit(1)

    # 1. Resolve project type
    try:
        sub_type = submission_type.lower() if submission_type else detect_type(path)
    except ValueError as exc:
        print_error(str(exc))
        raise SystemExit(1)

    if sub_type not in ("react", "laravel"):
        print_error(f"Unknown type '{sub_type}'. Use 'react' or 'laravel'.")
        raise SystemExit(1)

    console.print(
        f"\n[cyan]Evaluating[/] [bold]{sub_type.title()}[/] submission at [dim]{path}[/]\n"
    )

    # 2. Collect evidence (file snippets + git log)
    with console.status("[dim]Reading repository files…[/]"):
        evidence = collect_evidence(path, sub_type)

    file_count = sum(1 for k in evidence if k != "[git log]")
    print_info(f"Collected {file_count} file(s) + git history")

    # 3. Build prompt and call Claude
    prompt = build_prompt(evidence, sub_type)
    with console.status("[cyan]Asking Claude to evaluate the submission…[/]"):
        try:
            json_str = call_claude(config, prompt)
        except Exception as exc:
            print_error(f"Claude API call failed: {exc}")
            raise SystemExit(1)

    # 4. Parse JSON response
    try:
        result = parse_scores(json_str, sub_type)
    except ValueError as exc:
        print_error(str(exc))
        raise SystemExit(1)

    # 5. Render terminal report
    render_report(result)

    # 6. Save markdown report
    report_path = path / "evaluation_report.md"
    try:
        save_report(result, report_path)
        print_success(f"Report saved → {report_path}")
    except OSError as exc:
        print_warning(f"Could not save report: {exc}")
