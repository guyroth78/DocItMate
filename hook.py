#!/usr/bin/env python3
"""
Claude Code Stop hook — auto-updates Confluence documentation after each response.
Reads JSON from stdin (Claude Code hook payload), exits 0 always.
"""
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

LOG_PATH = Path(__file__).parent / "run.log"


def log(session_id: str, project: str, msg: str):
    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"{timestamp} | {session_id[:8]} | {project} | {msg}\n"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass


def main():
    raw = sys.stdin.read()
    if not raw.strip():
        sys.exit(0)

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        log("unknown", "unknown", "skip | could not parse hook payload JSON")
        sys.exit(0)

    session_id = payload.get("session_id", "unknown")
    cwd = payload.get("cwd", "")

    transcript_path = payload.get("transcript_path", "")
    transcript = []
    if transcript_path:
        try:
            with open(transcript_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        transcript.append(json.loads(line))
        except Exception as e:
            log(session_id, cwd, f"skip | could not read transcript_path: {e}")
            sys.exit(0)

    log(session_id, cwd, f"hook fired | cwd={cwd} | transcript_path={transcript_path!r} | raw_entries={len(transcript)}")

    # Import here so import errors are caught below
    from config_loader import load_config
    global_config, project_config = load_config(cwd)

    if global_config is None:
        log(session_id, cwd, "skip | no doc_plugin.json found for this project (or plugin disabled)")
        sys.exit(0)

    project_name = project_config["project_name"]

    # Guard: need at least one human + one assistant message
    # Transcript entries are wrapper objects; the actual message is under the "message" key.
    def get_role(entry):
        return entry.get("role") or entry.get("message", {}).get("role")

    def unwrap(entry):
        if entry.get("role"):
            return entry
        inner = entry.get("message")
        if isinstance(inner, dict):
            return inner
        return entry

    all_roles = list({get_role(m) for m in transcript})
    messages = [unwrap(m) for m in transcript if get_role(m) in ("user", "human", "assistant")]
    log(session_id, project_name, f"debug | roles_found={all_roles} | matching_messages={len(messages)}")
    if len(messages) < 2:
        log(session_id, project_name, "skip | transcript has fewer than 2 messages")
        sys.exit(0)

    import anthropic
    from claude_client import should_update, generate_page
    from confluence_client import (
        build_headers,
        get_space_id,
        get_or_create_page,
        update_page,
    )

    # Triage: decide if update is needed
    anthropic_key = global_config["anthropic"]["api_key"]
    ai_client = anthropic.Anthropic(api_key=anthropic_key)

    log(session_id, project_name, "triaging | calling Claude to decide whether update is needed")
    decision = should_update(ai_client, transcript, project_name)
    update_manual = decision.get("update_manual", False)
    update_spec = decision.get("update_spec", False)
    log(session_id, project_name, f"triage result | update_manual={update_manual} update_spec={update_spec} | {decision.get('reasoning', '')}")

    if not update_manual and not update_spec:
        log(session_id, project_name, f"skip | {decision.get('reasoning', '')}")
        sys.exit(0)

    # Set up Confluence
    conf = global_config["confluence"]
    base_url = conf["base_url"].rstrip("/")
    headers = build_headers(conf["username"], conf["api_token"])
    space_key = project_config.get("space_key") or conf.get("space_key", "")
    parent_page_id = project_config["parent_page_id"]

    space_id = get_space_id(base_url, space_key, headers)

    updated = []

    if update_manual:
        title = f"{project_name} - User Manual"
        cache_key = f"{space_key}:{project_name}:manual"
        page_id, version, current_body = get_or_create_page(
            base_url, headers, space_id, parent_page_id, title, cache_key
        )
        new_body = generate_page(ai_client, transcript, project_name, "user_manual", current_body)
        update_page(base_url, headers, page_id, title, version, new_body, cache_key)
        updated.append("manual")

    if update_spec:
        title = f"{project_name} - Technical Specification"
        cache_key = f"{space_key}:{project_name}:spec"
        page_id, version, current_body = get_or_create_page(
            base_url, headers, space_id, parent_page_id, title, cache_key
        )
        new_body = generate_page(ai_client, transcript, project_name, "technical_spec", current_body)
        update_page(base_url, headers, page_id, title, version, new_body, cache_key)
        updated.append("spec")

    log(session_id, project_name, f"updated={','.join(updated)} | {decision.get('reasoning', '')}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never surface errors to Claude Code UI
        try:
            err = traceback.format_exc()
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"{datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')} | ERROR | {err}\n")
        except Exception:
            pass
    sys.exit(0)
