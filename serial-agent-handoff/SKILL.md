---
name: serial-agent-handoff
description: 当已评审的 PRD、technical contract 或 implementation design 需要通过共享交接文件交由串行子 agent 执行，而不是走 Ralph 时使用。该 skill 会创建或更新任务交接记录，在执行前确认要应用的项目 harness，然后按串行方式运行 worker agents，并由主 agent 完成评审、验证和交接更新。
---

# 串行 Agent 交接

当用户希望用基于文件交接的方式，受控地让子 agent 串行开发时，这个 skill 用来替代 Ralph 的执行步骤。

在需求澄清和规划已经完成后使用，通常位于以下步骤之后：

1. `grill-me` 或 `scenario-alignment`
2. 创建 PRD
3. `technical-contract-review`
4. `implementation-design-prd`

这个 skill 只负责实现编排。除非源文档彼此冲突，否则不要重新做产品发现。

## 核心模型

- 主 Codex 实例是控制器：它负责圈定工作范围、一次启动一个子 agent、审查改动、执行验证、更新交接文件，并决定是否继续。
- Worker 子 agent 默认串行执行。除非用户明确要求且写入范围彼此独立，否则不要并行运行编码 worker。
- 每个 worker 只负责 1-2 个清晰的功能块。
- 每个 worker 在编辑前都必须先读取当前交接文件，而且不得回滚其他人的改动。
- 交接文件是跨上下文压缩、worker 回合和未来会话的持久记忆。
- 不要在每个 worker 完成后自动提交。只有当用户要求，或者当前任务明确包含提交行为时，才提交。

## 模式

支持两种运行模式：

- `plan-only`：创建或刷新交接文件，然后停止。
- `run`：创建或刷新交接文件，按照交接文件启动子agent进行串行工作，开始工作前需要把所有子agent进程都kill，然后开始串行执行 workers。

如果用户说“使用子 agent 串行工作”“开始串行 agent”“按交接文件执行”之类的话，默认使用 `run`。
如果用户只是要求“制定计划”“生成交接文件”或“先整理任务”，默认使用 `plan-only`。

## 必需输入

在生成或执行计划之前，从用户请求和仓库中识别以下信息：

- 需求源文档：PRD、scenario alignment 文档，或用户直接提供的需求文本。
- 技术源文档：technical contract 和 implementation design（如果有）。
- 目标工作区域：front、back、android、deploy、docs，或混合区域。
- 来自用户和根级 `AGENTS.md` 的不可突破约束。

如果用户还没有指定要使用哪些 harness，在启动 workers 之前先做一次简短的 harness 确认。推荐最小可用集合：

- 始终包含：根级 `AGENTS.md`
- Front 工作：涉及 API / 鉴权 / 数据时，阅读 `front/.planning/codebase/ARCHITECTURE.md`、`STRUCTURE.md` 和 `INTEGRATIONS.md`
- Back 工作：涉及数据库变更时，阅读 `back/.planning/codebase/ARCHITECTURE.md`、`STRUCTURE.md` 和 `DB_MIGRATIONS.md`
- Android 工作：`android/README.md`，以及存在的话，Android 本地指导文件
- Deploy 工作：`deploy_something/README.md`

如果用户已经表示接受你的推荐，直接按推荐的 harness 集合继续。


## 交接文件

在此次任务的tasks/<requirement-slug>下创建交接文件，通常使用：

```text
tasks/<requirement-slug>/<feature-name>开发任务交接记录.md
```

创建新记录时，使用 `references/handoff-template.md` 作为基础模板。内容要保持与当前功能直接相关。

交接文件必须包含：

- 工作模式，以及 controller/worker 的职责
- 源文档
- 需要阅读的 harness
- 不可突破约束
- 已知基线和目标路径
- 推荐的串行 worker 顺序
- 每个 worker 的目标、可写范围、禁止范围和验收检查
- 必需的完成汇报格式
- 执行日志：日期、worker 名称、变更文件、复用/新增 API、验证结果、残余风险和给下一位 worker 的备注
- 在执行过程中学到、且确实具有通用价值的可复用代码库模式

## Worker Prompt 规则

启动 worker 时，提供以下信息：

- 它所负责的精确功能阶段
- 交接文件路径
- 它必须阅读的源文档
- 它必须阅读的 harness
- 允许写入的范围和禁止修改的路径
- 预期执行的验证命令
- 要求它更新或提供交接执行日志所需内容

每个 worker prompt 都必须包含：

```text
You are not alone in this codebase. Do not revert edits made by others. Work with existing changes. Keep the patch scoped to your assigned files and responsibilities.
```

优先一次只运行一个 worker。等待当前 worker 完成，先在本地审查其改动、运行验证、更新交接文件，然后再启动下一个 worker。

## 验证

主控制器在继续之前，必须先验证每个 worker 的结果。

默认验证包括：

- 检查变更文件。
- 运行项目相关的 typecheck / build / test 命令。
- 对 UI 变更，在可用且有意义时，使用浏览器 / 设备 / 截图进行验证。
- 对后端变更，按风险核查路由、schema、幂等性、鉴权以及必要测试。
- 对 deploy 变更，使用仓库内的部署脚本，并在项目策略要求时保留备份。

可选的 validator agent：

- 对高风险流程使用 validator agent：鉴权、支付、数据迁移、部署、跨项目集成、文件上传/下载，或任何用户指定的关键路径。
- Validator agents 只做验证，不负责编码修复。

## 进度与模式

保留 Ralph 积累可复用经验的好习惯，但不要把新的执行内容写进 `scripts/ralph/progress.txt`。

如果某些可复用经验对后续 workers 有帮助，就把它们写入交接文件的 `Codebase Patterns` 小节。若这些经验稳定且广泛适用，则在用户同意后，或作为文档任务的一部分，更新相应的 `.planning/codebase/` 文档。

## 停止条件

遇到以下情况时，停止并询问用户：

- 源文档之间存在会影响产品行为的冲突。
- 某个 worker 需要修改禁止路径，或修改现有 API 契约。
- 必需的外部服务、设备、凭证或资源不可用，而且不存在安全的替代方案。
- 验证因同一原因反复失败，下一步动作将带有明显猜测性质。

除此之外，沿着串行计划持续推进，直到用户要求的阶段全部完成。
