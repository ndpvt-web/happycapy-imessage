---
name: happycapy-imessage
description: "Connect HappyCapy AI agent to iMessage. Requires a Mac running BlueBubbles server. iMessages to your Apple ID get answered by HappyCapy with full tool access. Use when user wants iMessage bot, connect iMessage, HappyCapy on iMessage, Apple Messages automation, or says /imessage."
---

> **Mac Required**: iMessage has no Linux API. This skill requires a Mac connected
> to HappyCapy via Capy Bridge with BlueBubbles server installed. If you don't have
> a Mac, see the Telegram or Slack skills instead (`/telegram`, `/slack`).

# HappyCapy iMessage

Connect your HappyCapy AI agent to iMessage. Messages sent to your Apple ID (or phone number) are answered by Claude with full tool access — Bash, file ops, web search, image generation, all installed skills.

---

## Launch Instructions

When this skill is triggered, follow these steps IN ORDER:

### Step 1: Install Dependencies (first time only)

Run the setup script:

```bash
bash ~/.claude/skills/happycapy-imessage/scripts/setup.sh
```

This installs `aiohttp` and `httpx`, creates `~/.happycapy-imessage/history/`.

---

### Step 2: BlueBubbles on Mac (first time only)

BlueBubbles is a free, open-source, MIT-licensed Mac app that exposes a REST API + webhook for iMessage.

**Exact steps on your Mac:**

1. Go to **https://bluebubbles.app** and download the latest release.
2. Open the `.dmg`, drag BlueBubbles to Applications, and launch it.
3. Follow the on-screen setup wizard:
   - Sign in with your **Apple ID** (the same one you use in Messages.app).
   - BlueBubbles will request Accessibility + Full Disk Access permissions in System Preferences — grant both.
4. Once running, go to **BlueBubbles Settings → Server** (or the home screen):
   - Note the **Server URL** (e.g. `http://192.168.1.42:1234` on LAN, or the ngrok URL if using the built-in tunnel).
   - Note the **Server Password** (set it in BlueBubbles → Settings → Security).
5. Keep BlueBubbles running. Your Mac must be awake for the bridge to work.

> **Tip**: Enable "Start at Login" and "Prevent sleep" in BlueBubbles settings for 24/7 operation.

---

### Step 3: Expose HappyCapy Webhook

The HappyCapy webhook server needs a public URL so BlueBubbles (on your Mac) can POST inbound messages to it.

Run this in HappyCapy:

```bash
bash /app/export-port.sh 8766
```

Copy the URL it returns — it looks like `https://abc123-preview.happycapy.ai`. This is your **webhook URL**.

---

### Step 4: Setup Wizard

Check if `~/.happycapy-imessage/config.json` exists:

```bash
test -f ~/.happycapy-imessage/config.json && echo "EXISTS" || echo "NOT_FOUND"
```

If NOT found, run the setup wizard.

#### Wizard — Question 1: BlueBubbles Connection

Use AskUserQuestion:
- header: "BlueBubbles Server"
- question: "Enter your BlueBubbles server URL and password.\n\nThe URL is shown in BlueBubbles on your Mac (home screen or Settings → Server). It looks like:\n- `http://192.168.1.42:1234` (local network)\n- `https://xxx.ngrok.io` (BlueBubbles tunnel)\n\nThe password is set in BlueBubbles → Settings → Security."
- options:
  - "I have both ready — paste via Other" - Provide URL and password
- multiSelect: false

Collect two values from the user's free-text response:
- `bluebubbles_url` — the server URL (strip trailing slash)
- `bluebubbles_password` — the server password

If the user provides them separately, use two follow-up questions.

#### Wizard — Question 2: Webhook URL

Use AskUserQuestion:
- header: "Webhook URL"
- question: "What is your HappyCapy webhook URL?\n\nRun `bash /app/export-port.sh 8766` in HappyCapy to get it. It looks like:\n`https://abc123-preview.happycapy.ai`\n\nPaste the URL below:"
- options:
  - "I already ran export-port.sh — paste via Other"
- multiSelect: false

#### Wizard — Question 3: Access Control

Use AskUserQuestion:
- header: "Who Can Message the Bot?"
- question: "Who should HappyCapy respond to on iMessage?"
- options:
  - "Everyone (Recommended)" - Respond to all incoming iMessages
  - "Specific contacts" - I'll provide allowed email addresses or phone numbers
  - "Only messages I test with" - I'll add contacts after setup
- multiSelect: false

If user selects "Specific contacts", do ONE follow-up:
- header: "Allowed Contacts"
- question: "Enter the allowed handles separated by commas. Use email (Apple ID) or phone in E.164 format.\n\nExample: `alice@example.com, +15551234567, +85292893658`"

#### Wizard — Question 4: Owner Name

Use AskUserQuestion:
- header: "Your Name"
- question: "What name should HappyCapy use when referring to you? This personalizes the system prompt."
- options:
  - "Skip — use no name" - Bot refers to you generically
