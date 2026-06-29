# HappyCapy iMessage — Config Schema

Config file location: `~/.happycapy-imessage/config.json`

## Full Schema

```json
{
  "bluebubbles_url": "http://192.168.1.42:1234",
  "bluebubbles_password": "your-bluebubbles-password",
  "webhook_url": "https://abc123-preview.happycapy.ai",
  "webhook_port": 8766,
  "allowed_handles": [],
  "owner_name": "",
  "model": "claude-sonnet-4-6",
  "max_history": 20,
  "log_level": "INFO"
}
```

## Field Reference

| Field | Type | Default | Description |
|---|---|---|---|
| `bluebubbles_url` | string | — | **Required.** Full URL to your BlueBubbles server, e.g. `http://192.168.1.42:1234` or `https://xxx.ngrok.io`. No trailing slash. |
| `bluebubbles_password` | string | — | **Required.** The password set in BlueBubbles → Settings → Security. |
| `webhook_url` | string | — | **Required.** Public URL where HappyCapy is reachable (from `bash /app/export-port.sh 8766`). BlueBubbles will POST inbound messages here. |
| `webhook_port` | integer | `8766` | Local port for the aiohttp webhook server. Must match what was exported. |
| `allowed_handles` | array | `[]` | List of Apple IDs (email) or phone numbers (E.164 format) that the bot will respond to. Empty array = respond to everyone. |
| `owner_name` | string | `""` | Your name. Injected into the Claude system prompt for personalization. |
| `model` | string | `"claude-sonnet-4-6"` | Claude model passed to `claude --print --model`. |
| `max_history` | integer | `20` | Number of conversation exchanges (user + assistant pairs) to retain per contact. |
| `log_level` | string | `"INFO"` | Python logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR`. |

## Notes

### `bluebubbles_url`
- LAN: `http://[mac-local-ip]:[port]` — works when HappyCapy and Mac are on the same network.
- Remote: Use BlueBubbles' built-in proxy tunnel (Settings → Proxy Service → ngrok). The ngrok URL looks like `https://abc123.ngrok.io`.
- Test connectivity: `curl "[url]/api/v1/server/info?password=[pass]"` should return `{"status": 200, ...}`.

### `allowed_handles`
Format each entry as:
- Email (Apple ID): `alice@icloud.com`
- Phone (E.164): `+15551234567`, `+85292893658`

The bridge matches case-insensitively for emails.

### `webhook_port`
Port 8766 is the default. The port must be exported via `bash /app/export-port.sh 8766` before starting the bridge. The exported public URL is your `webhook_url`.

### `max_history`
Each exchange is stored as two entries (user message + assistant reply). `max_history: 20` retains the last 20 user+assistant pairs (40 entries) per contact. History is stored at `~/.happycapy-imessage/history/{handle_hash}.json`.

## Minimal Working Config

```json
{
  "bluebubbles_url": "http://192.168.1.42:1234",
  "bluebubbles_password": "mysecretpass",
  "webhook_url": "https://xyz-preview.happycapy.ai",
  "webhook_port": 8766,
  "allowed_handles": [],
  "owner_name": "Alex",
  "model": "claude-sonnet-4-6",
  "max_history": 20,
  "log_level": "INFO"
}
```
