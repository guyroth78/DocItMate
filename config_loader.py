import json
import os
from pathlib import Path

GLOBAL_CONFIG_PATH = Path.home() / ".claude" / "doc_plugin_config.json"


def load_global_config() -> dict:
    if not GLOBAL_CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Global config not found at {GLOBAL_CONFIG_PATH}. "
            "Please create it with your Confluence and Anthropic credentials."
        )
    with open(GLOBAL_CONFIG_PATH) as f:
        return json.load(f)


def load_project_config(cwd: str) -> dict | None:
    project_config_path = Path(cwd) / ".claude" / "doc_plugin.json"
    if not project_config_path.exists():
        return None
    with open(project_config_path) as f:
        config = json.load(f)
    if not config.get("enabled", True):
        return None
    return config


def load_config(cwd: str) -> tuple[dict, dict] | tuple[None, None]:
    """Returns (global_config, project_config) or (None, None) if plugin disabled for this project."""
    project_config = load_project_config(cwd)
    if project_config is None:
        return None, None
    global_config = load_global_config()
    return global_config, project_config
