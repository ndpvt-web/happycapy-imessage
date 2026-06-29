#!/usr/bin/env python3
"""
HappyCapy iMessage Bridge
Receives iMessages via BlueBubbles webhook, replies via Claude CLI.

Architecture:
  iMessage → BlueBubbles Mac server → webhook POST here
  → claude --print → BlueBubbles REST API → iMessage reply
"""

import asyncio
import hashlib
import json
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import aiohttp
import httpx
from aiohttp import web

# ── Config ────────────────────────────────────────────────────────────────────
CONFIG_PATH = Path.home() / ".happycapy-imessage" / "config.json"
HISTORY_DIR = Path.home() / ".happycapy-imessage" / "history"
LOG_PATH = Path.home() / ".happycapy-imessage" / "bridge.log"

CLAUDE_TIMEOUT = 180  # seconds for claude --print subprocess
MAX_MSG_LEN = 1600    # split responses longer than this

# ── Bootstrap ─────────────────────────────────────────────────────────────────
HISTORY_DIR.mkdir(parents=True, exist_ok=True)

def load_config() -> dict:
    if not CONFIG_PATH.exists():
        print(f"ERROR: Config not found at {CONFIG_PATH}. Run the setup wizard first.", file=sys.stderr)
        sys.exit(1)
    return json.loads(CONFIG_PATH.read_text())

CONFIG = load_config()

# ── Logging ───────────────────────────────────────────────────────────────────
log_level = getattr(logging, CONFIG.get("log_level", "INFO").upper(), logging.INFO)
logging.basicConfig(
    level=log_level,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_PATH),
    ],
)
log = logging.getLogger("imessage-bridge")

# ── BlueBubbles helpers ───────────────────────────────────────────────────────
BB_URL = CONFIG["bluebubbles_url"].rstrip("/")
BB_PASS = CONFIG["bluebubbles_password"]


async def send_imessage(address: str, text: str) -> None:
    """Send an iMessage via BlueBubbles REST API."""
    chat_guid = f"iMessage;-;{address}"
    url = f"{BB_URL}/api/v1/message/text"
    payload = {"chatGuid": chat_guid, "message": text}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, params={"password": BB_PASS}, json=payload)
        if resp.status_code not in (200, 201):
            log.error("BlueBubbles send failed %s: %s", resp.status_code, resp.text[:200])
        else:
            log.info("Sent to %s (%d chars)", address, len(text))


async def register_webhook(webhook_url: str) -> None:
    """Register this bridge as a BlueBubbles webhook. Replaces any existing one."""
    async with httpx.AsyncClient(timeout=15) as client:
        # Remove existing webhook(s) so we don't accumulate duplicates
        try:
            del_resp = await client.delete(
                f"{BB_URL}/api/v1/webhook",
                params={"password": BB_PASS},
            )
            log.info("Cleared old webhooks: %s", del_resp.status_code)
        except Exception as exc:
            log.warning("Could not clear old webhooks: %s", exc)

        # Register new
        full_hook = f"{webhook_url.rstrip('/')}/webhook"
        reg_resp = await client.post(
            f"{BB_URL}/api/v1/webhook",
            params={"password": BB_PASS},
            json={"url": full_hook, "events": ["new-message"]},
        )
        if reg_resp.status_code in (200, 201):
            log.info("Webhook registered: %s", full_hook)
        else:
            log.error("Webhook registration failed %s: %s", reg_resp.status_code, reg_resp.text[:300])


# ── History ───────────────────────────────────────────────────────────────────
def _history_path(handle: str) -> Path:
    hsh = hashlib.sha256(handle.encode()).hexdigest()[:16]
    return HISTORY_DIR / f"{hsh}.json"


def load_history(handle: str) -> list[dict]:
    p = _history_path(handle)
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            return []
    return []


def save_history(handle: str, history: list[dict]) -> None:
    max_hist = CONFIG.get("max_history", 20)
    # Keep last max_history exchanges (each exchange = user + assistant = 2 entries)
    trimmed = history[-(max_hist * 2):]
    _history_path(handle).write_text(json.dumps(trimmed, ensure_ascii=False, indent=2))


# ── Claude invocation ─────────────────────────────────────────────────────────
def build_prompt(handle: str, text: str, history: list[dict]) -> str:
    owner_name = CONFIG.get("owner_name", "")
    owner_str = f"on {owner_name}'s Apple ID" if owner_name else "via iMessage"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    system = (
        f"You are HappyCapy, an AI agent accessible {owner_str}.\n"
        f"You have full access to all HappyCapy tools: run bash commands, read/write files, "
        f"search the web, generate images/videos, use any installed skill.\n"
        f"Keep responses natural for iMessage — conversational, no heavy markdown.\n"
        f"Do not use bullet points or headers unless the user specifically asks for formatted output.\n"
        f"Current time: {now}\n"
        f"Sender: {handle}"
    )

    # Build conversation history section
    history_lines = []
    for entry in history:
        role = entry.get("role", "user")
        content = entry.get("content", "")
        prefix = "User" if role == "user" else "Assistant"
        history_lines.append(f"{prefix}: {content}")

    history_text = "\n".join(history_lines) if history_lines else "(no prior conversation)"

    prompt = (
        f"SYSTEM:\n{system}\n\n"
        f"CONVERSATION HISTORY:\n{history_text}\n\n"
        f"NEW MESSAGE FROM {handle}:\n{text}\n\n"
        f"Reply naturally as HappyCapy:"
    )
    return prompt


