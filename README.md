# HappyCapy iMessage Skill

Connect your HappyCapy AI agent to iMessage. Once set up, messages sent to your Apple ID are answered by Claude with full HappyCapy tool access — Bash, file ops, web search, image generation, 300,000+ Skills.

## What This Does

iMessages to your Apple ID (or phone number) are routed to HappyCapy via the BlueBubbles open-source Mac server. The bridge receives inbound messages via webhook, processes them with Claude, and sends replies back through the BlueBubbles REST API. Conversation history is stored per-contact for natural multi-turn conversations.

## Requirements

- HappyCapy sandbox (happycapy.ai)
- Mac with BlueBubbles server installed (https://bluebubbles.app) — free, MIT licensed
- Python 3.11+ (pre-installed on HappyCapy)

## Install as HappyCapy Skill

```bash
git clone https://github.com/ndpvt-web/happycapy-imessage ~/.claude/skills/happycapy-imessage
```

Then in HappyCapy, say: "connect iMessage" or "/imessage"

## File Structure

```
SKILL.md              — Setup wizard and usage instructions
scripts/
  setup.sh            — One-time dependency install (aiohttp, httpx)
  bridge.py           — Main bridge process (aiohttp webhook server → claude --print)
  start.sh            — Start/stop/status/restart daemon manager
  stop.sh             — Stop convenience wrapper
references/
  config-schema.md    — All config fields documented
```

## Architecture

```
iMessage → BlueBubbles Mac server → webhook POST to HappyCapy
  → bridge.py (aiohttp :8766) → subprocess: claude --print (full tool access)
  → response sent via BlueBubbles REST API → iMessage reply
```

BlueBubbles runs on your Mac and exposes a REST API + webhook for iMessage. The HappyCapy bridge runs an aiohttp server on port 8766, receives webhook events from BlueBubbles, calls the Claude Code CLI for each message, and sends replies back. A public webhook URL is needed so BlueBubbles (on your Mac) can reach the HappyCapy sandbox.

## License

MIT
