# AutoMode CN 设计

日期：2026-12-13

## 意图

把当前本机的 AutoMode 分类器整理成一个可公开安装、可自愈、可卸载的 Claude Code 插件。用户只需提供 DeepSeek 官方 API Key；插件负责检测硬件、推荐并下载本地 Decision 模型、安装轻量推理运行时、配置路由器、注册自启动，并兼容 CC Switch 对 settings.json 的覆盖。

## 目标

- 一键完成本地模型下载、运行时安装、路由器配置和自启动注册。
- 提供 light 与 balanced 两档资源配置，默认根据内存、CPU 和 GPU 推荐。
- 本地 Decision 模型通过 llama.cpp 原生 `/v1/systemone` 接口工作。
- 本地模型超时、低置信度或不可用时，使用 DeepSeek 官方 API 兜底。
- 两级均失败时失败关闭，交回人工审批。
- 兼容 CC Switch：检测外部 Base URL 变化，更新上游并恢复路由器入口。
- 插件钩子由插件自身提供，不依赖会被 CC Switch 重写的 settings.json。
- 提供启动、停止、状态、自检和卸载命令。
- 模型与运行时固定 revision 和 SHA-256；API Key 使用 Windows DPAPI 加密保存。

## 非目标

- 不保证一个模型在所有命令、语言和硬件上都是绝对最优。
- 第一版不训练或微调模型。
- 不依赖 CC Switch；未安装 CC Switch 时使用用户现有 Anthropic Base URL。
- 不收集命令内容、API Key 或遥测数据。
- 不承诺覆盖用户手动禁用插件或删除安装目录的情况。

## 约束

- Windows 11 为首发平台；Python 3.11+，仅使用标准库。
- 首发提供 CPU 运行时，保证可用；GPU 层数默认受限，后续可扩展 Vulkan/CUDA。
- 默认端口：路由器 15722，本地模型 18080。
- 默认上游：检测到 CC Switch 时使用 `http://127.0.0.1:15721`，否则读取现有 `ANTHROPIC_BASE_URL`。
- 模型文件：light 使用 `ggml-org/Laya-GGUF` Q8_0；balanced 使用 `ggml-org/Kev-4B-GGUF` Q4_K_M。
- 所有下载必须校验 SHA-256，拒绝路径穿越和不完整文件。

## 三种落地情况

### 1. 一次安装后长期使用

安装器注册 HKCU Run 启动项，登录后自动启动常驻路由器。路由器轻量常驻，本地模型按需启动，空闲 3 分钟卸载。用户正常使用 Claude Code 时无需重复执行脚本。

### 2. 不希望常驻

用户可以不注册自启动，或执行 `stop`。之后运行 `start` 脚本即可恢复。插件命令和桌面启动脚本都调用同一个 CLI。

### 3. CC Switch 每次启动覆盖配置

CC Switch 改写 `settings.json` 时，守护器观察到外部 Base URL 变化：

1. 把新 URL 记录为路由器上游；
2. 恢复 `ANTHROPIC_BASE_URL` 为本地路由器；
3. 保留 CC Switch 写入的模型列表、模型映射和其他配置；
4.  AutoMode PreToolUse 钩子来自插件 `hooks/hooks.json`，不受 settings 重写影响。

这不能消除极短的启动竞态，但可将恢复窗口降到 500ms，并通过 `doctor` 明确报告状态。

## 架构

```mermaid
flowchart TD
    A[Claude Code AutoMode] --> B[Plugin PreToolUse Hook]
    B --> C[Local Router 15722]
    A -->|Classifier request| C
    C --> D[Local Decision Model 18080]
    D -->|有效结果| E[Guard Policy]
    D -->|超时或低置信度| F[DeepSeek API]
    F --> E
    E -->|allow| G[放行]
    E -->|block| H[拦截]
    C -->|Normal traffic| I[Current upstream]
    J[Config Watchdog] -->|覆盖自愈| K[settings.json]
```

## 决策策略

- 结构化输入只提取待执行工具和参数，不转发完整对话。
- 只有精确只读命令 `builtin pwd` / `builtin pwd -P` 且本地或云端置信度达到阈值时才直接 allow。
- `deny` 始终 block。
- `review`、无效 JSON、超时、HTTP 错误均进入兜底；兜底失败则 block。
- 正常聊天请求原样转发，不修改模型、流式参数或消息体。

## 模型档位

| 档位 | 模型 | 量化 | 文件体积 | CPU 线程 | 上下文 | GPU 层数 | 空闲卸载 |
|---|---|---|---:|---:|---:|---:|---:|
| light | Laya | Q8_0 | 449 MB | 2 | 2048 | 0 | 180 秒 |
| balanced | Kev 4B | Q4_K_M | 3.03 GB | 4 | 4096 | 0 | 180 秒 |

硬件推荐：内存低于 16GB 或逻辑处理器少于 6 个时推荐 light；否则推荐 balanced。用户可覆盖。GPU 检测仅用于报告，首版默认 CPU，避免驱动和显存兼容问题。

## 安全与隐私

- API Key 不明文写入仓库、日志或命令行参数；交互式隐藏输入，或通过 stdin 传入。
- Windows 使用 DPAPI 加密保存 Key。
- 模型仓库、revision、文件名、SHA-256 固定在 `models.json`。
- 下载使用临时文件，完成后原子重命名。
- ZIP 解压拒绝绝对路径和 `..` 路径。
- 所有 HTTP 服务只绑定 `127.0.0.1`。

## 文件结构

- `.claude-plugin/plugin.json`：插件清单。
- `.claude-plugin/marketplace.json`：仓库自身作为 marketplace。
- `hooks/hooks.json`：AutoMode PreToolUse 钩子。
- `commands/setup.md`、`status.md`、`uninstall.md`：插件命令。
- `scripts/automode_cn.py`：CLI 入口。
- `src/automode_cn/config.py`：配置、DPAPI、settings 合并与守护。
- `src/automode_cn/hardware.py`：硬件检测与档位推荐。
- `src/automode_cn/downloads.py`：固定哈希下载与安全解压。
- `src/automode_cn/policy.py`：Decision 结果解析与守卫策略。
- `src/automode_cn/service.py`：路由器、模型进程管理、上游转发。
- `src/automode_cn/cli.py`：setup/start/stop/status/doctor/uninstall。
- `tests/`：策略、配置守护、硬件推荐、下载校验测试。

## 验收

- 全新 Windows 用户执行 setup 后，无需手动编辑 settings.json。
- CC Switch 重启覆盖后，500ms 内路由器入口恢复，模型列表不变。
- 本地模型不可用时 DeepSeek 兜底；两者不可用时失败关闭。
- 卸载后移除自启动并恢复上游，不删除用户其他配置。
- 测试全部通过，README 提供安装、使用、卸载和故障排查说明。
