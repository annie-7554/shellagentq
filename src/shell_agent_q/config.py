from __future__ import annotations

import dataclasses
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

TAI_DIR = Path.home() / ".shellagentq"
DB_PATH = TAI_DIR / "memory.db"
CONFIG_PATH = TAI_DIR / "config.json"
DEFAULT_MODEL = "claude-opus-4-6"
MAX_TOKENS = 4096
HISTORY_LINES = 50


@dataclass
class Config:
    api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))
    model: str = DEFAULT_MODEL
    max_tokens: int = MAX_TOKENS
    history_lines: int = HISTORY_LINES
    auto_run: bool = False
    db_path: Path = field(default_factory=lambda: DB_PATH)

    @classmethod
    def load(cls) -> "Config":
        TAI_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text())
            valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            if "db_path" in valid:
                valid["db_path"] = Path(valid["db_path"])
            return cls(**valid)
        return cls()

    def save(self) -> None:
        TAI_DIR.mkdir(parents=True, exist_ok=True)
        d = dataclasses.asdict(self)
        d["db_path"] = str(d["db_path"])
        CONFIG_PATH.write_text(json.dumps(d, indent=2))

    def validate(self) -> None:
        if not self.api_key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY is not set. Run: export ANTHROPIC_API_KEY='sk-ant-...'"
            )
