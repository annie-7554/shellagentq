from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class SkillInput:
    from_: Literal["stdin", "arg", "file", "git-diff"] = "stdin"
    description: str = ""
    path: str | None = None


@dataclass
class SkillAgent:
    enabled: bool = False
    tools: list[str] = field(default_factory=lambda: ["Read", "Glob", "Grep"])
    max_turns: int = 10


@dataclass
class SkillDefinition:
    name: str
    description: str
    prompt: str
    system: str = ""
    input: SkillInput = field(default_factory=SkillInput)
    agent: SkillAgent = field(default_factory=SkillAgent)
    source_path: Path | None = field(default=None, repr=False)
    is_builtin: bool = field(default=False, repr=False)

    @classmethod
    def from_dict(
        cls,
        data: dict,
        source_path: Path | None = None,
        is_builtin: bool = False,
    ) -> "SkillDefinition":
        name = data.get("name")
        if not name:
            raise ValueError(f"Skill at {source_path} is missing required 'name' field")
        prompt = data.get("prompt")
        if not prompt:
            raise ValueError(f"Skill '{name}' is missing required 'prompt' field")

        raw_input = data.get("input") or {}
        skill_input = SkillInput(
            from_=raw_input.get("from", "stdin"),
            description=raw_input.get("description", ""),
            path=raw_input.get("path"),
        )

        raw_agent = data.get("agent") or {}
        skill_agent = SkillAgent(
            enabled=raw_agent.get("enabled", False),
            tools=raw_agent.get("tools", ["Read", "Glob", "Grep"]),
            max_turns=raw_agent.get("max_turns", 10),
        )

        return cls(
            name=name,
            description=data.get("description", ""),
            prompt=prompt,
            system=data.get("system", ""),
            input=skill_input,
            agent=skill_agent,
            source_path=source_path,
            is_builtin=is_builtin,
        )
