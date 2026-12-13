---
description: Check AutoMode CN service and configuration health
---

Run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/automode_cn.py" doctor
```

Then show the user the output. If the service is stopped, offer to run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/automode_cn.py" start
```
