from __future__ import annotations

import importlib.resources
from pathlib import Path

import yaml

from ..config import TAI_DIR
from ..output.rich_formatter import print_warning
from .schema import SkillDefinition

_SKILLS_DIR = TAI_DIR / "skills"
_BUILTIN_PACKAGE = "shell_agent_q.skills.builtin"


def _load_yaml_file(path: Path, is_builtin: bool = False) -> SkillDefinition | None:
    try:
        data = yaml.safe_load(path.read_text())
        if not isinstance(data, dict):
            return None
        return SkillDefinition.from_dict(data, source_path=path, is_builtin=is_builtin)
    except Exception as exc:
        print_warning(f"Could not load skill {path.name}: {exc}")
        return None


def _load_builtin_skills() -> list[SkillDefinition]:
    skills: list[SkillDefinition] = []
    try:
        pkg_files = importlib.resources.files(_BUILTIN_PACKAGE)
        for resource in pkg_files.iterdir():
            if resource.name.endswith(".yaml"):
                content = resource.read_text(encoding="utf-8")
                data = yaml.safe_load(content)
                if isinstance(data, dict):
                    try:
                        sd = SkillDefinition.from_dict(
                            data,
                            source_path=Path(resource.name),
                            is_builtin=True,
                        )
                        skills.append(sd)
                    except ValueError:
                        pass
    except (FileNotFoundError, ModuleNotFoundError, TypeError):
        pass
    return sorted(skills, key=lambda s: s.name)


def _load_user_skills() -> list[SkillDefinition]:
    if not _SKILLS_DIR.exists():
        return []
    skills = []
    for path in sorted(_SKILLS_DIR.glob("*.yaml")):
        sd = _load_yaml_file(path, is_builtin=False)
        if sd:
            skills.append(sd)
    return skills


def load_all_skills() -> list[SkillDefinition]:
    """User skills first; builtins fill in anything not shadowed by name."""
    user = _load_user_skills()
    builtins = _load_builtin_skills()
    user_names = {s.name for s in user}
    filtered_builtins = [s for s in builtins if s.name not in user_names]
    return user + filtered_builtins


def get_skill(name: str) -> SkillDefinition | None:
    for skill in load_all_skills():
        if skill.name == name:
            return skill
    return None


def scaffold_skill_yaml(name: str) -> str:
    return f"""\
name: {name}
description: "Describe what this skill does"
system: |
  You are a helpful expert assistant.
prompt: |
  {{input}}
input:
  from: stdin
  description: "Input to process"
agent:
  enabled: false
  tools: [Read, Glob, Grep]
  max_turns: 10
"""
