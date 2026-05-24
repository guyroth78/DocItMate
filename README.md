# DocItMate

**DocItMate** is a free Claude Code plugin that automatically keeps your Confluence documentation up to date — with zero effort. Every time Claude Code finishes a response in your project, DocItMate reads the conversation and intelligently decides whether your **User Manual** or **Technical Specification** pages in Confluence need updating. If they do, it rewrites them. If they don't, it does nothing.

No commands to run. No documentation to remember to write. It just works in the background.

---

## How it works

DocItMate installs a **Stop hook** into Claude Code's global settings. After each Claude Code session turn:

1. It reads the conversation transcript.
2. It calls Claude to decide whether any documentation-worthy information was discussed.
3. If yes, it generates updated Confluence page content and publishes it automatically.

Each project gets two Confluence pages maintained for it:
- **`<ProjectName> - User Manual`** — user-facing features, workflows, and commands
- **`<ProjectName> - Technical Specification`** — architecture, APIs, configuration, and deployment

---

## Prerequisites

Before installing, make sure you have:

- **Python 3.8+** installed and available in your terminal
- **Claude Code** installed ([claude.ai/code](https://claude.ai/code))
- A **Confluence Cloud** account with permission to create pages
- An **Atlassian API token** (see below)
- An **Anthropic API key** (see below)

---

## Step 1 — Get your Atlassian credentials

You need three things from Atlassian:

### Confluence base URL
This is the root URL of your Confluence site. It looks like:
```
https://yourorg.atlassian.net/wiki
```
Find it by opening any Confluence page and copying the domain up to and including `/wiki`.

### Atlassian account email
The email address you use to log in to Atlassian (e.g. `you@yourcompany.com`).

### Atlassian API token
1. Go to [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens)
2. Click **Create API token**
3. Give it a label (e.g. `DocItMate`) and click **Create**
4. Copy the token — you will not be able to see it again

> **Security note:** This token grants API access to your Atlassian account. Treat it like a password. DocItMate stores it in `~/.claude/doc_plugin_config.json` on your local machine — never commit that file to version control.

---

## Step 2 — Get your Anthropic API key

DocItMate uses Claude (via the Anthropic API) to analyze transcripts and generate documentation.

1. Go to [console.anthropic.com](https://console.anthropic.com)
2. Navigate to **API Keys** and click **Create Key**
3. Copy the key (starts with `sk-ant-...`)

> **Note:** API usage is billed to your Anthropic account. DocItMate makes two small API calls per relevant session turn — triage (fast, ~200 tokens) and page generation (up to ~2048 tokens). Costs are typically a few cents per day for active projects.

---

## Step 3 — Install DocItMate

Clone the repository and run the setup script:

```bash
git clone https://github.com/guyroth78/DocItMate.git
cd DocItMate
python setup.py
```

The setup script will:
- Install the required Python packages (`anthropic`, `requests`)
- Prompt you for your credentials and save them to `~/.claude/doc_plugin_config.json`
- Register the Stop hook in `~/.claude/settings.json`

You will be prompted for:

| Prompt | What to enter |
|---|---|
| Confluence base URL | e.g. `https://yourorg.atlassian.net/wiki` |
| Confluence username | Your Atlassian account email |
| Confluence API token | The token you created in Step 1 |
| Default Confluence space key | The short key for your space, e.g. `ENG` or `DOCS` |
| Anthropic API key | The key you created in Step 2 |

---

## Step 4 — Enable DocItMate for a project

DocItMate is **opt-in per project**. To enable it for a project, create a file at `.claude/doc_plugin.json` inside that project's root directory:

```json
{
  "enabled": true,
  "project_name": "MyApp",
  "parent_page_id": "123456789",
  "space_key": "ENG"
}
```

| Field | Description |
|---|---|
| `enabled` | Set to `true` to activate. Set to `false` to pause without deleting the file. |
| `project_name` | The name used as a prefix for your Confluence pages. |
| `parent_page_id` | The Confluence page ID under which DocItMate will create documentation pages. |
| `space_key` | The Confluence space key for this project. Overrides the global default if set. |

### Finding the parent page ID

Open the Confluence page you want to use as the parent, and look at the URL:
```
https://yourorg.atlassian.net/wiki/spaces/ENG/pages/123456789/My+Parent+Page
                                                            ^^^^^^^^^^^
                                                            this is the ID
```

### Finding the space key

Open any page in your Confluence space. The space key appears in the URL:
```
https://yourorg.atlassian.net/wiki/spaces/ENG/pages/...
                                          ^^^
                                          space key
```

---

## Verifying it works

After your next Claude Code session in an enabled project, check the log file:

```bash
cat /path/to/DocItMate/run.log
```

A successful run looks like:
```
2026-05-24T10:23:01Z | a1b2c3d4 | MyApp | hook fired | cwd=/path/to/myapp
2026-05-24T10:23:02Z | a1b2c3d4 | MyApp | triaging | calling Claude to decide whether update is needed
2026-05-24T10:23:03Z | a1b2c3d4 | MyApp | triage result | update_manual=true update_spec=false | New UI workflow discussed
2026-05-24T10:23:06Z | a1b2c3d4 | MyApp | updated=manual | New UI workflow discussed
```

If the log says `skip | no doc_plugin.json found`, double-check that `.claude/doc_plugin.json` exists in your project root.

---

## Configuration reference

### Global config — `~/.claude/doc_plugin_config.json`

Stores your credentials. Edit this file directly to update tokens after initial setup.

```json
{
  "confluence": {
    "base_url": "https://yourorg.atlassian.net/wiki",
    "username": "you@yourcompany.com",
    "api_token": "YOUR_ATLASSIAN_TOKEN",
    "space_key": "ENG"
  },
  "anthropic": {
    "api_key": "sk-ant-..."
  },
  "defaults": {
    "model": "claude-sonnet-4-6"
  }
}
```

### Per-project config — `.claude/doc_plugin.json`

See Step 4 above. A `space_key` here overrides the global default for that project.

---

## Disabling DocItMate

**For a specific project:** Set `"enabled": false` in `.claude/doc_plugin.json`, or delete the file.

**Globally:** Remove the Stop hook entry from `~/.claude/settings.json`. Look for the block containing `confluence_doc` under `hooks > Stop` and delete it.

---

## Troubleshooting

**Hook never fires**
- Confirm the hook is registered: open `~/.claude/settings.json` and look for `confluence_doc` under `hooks > Stop`.
- Re-run `python setup.py` to re-register.

**"Space not found" error in log**
- Double-check the `space_key` value — it's case-sensitive (usually uppercase, e.g. `ENG` not `eng`).

**"401 Unauthorized" from Confluence**
- Your Atlassian API token may have expired or been revoked. Generate a new one and update `~/.claude/doc_plugin_config.json`.

**Pages not being updated even after relevant conversations**
- DocItMate is conservative — it only updates when the triage classifier is confident. If a conversation is very short (fewer than 2 messages), it will be skipped. This is by design to avoid noise.

---

## License

MIT — free to use, modify, and distribute.
