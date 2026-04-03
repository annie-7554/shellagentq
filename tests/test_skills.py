from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml

from shell_agent_q.skills.schema import SkillAgent, SkillDefinition, SkillInput


# ------------------------------------------------------------------ #
# schema.py                                                            #
# ------------------------------------------------------------------ #

def test_skill_definition_from_dict_minimal():
    data = {"name": "my-skill", "prompt": "Do {input}"}
    sd = SkillDefinition.from_dict(data)
    assert sd.name == "my-skill"
    assert sd.prompt == "Do {input}"
    assert sd.system == ""
    assert sd.agent.enabled is False
    assert sd.input.from_ == "stdin"


def test_skill_definition_from_dict_full():
    data = {
        "name": "review-pr",
        "description": "Review code",
        "system": "You are a reviewer",
        "prompt": "Review: {input}",
        "input": {"from": "git-diff", "description": "A diff"},
        "agent": {"enabled": True, "tools": ["Read", "Grep"], "max_turns": 5},
    }
    sd = SkillDefinition.from_dict(data)
    assert sd.input.from_ == "git-diff"
    assert sd.agent.enabled is True
    assert sd.agent.tools == ["Read", "Grep"]
    assert sd.agent.max_turns == 5


def test_skill_definition_missing_name_raises():
    with pytest.raises(ValueError, match="name"):
        SkillDefinition.from_dict({"prompt": "Do {input}"})


def test_skill_definition_missing_prompt_raises():
    with pytest.raises(ValueError, match="prompt"):
        SkillDefinition.from_dict({"name": "test"})


# ------------------------------------------------------------------ #
# loader.py                                                            #
# ------------------------------------------------------------------ #

@pytest.fixture
def skills_dir(tmp_path):
    d = tmp_path / "skills"
    d.mkdir()
    return d


def test_load_user_skills_empty(tmp_path, monkeypatch):
    monkeypatch.setattr("shell_agent_q.skills.loader._SKILLS_DIR", tmp_path / "skills")
    from shell_agent_q.skills.loader import _load_user_skills
    assert _load_user_skills() == []


def test_load_user_skills_valid_yaml(skills_dir, monkeypatch):
    monkeypatch.setattr("shell_agent_q.skills.loader._SKILLS_DIR", skills_dir)
    (skills_dir / "my-skill.yaml").write_text("name: my-skill\nprompt: '{input}'\n")
    from shell_agent_q.skills.loader import _load_user_skills
    skills = _load_user_skills()
    assert len(skills) == 1
    assert skills[0].name == "my-skill"


def test_load_user_skills_invalid_yaml_skipped(skills_dir, monkeypatch):
    monkeypatch.setattr("shell_agent_q.skills.loader._SKILLS_DIR", skills_dir)
    (skills_dir / "bad.yaml").write_text(":::invalid yaml:::")
    from shell_agent_q.skills.loader import _load_user_skills
    with patch("shell_agent_q.skills.loader.print_warning"):
        skills = _load_user_skills()
    assert skills == []


def test_user_skill_shadows_builtin(skills_dir, monkeypatch):
    monkeypatch.setattr("shell_agent_q.skills.loader._SKILLS_DIR", skills_dir)
    (skills_dir / "review-pr.yaml").write_text(
        "name: review-pr\ndescription: custom\nprompt: 'custom {input}'\n"
    )
    fake_builtin = SkillDefinition.from_dict(
        {"name": "review-pr", "prompt": "builtin {input}"}, is_builtin=True
    )
    with patch("shell_agent_q.skills.loader._load_builtin_skills", return_value=[fake_builtin]):
        from shell_agent_q.skills import loader
        import importlib
        importlib.reload(loader)
        monkeypatch.setattr(loader, "_SKILLS_DIR", skills_dir)
        skills = loader.load_all_skills()

    matches = [s for s in skills if s.name == "review-pr"]
    assert len(matches) == 1
    assert not matches[0].is_builtin


def test_get_skill_returns_none_for_unknown(tmp_path, monkeypatch):
    monkeypatch.setattr("shell_agent_q.skills.loader._SKILLS_DIR", tmp_path / "skills")
    with patch("shell_agent_q.skills.loader._load_builtin_skills", return_value=[]):
        from shell_agent_q.skills.loader import get_skill
        assert get_skill("nonexistent") is None