def invoke_claude(prompt: str) -> str:
    """Call claude --print with the given prompt. Returns the response text."""
    model = CONFIG.get("model", "claude-sonnet-4-6")
    try:
        result = subprocess.run(
            ["claude", "--print", "--model", model],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=CLAUDE_TIMEOUT,
        )
        if result.returncode != 0:
            log.error("claude --print error: %s", result.stderr[:500])
            return "Sorry, I ran into an error. Please try again."
        return result.stdout.strip()
    except subprocess.TimeoutExpired:
        log.error("claude --print timed out after %ds", CLAUDE_TIMEOUT)
        return "That took too long to process. Please try a simpler request."
    except FileNotFoundError:
        log.error("claude CLI not found in PATH")
        return "HappyCapy is not configured correctly (claude CLI missing)."


def split_response(text: str, max_len: int = MAX_MSG_LEN) -> list[str]:
    """Split long responses into chunks at sentence boundaries."""
    if len(text) <= max_len:
        return [text]

    chunks = []
    while len(text) > max_len:
        # Try to split at a sentence boundary near max_len
        split_at = max_len
        for sep in (". ", "? ", "! ", "\n\n", "\n", " "):
            pos = text.rfind(sep, 0, max_len)
            if pos > max_len // 2:
                split_at = pos + len(sep)
                break
        chunks.append(text[:split_at].strip())
        text = text[split_at:].strip()
    if text:
        chunks.append(text)
    return chunks


# ── Access control ─────────────────────────────────────────────────────────────
def is_allowed(handle: str) -> bool:
    allowed = CONFIG.get("allowed_handles", [])
    if not allowed:
        return True  # empty list = everyone
    return handle in allowed or handle.lower() in [h.lower() for h in allowed]


# ── Webhook handler ───────────────────────────────────────────────────────────
async def handle_webhook(request: web.Request) -> web.Response:
    """Receive BlueBubbles webhook POST and dispatch to Claude."""
    try:
        data = await request.json()
    except Exception as exc:
        log.warning("Could not parse webhook JSON: %s", exc)
        return web.Response(status=400, text="bad json")

    log.debug("Webhook payload: %s", json.dumps(data)[:500])

    # BlueBubbles wraps the payload: {"type": "new-message", "data": {...}}
    event_type = data.get("type", "")
    if event_type != "new-message":
        log.debug("Ignoring event type: %s", event_type)
        return web.Response(text="ok")

    msg = data.get("data", data)

    # Filter outgoing messages (sent by us — don't echo loop)
    is_from_me = msg.get("isFromMe", False)
    if is_from_me:
        log.debug("[SKIP outgoing] message from self")
        return web.Response(text="ok")

    # Extract text
    text = (msg.get("text") or "").strip()
    if not text:
        log.debug("[SKIP] empty message text")
        return web.Response(text="ok")

    # Extract sender handle
    # BlueBubbles may nest handle info under "handle" or "chats"
    handle = None
    handle_obj = msg.get("handle") or {}
    if isinstance(handle_obj, dict):
        handle = handle_obj.get("address") or handle_obj.get("id")
    if not handle:
        # Try top-level address field
        handle = msg.get("address") or msg.get("handleId") or msg.get("from")
    if not handle:
        log.warning("Could not extract sender handle from payload: %s", json.dumps(msg)[:300])
        return web.Response(text="ok")

    log.info("Received from %s: %s", handle, text[:100])

    # Access control
    if not is_allowed(handle):
        log.info("[BLOCKED] %s not in allowed_handles", handle)
        return web.Response(text="ok")

    # Process async so we return 200 to BlueBubbles immediately
    asyncio.create_task(process_message(handle, text))
    return web.Response(text="ok")


async def process_message(handle: str, text: str) -> None:
    """Build context, call Claude, send reply."""
    history = load_history(handle)
    prompt = build_prompt(handle, text, history)

    log.info("Calling claude for %s...", handle)
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(None, invoke_claude, prompt)
    log.info("Response for %s (%d chars): %s...", handle, len(response), response[:80])

    # Update history
    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": response})
    save_history(handle, history)

    # Send reply (split if needed)
    chunks = split_response(response)
    for chunk in chunks:
        await send_imessage(handle, chunk)
        if len(chunks) > 1:
            await asyncio.sleep(0.5)  # small delay between chunks


# ── Health check endpoint ─────────────────────────────────────────────────────
async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "bridge": "happycapy-imessage"})


# ── Main ───────────────────────────────────────────────────────────────────────
async def main() -> None:
    webhook_url = CONFIG.get("webhook_url", "")
    port = CONFIG.get("webhook_port", 8766)

    log.info("=== HappyCapy iMessage Bridge starting ===")
    log.info("BlueBubbles: %s", BB_URL)
    log.info("Webhook port: %d", port)

    # Register webhook with BlueBubbles
    if webhook_url:
        try:
            await register_webhook(webhook_url)
        except Exception as exc:
            log.error("Webhook registration error: %s", exc)
    else:
        log.warning("webhook_url not set in config — skipping registration")

    # Start aiohttp server
    app = web.Application()
    app.router.add_post("/webhook", handle_webhook)
    app.router.add_get("/health", handle_health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    log.info("Webhook server listening on port %d", port)
    log.info("Bridge is live. Waiting for iMessages...")

    # Run forever
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        log.info("Bridge shutting down.")
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
