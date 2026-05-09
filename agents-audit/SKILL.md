---
name: agents-audit
description: 运行中文化、高自动化、多角色 GitHub 代码库审查与修复流程：全仓逐文件审查 bug、安全、可靠性、架构和依赖风险；自动修复依赖升级、传递依赖 override、弃用配置清理和可验证兼容性问题；创建中文 Issue、在仓库外 sibling worktree 修复、本地全量验证、严格 e2e 测试、网页端截图验收、创建中文 PR 并默认合并。Use when the user asks for $agents-audit, agents-audit, multi-agent codebase audit, audit-and-fix, Chinese GitHub Issue/PR remediation, aggressive dependency/config automation, Playwright e2e screenshot evidence, auto-merge after local verification, or security/reliability/dependency review without CI/CD waiting.
---

# Agents Audit

执行一次端到端、中文化、高自动化的代码库审查、修复、GitHub Issue/PR 提交和默认合并流程。依赖升级、传递依赖 override、弃用配置清理和可验证兼容性问题默认自动修复；流程只做本地验证，验证必须包含严格 e2e 和网页端截图验收，不等待远端检查，不修复远端检查失败，不启用 GitHub auto-merge 等待模式。

## Core Rules

- 使用中文撰写所有面向人的 Issue、PR、报告、证据摘要、状态说明和聊天汇报；代码标识符、命令、分支名、标签名和原始错误输出保持原样。
- 在开始执行前形成一次初始确认包；若用户当前请求已明确授权自动创建 Issue、推送分支、创建 PR 和默认合并，则把该授权写入确认包并继续。
- 远端 CI/CD 禁令：不要运行 `gh pr checks`、`gh run`、`gh workflow`、`gh actions`，不要等待或解释远端检查结果，不要因为远端检查失败进入修复循环。
- 默认合并规则：本地验证通过、PR diff 聚焦、目标分支正确且无明显 reviewer 请求修改时，使用普通 `gh pr merge` 尝试合并；若分支保护阻止普通合并，且全量验证通过、diff 聚焦、无真实生产数据修改，允许使用 `gh pr merge --admin`。禁止使用 `gh pr merge --auto` 等等待远端 checks 的模式。
- PR 创建本身可能触发仓库已配置的 GitHub App、保护规则或外部扫描；如果用户要求完全避免仓库侧自动化，停止在本地提交或补丁报告阶段，不要推送分支或创建 PR。
- GitHub 操作只允许用于认证、创建/查看 Issue、推送分支、创建/查看 PR、普通合并本次 PR、查看关联 Issue 状态；禁止关闭 Issue 或改写远端自动化设置。
- 默认审查整个仓库，并逐个阅读范围内文件；排除生成物、依赖目录、构建产物、覆盖率输出和本次审查账本。无法完整审查时不得声明完整成功。
- 依赖和配置风险默认自动修复：选择最小满足版本，允许联网查 registry、release notes 和 changelog；Low/Medium 且证据充分的不可利用告警可自动 dismiss，High/Critical 必须修复或保留 Issue。
- 验证规则：能识别全量验证命令时必须本地全量通过才合并；没有全量命令时退回目标验证、构建或 smoke 验证，并证明既有失败与本修复无关。
- E2E 截图验收规则：对存在网页端或浏览器可访问产品表面的仓库，每个可修复批次必须运行项目到本地网页端，执行严格 Playwright e2e（优先现有 e2e；缺失时用审计目录下的临时 Playwright 脚本覆盖受影响路径和关键 smoke 路径），并把 PNG 截图保存到当前 `audit_run/e2e-playwright/issue-<issue-number>/`；缺失截图或 e2e 未跑通不得合并。项目客观无网页端时必须在证据中说明不适用，不得伪造截图验收。
- 凭证和数据库验证规则：允许使用已有凭证和生产可写连接，但只允许创建带审计前缀的可回滚临时测试数据并立即清理；禁止真实用户数据修改、迁移、删除和批量更新。
- “需要人工决策”只用于法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境；其他失败归为技术阻塞或 `DECLARE_UNRESOLVED`。

## Roles