def test_scaffold_skill_yaml_valid(tmp_path):
    from shell_agent_q.skills.loader import scaffold_skill_yaml
    content = scaffold_skill_yaml("my-new-skill")
    data = yaml.safe_load(content)
    assert data["name"] == "my-new-skill"
    assert "{input}" in data["prompt"]


def test_builtin_skills_load():
    """Verify the 4 bundled skills load without errors."""
    from shell_agent_q.skills.loader import _load_builtin_skills
    skills = _load_builtin_skills()
    names = {s.name for s in skills}
    assert "review-pr" in names
    assert "find-bugs" in names
    assert "write-tests" in names
    assert "explain-codebase" in names


# ------------------------------------------------------------------ #
# executor.py                                                          #
# ------------------------------------------------------------------ #

def _make_skill(**kwargs) -> SkillDefinition:
    defaults = dict(
        name="test",
        description="",
        prompt="Process: {input}",
        system="",
        input=SkillInput(from_="arg"),
        agent=SkillAgent(enabled=False),
    )
    defaults.update(kwargs)
    return SkillDefinition(**defaults)


def test_resolve_input_arg():
    from shell_agent_q.skills.executor import _resolve_input
    skill = _make_skill(input=SkillInput(from_="arg"))
    assert _resolve_input(skill, "hello") == "hello"


def test_resolve_input_arg_missing_prints_error():
    from shell_agent_q.skills.executor import _resolve_input
    skill = _make_skill(input=SkillInput(from_="arg"))
    with patch("shell_agent_q.skills.executor.print_error") as mock_err:
        result = _resolve_input(skill, None)
    assert result is None
    mock_err.assert_called_once()


def test_resolve_input_file(tmp_path):
    from shell_agent_q.skills.executor import _resolve_input
    f = tmp_path / "code.py"
    f.write_text("def foo(): pass")
    skill = _make_skill(input=SkillInput(from_="file"))
    result = _resolve_input(skill, str(f))
    assert "def foo" in result


def test_resolve_input_file_not_found():
    from shell_agent_q.skills.executor import _resolve_input
    skill = _make_skill(input=SkillInput(from_="file"))
    with patch("shell_agent_q.skills.executor.print_error"):
        result = _resolve_input(skill, "/nonexistent/file.py")
    assert result is None


def test_build_prompt_substitution():
    from shell_agent_q.skills.executor import _build_prompt
    skill = _make_skill(prompt="Summarize: {input}")
    assert _build_prompt(skill, "some text") == "Summarize: some text"


def test_execute_skill_calls_stream(tmp_config):
    from shell_agent_q.skills.executor import execute_skill
    skill = _make_skill(
        prompt="Do: {input}",
        system="Be helpful.",
        input=SkillInput(from_="arg"),
        agent=SkillAgent(enabled=False),
    )
    with patch("shell_agent_q.skills.executor.ClaudeAssistant") as MockAssistant:
        instance = MockAssistant.return_value
        instance.stream.return_value = "result"
        with patch("shell_agent_q.skills.executor.StreamingDisplay") as MockDisplay:
            mock_ctx = MagicMock()
            MockDisplay.return_value.__enter__ = MagicMock(return_value=mock_ctx)
            MockDisplay.return_value.__exit__ = MagicMock(return_value=False)
            execute_skill(skill, tmp_config, arg_value="hello world")
        instance.stream.assert_called_once()
        call_kwargs = instance.stream.call_args[1]
        assert "hello world" in call_kwargs["prompt"]


def test_execute_skill_agent_calls_run_agent(tmp_config):
    from shell_agent_q.skills.executor import execute_skill
    skill = _make_skill(
        input=SkillInput(from_="arg"),
        agent=SkillAgent(enabled=True, tools=["Read"], max_turns=5),
    )
    with patch("shell_agent_q.skills.executor.run_agent") as mock_run:
        execute_skill(skill, tmp_config, arg_value="some task")
    mock_run.assert_called_once()
    assert mock_run.call_args[1]["max_turns"] == 5
