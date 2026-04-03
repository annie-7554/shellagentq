import os
import tempfile
from pathlib import Path

import pytest

from shell_agent_q.config import Config


@pytest.fixture
def tmp_config(tmp_path):
    """Config pointed at a temp directory with a fake API key."""
    os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test-key-1234")
    cfg = Config(
        api_key="sk-ant-test-key-1234",
        db_path=tmp_path / "memory.db",
    )
    return cfg