- **Orchestrator**：维护账本、保存 Packet、执行固定文件和 GitHub 步骤；不判断根因，不写业务代码，不关闭 Issue，不处理远端 checks。
- **Planner**：制定审查计划、合成发现、去重定级、分批、决定终态；不写代码。
- **Implementation Reviewer**：只读审查具体代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口。
- **Architecture Reviewer**：只读审查边界、耦合、契约、迁移、部署和极少数无法安全自动化的阻塞。
- **Dependency Reviewer**：只读审查 Dependabot、本地审计、manifest/lockfile 和修复路径。
- **Fix Worker**：只在单个 Issue 的外部 worktree 内做最小可维护修复。
- **Local Verification Reviewer**：只读验证本地测试、构建、静态检查、严格 Playwright e2e、网页端截图证据、PR diff 元数据和普通合并结果；不读取或等待远端检查。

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
  e2e-playwright/
  logs/
    packets/
    raw/
  issue-bodies/
  pr-bodies/
  final-report.md
```

在 `doc/confirmed-baseline.md` 记录审查范围、自动化授权、默认分支、停止条件、默认合并规则、严格 e2e 截图验收规则、禁止远端 CI/CD 规则和账本路径。在 `doc/execution-state.md` 记录执行状态；不要把执行状态混入 `doc/plan.md`。

## Workflow

1. **启动检查**：读取仓库说明，运行 `gh auth status`、确认 GitHub remote、默认分支、本地状态和现有 worktree；若认证、remote 或本地状态阻碍安全执行，停止并报告。
2. **初始确认**：写入需求、基线、编排策略和计划；确认或记录用户已授权的自动化范围。
3. **独立审查**：按 Implementation、Architecture、Dependency 三条线逐文件审查并输出中文 Finding Packet。
4. **合成分批**：Planner 去重、定级、标注架构状态，将可修复项拆成一个 Issue 对一个 PR 的批次；依赖兼容、override、弃用配置清理默认进入修复，只有极少数不可安全自动化事项进入“需要决策”。
5. **创建 Issue**：按 Critical、High、Medium、Low 顺序创建中文 GitHub Issue，正文来自 `issue-bodies/`。
6. **隔离修复**：每个可修复 Issue 从最新默认分支创建仓库外 sibling worktree，在其中修复、运行本地验证和严格 e2e 截图验收、提交、推送并创建中文 PR。
7. **本地门禁与合并**：记录 PR URL、本地验证结果、e2e 截图路径和 diff 范围；通过本地门禁后立即尝试普通合并。若分支保护阻止普通合并且满足受控条件，使用 `--admin` 合并；否则记录阻塞原因。
8. **报告终态**：生成中文 `final-report.md`，包含审查范围、发现、Issue/PR、本地验证、e2e 截图验收、合并结果、证据索引和仍需决策事项。

## References

- `references/protocol.md`：角色边界、账本、Packet、路由和终态。
- `references/review-strategy.md`：全仓逐文件审查范围、三条审查线和 Finding Packet。
- `references/classification.md`：严重级别、架构状态、去重和 Issue 分批。
- `references/github-workflow.md`：`gh` 接口、Issue/PR 模板、外部 worktree、本地验证、严格 e2e 截图验收和默认合并规则。
- `references/dependency-audit.md`：Dependabot、本地审计、高自动化依赖修复、告警 dismiss 和极少数决策边界。

## Terminal States

- `COMPLETE_AUDIT`：完整审查完成，所有可行动批次已修复、本地验证和 e2e 截图验收完成、PR 已创建并已合并，没有待决策项。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，可安全自动处理的批次已合并或已记录技术阻塞，仍存在极少数真正需要人工决策的 Issue 或事项。
- `DECLARE_UNRESOLVED`：存在认证、范围、本地验证、e2e 截图验收、推送、PR 创建、普通合并或本地状态阻塞；不得包装为成功。
- `PROTOCOL_ERROR`：流程违反关键协议，例如未完整审查却声明完成、读取/等待远端检查、使用 `gh pr merge --auto`、不满足条件时使用 `--admin`、关闭 Issue、在主 checkout 写修复、或绕过本地验证/e2e 截图验收。
