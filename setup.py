#!/usr/bin/env python3
"""
Interactive setup script for the Confluence Doc Plugin.
Run once to configure credentials and register the global Stop hook.
"""
import json
import os
import sys
from pathlib import Path

CLAUDE_DIR = Path.home() / ".claude"
PLUGIN_DIR = Path(__file__).parent
GLOBAL_CONFIG_PATH = CLAUDE_DIR / "doc_plugin_config.json"
SETTINGS_PATH = CLAUDE_DIR / "settings.json"
HOOK_SCRIPT = PLUGIN_DIR / "hook.py"


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or default


def load_settings() -> dict:
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH) as f:
            return json.load(f)
    return {}


def save_settings(settings: dict):
    with open(SETTINGS_PATH, "w") as f:
        json.dump(settings, f, indent=2)


def register_hook(settings: dict) -> dict:
    hook_command = f"py {HOOK_SCRIPT.as_posix()}"
    new_hook = {"type": "command", "command": hook_command}

    hooks = settings.setdefault("hooks", {})
    stop_hooks = hooks.setdefault("Stop", [])

    # Check if already registered
    for entry in stop_hooks:
        for h in entry.get("hooks", []):
            if "confluence_doc" in h.get("command", ""):
                print("Hook already registered in settings.json.")
                return settings

    stop_hooks.append({"matcher": "", "hooks": [new_hook]})
    return settings


def main():
    print("=== Confluence Doc Plugin Setup ===\n")

    # Check pip deps
    try:
        import anthropic  # noqa
        import requests  # noqa
    except ImportError:
        print("Installing required packages...")
        os.system(f"{sys.executable} -m pip install anthropic requests")

    print("Configure your credentials (stored in ~/.claude/doc_plugin_config.json)\n")

    existing = {}
    if GLOBAL_CONFIG_PATH.exists():
        with open(GLOBAL_CONFIG_PATH) as f:
            existing = json.load(f)

    conf_existing = existing.get("confluence", {})
    ant_existing = existing.get("anthropic", {})

    base_url = ask("Confluence base URL (e.g. https://yourorg.atlassian.net/wiki)", conf_existing.get("base_url", ""))
    username = ask("Confluence username (your email)", conf_existing.get("username", ""))
    api_token = ask("Confluence API token", conf_existing.get("api_token", ""))
    space_key = ask("Default Confluence space key (e.g. ENG)", conf_existing.get("space_key", ""))
    anthropic_key = ask("Anthropic API key", ant_existing.get("api_key", ""))

    config = {
        "confluence": {
            "base_url": base_url,
            "username": username,
            "api_token": api_token,
            "space_key": space_key,
        },
        "anthropic": {
            "api_key": anthropic_key,
        },
        "defaults": {
            "model": "claude-sonnet-4-6",
        },
    }

    with open(GLOBAL_CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)
    print(f"\nCredentials saved to {GLOBAL_CONFIG_PATH}")

    # Register hook
    settings = load_settings()
    settings = register_hook(settings)
    save_settings(settings)
    print(f"Stop hook registered in {SETTINGS_PATH}")

    print("\nSetup complete!")
    print("\nTo enable documentation for a project, create .claude/doc_plugin.json in that project:")
    print(json.dumps({
        "enabled": True,
        "project_name": "YourProjectName",
        "parent_page_id": "123456789",
        "space_key": space_key or "ENG",
    }, indent=2))
    print("\nFind the parent_page_id in the Confluence page URL: /pages/<ID>/")


if __name__ == "__main__":
    main()
