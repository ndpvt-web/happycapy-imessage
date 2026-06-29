#!/bin/bash
# HappyCapy iMessage Bridge — Start/Stop/Restart/Status
# Usage: bash start.sh [start|stop|restart|status]

set -e

BRIDGE_SCRIPT="$HOME/.claude/skills/happycapy-imessage/scripts/bridge.py"
PID_FILE="$HOME/.happycapy-imessage/bridge.pid"
LOG_FILE="$HOME/.happycapy-imessage/bridge.log"
DATA_DIR="$HOME/.happycapy-imessage"

mkdir -p "$DATA_DIR/history"

ACTION="${1:-start}"

# ── Helpers ──────────────────────────────────────────────────────────────────
is_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            return 0
        fi
    fi
    return 1
}

stop_bridge() {
    if is_running; then
        PID=$(cat "$PID_FILE")
        echo "Stopping bridge (PID $PID)..."
        kill "$PID" 2>/dev/null || true
        sleep 1
        if kill -0 "$PID" 2>/dev/null; then
            kill -9 "$PID" 2>/dev/null || true
        fi
        rm -f "$PID_FILE"
        echo "Bridge stopped."
    else
        echo "Bridge is not running."
    fi
}

start_bridge() {
    if is_running; then
        PID=$(cat "$PID_FILE")
        echo "Bridge is already running (PID $PID)."
        return
    fi

    # Ensure port 8766 is exported / accessible
    # (User should have already run: bash /app/export-port.sh 8766)
    echo "Starting HappyCapy iMessage bridge..."
    echo "Logs: $LOG_FILE"

    nohup python3 "$BRIDGE_SCRIPT" >> "$LOG_FILE" 2>&1 &
    BRIDGE_PID=$!
    echo "$BRIDGE_PID" > "$PID_FILE"

    # Give it a moment to detect early crash
    sleep 2
    if kill -0 "$BRIDGE_PID" 2>/dev/null; then
        echo "Bridge started (PID $BRIDGE_PID)."
        echo "Tail logs: tail -f $LOG_FILE"
    else
        echo "ERROR: Bridge failed to start. Check logs: $LOG_FILE"
        tail -20 "$LOG_FILE" 2>/dev/null || true
        rm -f "$PID_FILE"
        exit 1
    fi
}

status_bridge() {
    if is_running; then
        PID=$(cat "$PID_FILE")
        echo "Bridge is running (PID $PID)."
        echo "Log: $LOG_FILE"
        echo ""
        echo "--- Last 10 log lines ---"
        tail -10 "$LOG_FILE" 2>/dev/null || echo "(no log yet)"
    else
        echo "Bridge is NOT running."
        if [ -f "$LOG_FILE" ]; then
            echo ""
            echo "--- Last 10 log lines ---"
            tail -10 "$LOG_FILE"
        fi
    fi
}

# ── Dispatch ──────────────────────────────────────────────────────────────────
case "$ACTION" in
    start)
        start_bridge
        ;;
    stop)
        stop_bridge
        ;;
    restart)
        stop_bridge
        sleep 1
        start_bridge
        ;;
    status)
        status_bridge
        ;;
    *)
        echo "Usage: bash start.sh [start|stop|restart|status]"
        exit 1
        ;;
esac
