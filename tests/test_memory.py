import pytest

from shell_agent_q.features.workflow_memory import WorkflowMemory


@pytest.fixture
def mem():
    with WorkflowMemory(":memory:") as m:
        yield m


def test_record_command_insert(mem):
    mem.record_command("ls -la", description="list files")
    patterns = mem.get_relevant_patterns("list", limit=5)
    assert len(patterns) == 1
    assert patterns[0]["command"] == "ls -la"
    assert patterns[0]["frequency"] == 1


def test_record_command_upsert_increments_frequency(mem):
    mem.record_command("git status")
    mem.record_command("git status")
    mem.record_command("git status")
    patterns = mem.get_relevant_patterns("git status")
    assert patterns[0]["frequency"] == 3


def test_record_command_different_commands_separate(mem):
    mem.record_command("git status")
    mem.record_command("git log")
    patterns = mem.get_relevant_patterns("git", limit=10)
    assert len(patterns) == 2


def test_get_relevant_patterns_multi_word(mem):
    mem.record_command("find . -name '*.log'", description="find log files")
    mem.record_command("ls -la")
    mem.record_command("docker ps -a", description="list containers")

    results = mem.get_relevant_patterns("find log files")
    commands = [r["command"] for r in results]
    assert "find . -name '*.log'" in commands


def test_get_relevant_patterns_ordered_by_frequency(mem):
    mem.record_command("git status")
    mem.record_command("git status")
    mem.record_command("git log")
    mem.record_command("git log")
    mem.record_command("git log")

    results = mem.get_relevant_patterns("git", limit=5)
    assert results[0]["command"] == "git log"  # highest frequency first


def test_format_for_context_empty(mem):
    result = mem.format_for_context([])
    assert result == ""


def test_format_for_context_with_patterns(mem):
    mem.record_command("git status", description="check status")
    patterns = mem.get_relevant_patterns("git")
    block = mem.format_for_context(patterns)
    assert "<past_patterns>" in block
    assert "git status" in block
    assert "used 1x" in block


def test_record_session(mem):
    mem.record_session("do", "find large files", "find . -size +100M", "/home/user")
    # No assertion needed — just verifying it doesn't raise
