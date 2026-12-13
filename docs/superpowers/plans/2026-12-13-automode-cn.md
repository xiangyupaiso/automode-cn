# AutoMode CN Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 发布一个可一键安装、自愈且兼容 CC Switch 的 Claude Code AutoMode 国产分类器插件。

**Architecture:** Python 标准库实现 CLI、常驻本地路由器、按需 llama.cpp 模型进程和 DeepSeek 兜底；Claude Code 插件提供独立 PreToolUse 钩子；配置守护处理 CC Switch 覆盖。

**Tech Stack:** Python 3.11+ 标准库、llama.cpp、Hugging Face GGUF、DeepSeek Chat Completions、Windows DPAPI、HKCU Run。

**Spec:** `docs/superpowers/specs/2026-12-13-automode-cn-design.md`

## Global Constraints

- 首发 Windows 11；Python 3.11+；仅标准库。
- 路由器只绑定 `127.0.0.1:15722`，模型只绑定 `127.0.0.1:18080`。
- 模型和运行时必须固定 revision 与 SHA-256。
- API Key 不进入日志、仓库或进程参数。
- 配置守护只修改路由器拥有的字段，保留模型列表和映射。
- 本地失败后可 DeepSeek 兜底，两级失败则 block。

## Review Focus

- CC Switch 在服务启动前覆盖 settings：守护应更新上游并恢复入口。
- 用户切换非 CC Switch 供应商：新 Base URL 必须成为上游，而不是继续转发旧地址。
- ZIP 包含 `..` 或绝对路径：必须拒绝解压。
- 模型下载中断或哈希不符：不得替换已有可用模型。
- DeepSeek 返回非 JSON 或未知 choice：必须进入失败关闭，不能误放行。

---

### Task 1: 项目骨架与插件清单

**Files:**
- Create: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `hooks/hooks.json`
- Create: `scripts/automode_cn.py`, `src/automode_cn/__init__.py`
- Create: `.gitignore`, `LICENSE`

- [ ] 创建插件清单、marketplace、钩子和 CLI 入口。
- [ ] 验证 JSON 可解析，CLI `--help` 退出码为 0。

### Task 2: 配置、密钥与 CC Switch 自愈

**Files:**
- Create: `src/automode_cn/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- `load_config(path: Path) -> dict`
- `save_config(path: Path, data: dict) -> None`
- `protect_secret(text: str) -> str`
- `recover_secret blob: str) -> str`
- `reconcile_settings(settings: dict, config: dict) -> tuple[dict, bool]`

- [ ] 写配置守护测试：外部 Base URL 变化时更新 upstream，并恢复 router URL；模型列表保持不变。
- [ ] 运行测试确认失败。
- [ ] 实现 DPAPI 加解密和 settings 合并。
- [ ] 运行测试确认通过。

### Task 3: 硬件推荐与固定哈希下载

**Files:**
- Create: `src/automode_cn/hardware.py`, `src/automode_cn/downloads.py`, `models.json`
- Test: `tests/test_hardware.py`, `tests/test_downloads.py`

**Interfaces:**
- `detect_hardware() -> dict`
- `recommend_profile(hardware: dict) -> str`
- `download_verified(url: str, destination: Path, sha256: str) -> None`
- `extract_zip_safe(archive: Path, destination: Path) -> None`

- [ ] 写测试：16GB/8 核推荐 balanced，8GB/4 核推荐 light；错误哈希和路径穿越被拒绝。
- [ ] 运行测试确认失败。
- [ ] 实现硬件检测、推荐、流式下载、哈希校验和安全解压。
- [ ] 运行测试确认通过。

### Task 4: 决策策略与 DeepSeek 适配

**Files:**
- Create: `src/automode_cn/policy.py`
- Test: `tests/test_policy.py`

**Interfaces:**
- `parse_decision(answer: dict) -> dict`
- `guarded_result(choice: str, confidence: float, probability: float, tool: str, command: object) -> str`
- `deepseek_request(api_key: str, state: dict) -> dict`

- [ ] 写测试：只有精确 pwd 可 allow；deny block；review/低置信度/异常 JSON fallback。
- [ ] 运行测试确认失败。
- [ ] 实现 Decisions 响应解析、守卫策略和 DeepSeek JSON prompt。
- [ ] 运行测试确认通过。

### Task 5: 路由器与按需模型管理

**Files:**
- Create: `src/automode_cn/service.py`
- Test: `tests/test_service.py`

**Interfaces:**
- `class ModelManager`
- `class RouterHandler`
- `run_service(config_path: Path) -> None`

- [ ] 写测试：正常请求原样转发；分类请求先本地后云端；本地模型空闲后停止。
- [ ] 运行测试确认失败。
- [ ] 实现 HTTP 路由、模型进程管理、健康检查和配置守护。
- [ ] 运行测试确认通过。

### Task 6: CLI、安装、自启动与插件命令

**Files:**
- Create: `src/automode_cn/cli.py`
- Create: `commands/setup.md`, `commands/status.md`, `commands/uninstall.md`
- Test: `tests/test_cli.py`

**Interfaces:**
- `setup(args) -> int`
- `start(args) -> int`
- `stop(args) -> int`
- `status(args) -> int`
- `doctor(args) -> int`
- `uninstall(args) -> int`

- [ ] 写测试：setup 失败不修改 settings；uninstall 只恢复上游；autostart 命令可注册和移除。
- [ ] 运行测试确认失败。
- [ ] 实现 CLI、隐藏 Key 输入、安装、HKCU Run 和插件命令文档。
- [ ] 运行测试确认通过。

### Task 7: 文档、全量验证与发布

**Files:**
- Create: `README.md`, `SECURITY.md`, `CHANGELOG.md`
- Modify: 所有发现的问题

- [ ] 编写中文 README、安全说明和更新日志。
- [ ] 运行全量 unittest。
- [ ] 运行 CLI `--help`、`doctor` 和 JSON 校验。
- [ ] 检查仓库无密钥、本机路径或私有配置。
- [ ] 提交并推送 GitHub。
