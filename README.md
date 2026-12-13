# AutoMode CN

一个面向 Claude Code AutoMode 的本地优先安全分类器插件。

用户只需提供 DeepSeek 官方 API Key。插件会：

1. 检测内存、CPU 和 GPU；
2. 推荐 `light` 或 `balanced` 本地 Decision 模型；
3. 下载固定版本、固定 SHA-256 的 llama.cpp 运行时和 GGUF 模型；
4. 配置本地路由器、AutoMode 钩子和登录自启动；
5. 在本地模型超时或判断不足时调用 DeepSeek 兜底；
6. 自动修复 CC Switch 对 Claude Code 配置的覆盖。

> 首发平台：Windows 11。需要 Python 3.11 或更高版本。

> 如果 15722 端口已有旧分类器在运行，请先运行旧版的恢复脚本或停止旧路由器，再执行安装。安装器不会抢占未知服务。

## 安装

在 Claude Code 中添加 marketplace：

```text
/plugin marketplace add xiangyupaiso/automode-cn
```

安装插件：

```text
/plugin install automode-cn@automode-cn
```

运行交互式安装：

```text
/automode-cn:setup
```

安装器会隐藏输入 DeepSeek API Key，不会把 Key 显示在终端或写入聊天。

也可以手动运行：

```powershell
python scripts/automode_cn.py setup
```

明确选择配置档位：

```powershell
python scripts/automode_cn.py setup --profile balanced
```

不希望登录后自动启动：

```powershell
python scripts/automode_cn.py setup --no-autostart
```

## 配置档位

| 档位 | 模型 | 量化 | 下载体积 | CPU 线程 | 上下文 | 适用场景 |
|---|---|---|---:|---:|---:|---|
| `light` | Laya | Q8_0 | 449 MB | 2 | 2048 | 8–16GB 内存、办公电脑 |
| `balanced` | Kev 4B | Q4_K_M | 3.03 GB | 4 | 4096 | 16GB 以上内存、较多核心 |

默认推荐规则：

- 内存小于 16GB，或逻辑处理器少于 6 个：`light`
- 否则：`balanced`

首发版本统一使用 CPU 运行时，避免驱动、CUDA 和显存兼容问题。模型空闲 180 秒后自动卸载，下一次调用时按需启动。

## 工作方式

```mermaid
flowchart TD
    A[Claude Code AutoMode] --> B[Plugin PreToolUse Hook]
    A -->|Classifier request| C[Local Router 15722]
    B --> C
    C --> D[Local Decision Model 18080]
    D -->|有效结果| E[Guard Policy]
    D -->|超时或低置信度| F[DeepSeek API]
    F --> E
    E -->|allow| G[放行]
    E -->|block| H[拦截]
    C -->|Normal traffic| I[Current upstream]
```

正常聊天请求原样转发到当前上游，不修改模型、消息体或流式参数。

安全判断遵循保守策略：

- 明确危险：拦截；
- 精确只读命令 `builtin pwd` / `builtin pwd -P`，且置信度足够：放行；
- 模糊、低置信度、无效响应：进入 DeepSeek 兜底；
- 本地和云端都失败：失败关闭，交回人工审批。

## 永久使用、手动启动与 CC Switch

### 一次安装后长期使用

安装器默认注册 HKCU Run 启动项。登录 Windows 后，轻量路由器自动启动；本地模型按需加载。

### 手动启动

如果使用 `--no-autostart`，或执行了停止命令，可以随时运行：

```powershell
python scripts/automode_cn.py start
```

查看状态：

```powershell
python scripts/automode_cn.py status
```

运行自检：

```powershell
python scripts/automode_cn.py doctor
```

### CC Switch 覆盖配置

CC Switch 启动或切换供应商时可能重写 `~/.claude/settings.json`。AutoMode CN 每 500ms 检查一次：

1. 把新出现的外部 `ANTHROPIC_BASE_URL` 记录为上游；
2. 恢复本地路由器入口；
3. 保留 CC Switch 写入的模型列表、模型映射和其他配置；
4. PreToolUse 钩子由插件自身提供，不依赖 settings.json。

这不能完全消除毫秒级启动竞态，但 `doctor` 会明确报告当前是否已被路由器接管。

## 卸载

先运行插件命令：

```text
/automode-cn:uninstall
```

或手动执行：

```powershell
python scripts/automode_cn.py uninstall
```

然后移除插件：

```text
/plugin uninstall automode-cn@automode-cn
```

默认保留已下载模型。需要连模型一起删除时：

```powershell
python scripts/automode_cn.py uninstall --purge
```

## 目录结构

```text
.claude-plugin/       插件与 marketplace 清单
commands/             setup / status / uninstall 命令
hooks/                AutoMode PreToolUse 钩子
scripts/              CLI 与钩子入口
src/automode_cn/      配置、下载、策略、路由器和生命周期管理
tests/                单元测试
models.json           固定模型与运行时版本、SHA-256
docs/superpowers/     设计与实施计划
```

## 安全说明

- API Key 使用 Windows DPAPI 加密保存；
- 下载文件必须匹配固定 SHA-256；
- ZIP 解压拒绝路径穿越；
- 服务只绑定 `127.0.0.1`；
- 不收集遥测，不上传命令内容；
- 本地模型和 DeepSeek 都不是绝对正确，保守失败关闭是第一原则。

详见 [SECURITY.md](SECURITY.md)。

## 开发

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

测试只使用 Python 标准库。

## 模型来源

- [Laya GGUF](https://huggingface.co/ggml-org/Laya-GGUF)
- [Kev 4B GGUF](https://huggingface.co/ggml-org/Kev-4B-GGUF)
- [llama.cpp Decision Models](https://huggingface.co/blog/ggml-org/decision-models-in-llamacpp)

模型仓库均声明 Apache 2.0。具体版本和哈希见 `models.json`。