- multiSelect: false

#### Save Config

After collecting answers, save the config:

```python
import json
from pathlib import Path

config_dir = Path.home() / ".happycapy-imessage"
config_dir.mkdir(parents=True, exist_ok=True)

config = {
    "bluebubbles_url": "<from wizard>",        # e.g. "http://192.168.1.42:1234"
    "bluebubbles_password": "<from wizard>",
    "webhook_url": "<from wizard>",            # e.g. "https://abc123-preview.happycapy.ai"
    "webhook_port": 8766,
    "allowed_handles": [],                     # [] = everyone; or ["alice@icloud.com", "+15551234567"]
    "owner_name": "<from wizard or ''>",
    "model": "claude-sonnet-4-6",
    "max_history": 20,
    "log_level": "INFO"
}

(config_dir / "config.json").write_text(json.dumps(config, indent=2))
print("Config saved.")
```

**Show the user a summary before starting:**

```
Your iMessage bot configuration:
- BlueBubbles URL:  [url]
- Webhook URL:      [webhook_url]
- Access:           [Everyone / Specific: handle1, handle2]
- Owner name:       [name or "(not set)"]
- Model:            claude-sonnet-4-6
- History:          Last 20 exchanges per contact

Starting the iMessage bridge now...
```

---

### Step 5: Register Webhook and Start Bridge

```bash
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh start
```

The start script:
1. Registers the webhook with BlueBubbles (subscribes to `new-message` events).
2. Starts the aiohttp webhook server on port 8766.
3. Writes a PID file to `~/.happycapy-imessage/bridge.pid`.

---

### Step 6: Test

Send an iMessage **from another device** (or another Apple ID) to your Apple ID. HappyCapy should reply within a few seconds.

Try:
- `What time is it?`
- `Run ls /tmp on the server`
- `Search the web for latest AI news`

---

## Daemon Management

```bash
# Start
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh start

# Stop
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh stop

# Restart
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh restart

# Check status
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh status

# View logs (live)
tail -f ~/.happycapy-imessage/bridge.log
```

---

## How It Works

```
iMessage → BlueBubbles Mac server → webhook POST to HappyCapy
  → bridge.py (aiohttp :8766) → subprocess: claude --print (full tool access)
  → response sent via BlueBubbles REST API → iMessage reply
```

Conversation history is stored per-contact in `~/.happycapy-imessage/history/{handle_hash}.json`. The last 20 exchanges are sent as context. Claude Code CLI gives the bot full tool access — Bash, web search, image generation, any installed skill.

---

## Reconfiguring

To change BlueBubbles URL, password, webhook, or contacts:

```bash
rm ~/.happycapy-imessage/config.json
# Re-run the skill — setup wizard launches again
```

Or edit directly and restart:

```bash
nano ~/.happycapy-imessage/config.json
bash ~/.claude/skills/happycapy-imessage/scripts/start.sh restart
```

---

## Troubleshooting

**BlueBubbles not reachable from HappyCapy:**
- Confirm BlueBubbles is running on your Mac (`http://[mac-ip]:port` should be accessible).
- If Mac is on a different network, use the BlueBubbles built-in ngrok tunnel (Settings → Proxy Service).
- Firewall: make sure port 1234 (or your chosen port) is not blocked.
- Test: `curl "http://[your-bb-url]/api/v1/server/info?password=[pass]"` should return JSON.

**Mac asleep / bridge down:**
- Enable "Prevent display sleep" in BlueBubbles settings.
- Use macOS Energy Saver → disable sleep for the Mac (Power Adapter).
- If you use a laptop, keep it plugged in and lid open, or use `caffeinate -di &` on the Mac.

**Webhook not firing (no inbound messages received):**
1. Check that the webhook was registered: `curl "[bb-url]/api/v1/webhook?password=[pass]"` should list your URL.
2. Restart the bridge (re-registration runs on every start): `bash ~/.claude/skills/happycapy-imessage/scripts/start.sh restart`.
3. Verify your webhook URL is publicly reachable: `curl [webhook_url]/health` should return `{"status":"ok"}`.
4. Check BlueBubbles logs on Mac (Help → View Logs).

**Bot replies to its own sent messages (echo loop):**
- The bridge filters out outgoing messages via the `isFromMe` field in the BlueBubbles webhook payload. If you see loops, check bridge.log for `[SKIP outgoing]` lines.

**"chatGuid not found" error when sending:**
- The handle format must be `iMessage;-;email@example.com` or `iMessage;-;+15551234567`.
- Make sure the Apple ID or phone number is correctly formatted in `allowed_handles`.

**Response timeout:**
- Claude is taking >120s (complex task). Check `bridge.log` for the full subprocess output.
- For long tasks, increase `CLAUDE_TIMEOUT` at the top of `bridge.py`.

**Setup script missing aiohttp / httpx:**
```bash
bash ~/.claude/skills/happycapy-imessage/scripts/setup.sh
```
