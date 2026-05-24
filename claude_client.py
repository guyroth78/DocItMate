import json
import anthropic

MODEL = "claude-sonnet-4-6"
MAX_TRANSCRIPT_TURNS = 10
MAX_TRANSCRIPT_CHARS = 40_000


def _unwrap(entry: dict) -> dict:
    """Unwrap Claude Code transcript wrapper entries to get the inner message dict."""
    if entry.get("role"):
        return entry
    inner = entry.get("message")
    if isinstance(inner, dict) and inner.get("role"):
        return inner
    return entry


def _truncate_transcript(transcript: list[dict]) -> str:
    """Format transcript, keeping the last N turns within char limit."""
    messages = [_unwrap(m) for m in transcript if _unwrap(m).get("role") in ("user", "human", "assistant")]
    recent = messages[-MAX_TRANSCRIPT_TURNS * 2:]

    lines = []
    for msg in recent:
        role = msg["role"].upper()
        content = msg.get("content", "")
        if isinstance(content, list):
            content = " ".join(
                block.get("text", "") for block in content if isinstance(block, dict)
            )
        lines.append(f"--- {role} ---\n{content}")

    full = "\n\n".join(lines)
    if len(full) > MAX_TRANSCRIPT_CHARS:
        full = full[-MAX_TRANSCRIPT_CHARS:]
    return full


def should_update(client: anthropic.Anthropic, transcript: list[dict], project_name: str) -> dict:
    """Returns {"update_manual": bool, "update_spec": bool, "reasoning": str}."""
    turn_text = _truncate_transcript(transcript)

    response = client.messages.create(
        model=MODEL,
        max_tokens=200,
        temperature=0,
        system=(
            "You are a documentation relevance classifier. Determine whether a new "
            "conversation turn contains information that would meaningfully improve "
            "existing software documentation pages.\n\n"
            "Respond ONLY with valid JSON matching this schema:\n"
            '{"update_manual": boolean, "update_spec": boolean, "reasoning": string}\n\n'
            "update_manual = true if the turn reveals new user-facing behavior, workflows, "
            "commands, configuration options, or usage patterns.\n"
            "update_spec = true if the turn reveals new architectural decisions, component "
            "interactions, data flows, APIs, schema changes, or implementation details.\n"
            "reasoning = one sentence explaining your decision."
        ),
        messages=[
            {
                "role": "user",
                "content": f"Project: {project_name}\n\nNew conversation turn:\n{turn_text}",
            }
        ],
    )

    text = response.content[0].text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def generate_page(
    client: anthropic.Anthropic,
    transcript: list[dict],
    project_name: str,
    page_type: str,
    current_body: str,
) -> str:
    """Generate updated Confluence storage format body for the given page type."""
    if page_type == "user_manual":
        focus = (
            "This page is for REGULAR END-USERS only — people who use the application, not those who deploy or maintain it. "
            "Focus exclusively on: what the application does and what value it provides, "
            "the features and commands available to users, how to navigate the UI to run each feature, "
            "and what output or result the user receives. "
            "Do NOT include installation, deployment, configuration, environment variables, API keys, "
            "server setup, or any admin/ops content — that belongs in the Technical Specification."
        )
        page_label = "User Manual"
    else:
        focus = (
            "Focus on: architecture overview, components, data flow, APIs, "
            "configuration schema, dependencies, and design decisions. "
            "Include a dedicated 'Administration & Deployment' section covering installation, "
            "configuration, environment variables, API keys, server setup, and any operational "
            "tasks required to deploy and maintain the application."
        )
        page_label = "Technical Specification"

    transcript_text = _truncate_transcript(transcript)

    system_prompt = (
        f"You are a technical writer maintaining a Confluence {page_label} for the project '{project_name}'.\n"
        "You will receive the current page content (in Confluence storage format) and a conversation transcript. "
        "Produce an updated version of the page that incorporates any new information from the transcript.\n\n"
        "Rules:\n"
        "- Preserve all existing accurate content; only add, clarify, or correct\n"
        "- Do not remove sections unless the transcript explicitly shows they are obsolete\n"
        "- Use Confluence storage format (XHTML-based) for your output\n"
        "- Structure with h2/h3 headings, bullet lists (<ul><li>), and code blocks "
        '(<ac:structured-macro ac:name="code">) where appropriate\n'
        "- Output ONLY the storage format XML body — no explanation, no markdown wrapper\n"
        "- Be concise: use short bullet points and brief sentences. Avoid prose paragraphs. "
        "The entire page must fit within 2048 tokens — prioritize coverage over detail.\n"
        "- ONLY document features that are explicitly mentioned in the transcript or already present in the current page. "
        "Do not infer, invent, or add features based on what similar tools typically offer.\n"
        f"- {focus}\n\n"
        "Current page content:\n"
        f"<current_page>\n{current_body or '(empty — this is a new page)'}\n</current_page>"
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Conversation transcript (most recent turns):\n{transcript_text}\n\n"
                    f"Generate the updated {page_label} page body now."
                ),
            }
        ],
    )

    return response.content[0].text.strip()
