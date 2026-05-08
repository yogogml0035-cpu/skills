---
name: agents-audit
description: 运行中文化、多角色 GitHub 代码库审查与修复流程：全仓逐文件审查 bug、安全、可靠性、架构和依赖风险；初始确认一次后自动创建中文 Issue、在仓库外 sibling worktree 修复、创建中文 PR、等待 CI、合并本次通过门禁的 PR、验证 Issue 关闭并生成最终报告。Use when the user asks for $agents-audit, agents-audit, multi-agent codebase audit, audit-and-fix, Chinese GitHub Issue/PR remediation, or security/reliability/dependency review with automated PR follow-through.
---

# Agents Audit

执行一次端到端、中文化的 GitHub 代码库审查、修复、PR、合并和报告流程。只在初始确认边界后推进；执行阶段不再请求用户输入，遇到需要人工判断或门禁失败时创建“需要决策”Issue 或在最终报告声明未解决。

## Core Rules

- 使用中文撰写所有面向人的 Issue、PR、报告、证据摘要、状态说明和聊天汇报；代码标识符、命令、分支名、标签名、原始错误输出和 GitHub 关闭关键字保持原样。
- 在开始执行前形成一次初始确认包；若用户当前请求已明确授权自动创建 Issue、推送分支、创建 PR、合并通过门禁的本次 PR，则把该授权写入确认包并继续。
- 执行阶段不再打断用户询问方向；超出授权、需要产品/安全/架构/法律/凭据决策、无法安全修复或合并门禁失败时，记录证据并进入对应终态。
- GitHub 操作必须通过 `gh`：认证、Issue、PR、CI、merge 和 Issue 关闭验证都要求 `gh auth status` 成功。
- 默认审查整个仓库，并逐个阅读范围内文件；排除生成物、依赖目录、构建产物、覆盖率输出和本次审查账本。无法完整审查时不得声明完整成功。
- 只合并本次流程创建、通过 required checks、无 reviewer 请求修改、diff 聚焦、目标分支正确且可干净合并的 PR。
- 不自动 dismiss 依赖告警；无法安全修复的依赖风险创建“需要决策”中文 Issue 并进入最终报告。

## Roles

- **Orchestrator**：维护账本、保存 Packet、执行固定 GitHub 和文件步骤；不判断根因，不写业务代码，不降低门禁。
- **Planner**：制定审查计划、合成发现、去重定级、分批、决定终态；不写代码。
- **Implementation Reviewer**：只读审查具体代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口。
- **Architecture Reviewer**：只读审查边界、耦合、契约、迁移、部署和需要人工决策的阻塞。
- **Dependency Reviewer**：只读审查 Dependabot、本地审计、manifest/lockfile 和修复路径。
- **Fix Worker**：只在单个 Issue 的外部 worktree 内做最小可维护修复。
- **Verification Reviewer**：只读验证本地检查、PR checks、合并门禁和 Issue 关闭。

若环境支持多角色并行且已获授权，可以并行运行独立审查角色；否则由当前代理顺序扮演角色，但必须保持 Packet、证据和决策边界隔离。

## Ledger

从主 checkout 固定运行目录；进入 worktree 后继续写入同一个绝对路径。账本写在仓库内，实际 Git worktree 写在仓库外兄弟目录，避免嵌套 worktree 污染主 checkout。

```text
audits/agents-audit-YYYYMMDD-HHMM/
  doc/
    requirements.md
    confirmed-baseline.md
    orchestration-policy.md
    plan.md
    execution-state.md
    evidence-register.md
    issue-registry.md
  runs/
  logs/
    packets/
    raw/
  issue-bodies/
  pr-bodies/
  final-report.md
```

在 `doc/confirmed-baseline.md` 记录审查范围、自动化授权、默认分支、停止条件、合并门禁和账本路径。在 `doc/execution-state.md` 记录执行状态；不要把执行状态混入 `doc/plan.md`。

## Workflow

1. **启动检查**：读取仓库说明，运行 `gh auth status`、确认 GitHub remote、默认分支、本地状态和现有 worktree；若认证、remote 或本地状态阻碍安全执行，停止并报告。
2. **初始确认**：写入需求、基线、编排策略和计划；确认或记录用户已授权的自动化范围。
3. **独立审查**：按 Implementation、Architecture、Dependency 三条线逐文件审查并输出中文 Finding Packet。
4. **合成分批**：Planner 去重、定级、标注架构状态，将可修复项拆成一个 Issue 对一个 PR 的批次；BLOCK 项只创建或报告“需要决策”Issue。
5. **创建 Issue**：按 Critical、High、Medium、Low 顺序创建中文 GitHub Issue，正文来自 `issue-bodies/`。
6. **隔离修复**：每个可修复 Issue 从最新默认分支创建仓库外 sibling worktree，在其中修复、测试、提交、推送并创建中文 PR。
7. **验证合并**：等待 CI，失败时最多 3 轮聚焦修复；门禁全部通过后合并本次 PR，并验证关联 Issue 自动关闭。
8. **报告终态**：生成中文 `final-report.md`，包含审查范围、发现、Issue/PR、合并、关闭验证、证据索引和仍需决策事项。

## References

- `references/protocol.md`：角色边界、账本、Packet、路由和终态。
- `references/review-strategy.md`：全仓逐文件审查范围、三条审查线和 Finding Packet。
- `references/classification.md`：严重级别、架构状态、去重和 Issue 分批。
- `references/github-workflow.md`：`gh` 接口、Issue/PR 模板、外部 worktree、CI、合并、Issue 关闭和最终报告。
- `references/dependency-audit.md`：Dependabot、本地审计、依赖修复策略和需要决策处理。

## Terminal States

- `COMPLETE_AUDIT`：完整审查完成，所有可行动批次已修复、PR 已通过门禁并合并，关联 Issue 已关闭，没有待决策项。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，可安全自动处理的批次已闭环，仍存在需要人工决策的 Issue 或事项。
- `DECLARE_UNRESOLVED`：存在认证、范围、验证、CI、合并门禁或本地状态阻塞；不得包装为成功。
- `PROTOCOL_ERROR`：流程违反关键协议，例如未完整审查却声明完成、合并无关 PR、在主 checkout 写修复、或绕过门禁。
