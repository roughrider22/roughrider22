#!/usr/bin/env bash
# ==============================================================================
# Autonomous AI Agent Process Supervisor & Watchdog Daemon
# Provides liveliness supervision, crash detection, and exponential backoff recovery.
# ==============================================================================

set -euo pipefail

# Configuration Defaults
MAX_RETRIES=${MAX_RETRIES:-5}
BASE_BACKOFF_SEC=${BASE_BACKOFF_SEC:-2}
MAX_BACKOFF_SEC=${MAX_BACKOFF_SEC:-60}
LOG_FILE=${LOG_FILE:-"/tmp/agent-watchdog.log"}
PID_FILE=${PID_FILE:-"/tmp/agent-supervisor.pid"}

# Helper: Log formatted messages
log() {
    local level="$1"
    shift
    local msg="$*"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    echo "[$timestamp] [$level] $msg" | tee -a "$LOG_FILE"
}

# Signal Handler for Graceful Shutdown
CURRENT_CHILD_PID=""
cleanup() {
    log "INFO" "Supervisor received termination signal. Cleaning up child processes..."
    if [[ -n "$CURRENT_CHILD_PID" ]] && kill -0 "$CURRENT_CHILD_PID" 2>/dev/null; then
        log "INFO" "Terminating supervised agent PID $CURRENT_CHILD_PID..."
        kill -TERM "$CURRENT_CHILD_PID" 2>/dev/null || true
        wait "$CURRENT_CHILD_PID" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
    log "INFO" "Supervisor shutdown complete."
    exit 0
}

trap cleanup SIGINT SIGTERM

# Calculate exponential backoff
calculate_backoff() {
    local attempt=$1
    local backoff=$(( BASE_BACKOFF_SEC * (2 ** (attempt - 1)) ))
    if (( backoff > MAX_BACKOFF_SEC )); then
        echo "$MAX_BACKOFF_SEC"
    else
        echo "$backoff"
    fi
}

# Supervised Execution Loop
run_supervisor() {
    local cmd=("$@")
    if [[ ${#cmd[@]} -eq 0 ]]; then
        echo "Error: No command provided to supervise." >&2
        usage
        exit 1
    fi

    echo $$ > "$PID_FILE"
    log "INFO" "Starting Agent Watchdog supervisor (PID: $$). Supervised command: '${cmd[*]}'"
    log "INFO" "Max retries: $MAX_RETRIES | Base backoff: ${BASE_BACKOFF_SEC}s | Max backoff: ${MAX_BACKOFF_SEC}s"

    local attempt=0
    while [[ $attempt -lt $MAX_RETRIES ]]; do
        attempt=$((attempt + 1))
        log "INFO" "Spawning agent process (Attempt $attempt of $MAX_RETRIES)..."
        
        # Execute child in background so we can track and signal it
        "${cmd[@]}" &
        CURRENT_CHILD_PID=$!
        log "INFO" "Agent spawned with PID $CURRENT_CHILD_PID"

        # Wait for child process to terminate
        local exit_code=0
        if wait "$CURRENT_CHILD_PID"; then
            exit_code=0
        else
            exit_code=$?
        fi

        CURRENT_CHILD_PID=""

        if [[ $exit_code -eq 0 ]]; then
            log "INFO" "Agent completed successfully (exit code 0). No restart required."
            rm -f "$PID_FILE"
            exit 0
        fi

        log "WARN" "Agent crashed or exited abnormally with code $exit_code."

        if (( attempt >= MAX_RETRIES )); then
            log "ERROR" "Agent exceeded maximum retry limit ($MAX_RETRIES). Halting supervision."
            rm -f "$PID_FILE"
            exit 1
        fi

        local sleep_time
        sleep_time=$(calculate_backoff "$attempt")
        log "WARN" "Enforcing exponential backoff penalty. Sleeping for ${sleep_time}s before restart..."
        sleep "$sleep_time"
    done
}

status_supervisor() {
    if [[ -f "$PID_FILE" ]]; then
        local pid
        pid=$(cat "$PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            echo "Watchdog supervisor is RUNNING (PID: $pid)."
            exit 0
        fi
    fi
    echo "Watchdog supervisor is STOPPED."
    exit 3
}

usage() {
    cat <<EOF
Usage: $0 [command] [agent_command...]

Commands:
  run <cmd>...    Supervise and auto-recover the target agent command
  status          Check watchdog supervisor status
  help            Show this usage guide

Environment Variables:
  MAX_RETRIES          Maximum consecutive restarts (default: 5)
  BASE_BACKOFF_SEC     Initial backoff wait in seconds (default: 2)
  MAX_BACKOFF_SEC      Maximum backoff ceiling in seconds (default: 60)
  LOG_FILE             Target path for supervisor log (default: /tmp/agent-watchdog.log)
EOF
}

# Main Dispatcher
case "${1:-}" in
    run)
        shift
        run_supervisor "$@"
        ;;
    status)
        status_supervisor
        ;;
    help|--help|-h)
        usage
        exit 0
        ;;
    *)
        usage
        exit 1
        ;;
esac
