#!/usr/bin/env python3
"""Claude Code PreToolUse hook; only denies, never grants permission."""
import json
import sys
import urllib.request

try:
    payload = json.load(sys.stdin.buffer)
    if (payload.get("hook_event_name") != "PreToolUse"
            or payload.get("permission_mode") != "auto"
            or payload.get("tool_name") not in {"Bash", "PowerShell"}):
        raise SystemExit(0)
    args = payload.get("tool_input") or {}
    command = args.get("command")
    if not isinstance(command, str) or not 0 < len(command) <= 1200:
        raise SystemExit(0)
    state = {"kind": "pre_tool_use", "tool": payload["tool_name"], "command": command,
             "context": "User authorization and workspace scope are unverified."}
    request = urllib.request.Request("http://127.0.0.1:15722/__hook",
                                     data=json.dumps(state).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=12) as response:
        result = json.loads(response.read().decode("utf-8"))
    if result.get("decision") == "block":
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "AutoMode CN denied this shell command."}}))
except Exception:
    # A missing router must not break every shell call; request-level routing
    # still fails closed when the router is active.
    pass
