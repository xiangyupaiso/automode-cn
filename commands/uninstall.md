---
description: Stop AutoMode CN and remove its startup integration
---

Confirm that the user wants to remove the service and autostart integration, then run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/automode_cn.py" uninstall
```

This preserves downloaded models unless `--purge` is explicitly requested. Finally remind the user to remove the plugin with `/plugin uninstall automode-cn@automode-cn`.
