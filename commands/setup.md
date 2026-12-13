---
description: Download a local Decision model and configure AutoMode CN
---

Run the interactive installer in the user's terminal:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/automode_cn.py" setup
```

The installer detects RAM/CPU, recommends `light` or `balanced`, asks for a DeepSeek API key without echoing it, downloads pinned SHA-256 verified assets, configures Claude Code, and registers login startup.

To choose a profile explicitly:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/automode_cn.py" setup --profile balanced
```

Use `--no-autostart` if the user does not want the router to start at login. Do not ask the user to paste their API key into chat.
