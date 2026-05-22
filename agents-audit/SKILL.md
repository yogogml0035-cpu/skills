---
name: agents-audit
description: 运行中文化、高自动化、多角色 GitHub 代码库审查、修复、验证和合并流程：全仓逐文件审查 bug、安全、可靠性、架构和依赖风险；自动修复依赖升级、传递依赖 override、弃用配置清理和可验证兼容性问题；用 Chrome DevTools MCP 探路浏览器流程、console、network 和截图，用 Playwright spec 固化稳定流程并作为唯一可重复 e2e 门禁；创建中文 Issue、仓库外 worktree 修复、本地全量验证、Playwright 截图验收、中文 PR，并在分支保护、仓库规则或用户要求需要远程 CI 时等待结果返回后再合并。Use when the user asks for $agents-audit, agents-audit, multi-agent codebase audit, audit-and-fix, Chinese GitHub Issue/PR remediation, aggressive dependency/config automation, Chrome DevTools MCP browser exploration, Playwright e2e screenshot evidence, auto-merge after local verification and required remote CI results, or security/reliability/dependency review that may need CI/CD waiting.
---

# Agents Audit

执行一次端到端、中文化、高自动化的代码库审查、修复、GitHub Issue/PR 提交和默认合并流程。依赖升级、传递依赖 override、弃用配置清理和可验证兼容性问题默认自动修复；流程以本地验证和 Playwright 为主门禁，浏览器验证采用“Chrome DevTools MCP 探路、Playwright 固化、失败后 trace 优先再 DevTools 深挖”的分层方法；若分支保护、仓库规则、合并返回信息或用户要求需要远程 CI，则必须等待远程检查结果返回、记录结果并按结果继续；成功合并后必须删除本流程创建的远端 head branch 并清理对应本地 worktree，失败或未合并时保留分支并在报告中说明原因；不启用 GitHub auto-merge 无人值守等待模式。

## Core Rules

- 使用中文撰写所有面向人的 Issue、PR、报告、证据摘要、状态说明和聊天汇报；代码标识符、命令、分支名、标签名和原始错误输出保持原样。
- 在开始执行前形成一次初始确认包；若用户当前请求已明确授权自动创建 Issue、推送分支、创建 PR 和默认合并，则把该授权写入确认包并继续。
- 远端 CI/CD 等待规则：本地验证和 Playwright 仍是合并前必需门禁；若分支保护、仓库规则、合并返回信息或用户要求需要远程 CI，必须用 `gh pr checks --watch`、`gh pr checks --json ...`、`gh run watch <run-id>` 或 `gh run view <run-id> --log-failed` 等只读/等待命令等待结果返回，并把原始输出和中文摘要写入账本。禁止修改 workflow、取消/重跑远端 run、改写仓库自动化设置或手动关闭 Issue。
- 远程 CI 失败处理规则：远程 CI 失败、取消、超时或缺失时，读取可访问的失败摘要/日志，判断是否由本 PR 引入；若由当前修复引入，继续修复、重跑本地验证并等待新的远程 CI 结果；若是既有失败、外部服务失败或权限不足，记录证据并进入 `DECLARE_UNRESOLVED`，不得包装为成功。
- 默认合并规则：本地验证通过、PR diff 聚焦、目标分支正确且无明显 reviewer 请求修改，并且必要的远程 CI 已返回通过时，使用带 `--delete-branch` 的普通 `gh pr merge` 尝试合并；若普通合并因为必需 checks pending/failing 阻止，先等待结果并按结果处理，不得用 admin bypass 跳过必需 CI。合并成功后必须确认本流程创建的远端 head branch 已删除；若仍存在，立即补删并记录，只有远端分支删除确认后才可清理对应本地 worktree。未合并、合并失败、远程 CI 未通过或 PR 仍打开时，不得自动删除分支，必须在报告里说明保留原因。只有阻塞与必需 CI 无关，且全量验证通过、diff 聚焦、无真实生产数据修改时，才允许受控使用 `gh pr merge --admin`。禁止使用 `gh pr merge --auto` 等无人值守等待模式。
- PR 创建本身可能触发仓库已配置的 GitHub App、保护规则或外部扫描；如果用户要求完全避免仓库侧自动化，停止在本地提交或补丁报告阶段，不要推送分支或创建 PR。
- GitHub 与 git 远端操作只允许用于认证、创建/查看 Issue、推送分支、创建/查看 PR、按需等待/查看本 PR 的远程 CI 结果、普通合并本次 PR、在合并成功后删除本流程创建的 head branch、查看关联 Issue 状态；禁止关闭 Issue 或改写远端自动化设置。
- 默认审查整个仓库，并逐个阅读范围内文件；排除生成物、依赖目录、构建产物、覆盖率输出和本次审查账本。无法完整审查时不得声明完整成功。
- 依赖和配置风险默认自动修复：只使用本地审计命令、manifest、lockfile 和公开 registry/release notes/changelog 证据；禁止调用 GitHub Dependabot 或 GitHub security alerts API。Low/Medium 且证据充分的不可利用本地发现可记录为接受风险，High/Critical 必须修复或保留 Issue。
- 验证规则：能识别全量验证命令时必须本地全量通过才合并；没有全量命令时退回目标验证、构建或 smoke 验证，并证明既有失败与本修复无关。
- 浏览器探索规则：对存在网页端或浏览器可访问产品表面的仓库，开发和排障阶段优先用 Chrome DevTools MCP 打开本地页面探路，检查登录/关键流程、console、network、截图和性能线索；探索证据保存到 `audit_run/browser-exploration/issue-<issue-number>/`，只能帮助定位和设计断言，不能作为通过门禁。
- Playwright 门禁规则：确认流程稳定后，必须用 Playwright spec 固化断言，例如登录成功后的跳转、角色按钮可见、接口返回后的 UI 状态变化、关键错误不可见；优先提交到仓库既有 e2e 套件，缺少 e2e 基建时才在审计目录下放临时 Playwright 脚本并记录测试缺口。每个可修复批次必须保存 PNG 截图、trace 或 report 到 `audit_run/e2e-playwright/issue-<issue-number>/`；缺失 Playwright 证据或 e2e 未跑通不得合并。项目客观无网页端时必须在证据中说明不适用，不得伪造截图验收。
- Playwright 失败排障规则：先查看 Playwright trace、report、截图和命令输出；仍不足时再用 Chrome DevTools MCP 看 live 页面、network、console 和 performance。修复后必须重新跑 Playwright，不能用 DevTools 一次性检查替代失败的 Playwright。
- 凭证和数据库验证规则：允许使用已有凭证和生产可写连接，但只允许创建带审计前缀的可回滚临时测试数据并立即清理；禁止真实用户数据修改、迁移、删除和批量更新。
- “需要人工决策”只用于法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境；其他失败归为技术阻塞或 `DECLARE_UNRESOLVED`。

## Roles

- **Orchestrator**：维护账本、保存 Packet、执行固定文件和 GitHub 步骤；按协议等待并记录必要远程 CI；在合并成功后确认 head branch 已删除并清理对应本地 worktree；不判断根因，不写业务代码，不关闭 Issue，不改写远端自动化设置。
- **Planner**：制定审查计划、合成发现、去重定级、分批、决定终态；不写代码。
- **Implementation Reviewer**：只读审查具体代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口。
- **Architecture Reviewer**：只读审查边界、耦合、契约、迁移、部署和极少数无法安全自动化的阻塞。
- **Dependency Reviewer**：只读审查本地依赖审计输出、manifest/lockfile 和修复路径；禁止读取 GitHub Dependabot alerts。
- **Fix Worker**：只在单个 Issue 的外部 worktree 内做最小可维护修复；可用 Chrome DevTools MCP 探索本地网页端行为，但必须把稳定验收固化为 Playwright。
- **Local Verification Reviewer**：只读验证本地测试、构建、静态检查、Playwright spec、网页端截图/trace 证据、必要远程 CI 返回结果、PR diff 元数据和普通合并结果；不把 DevTools 探索或远程 CI 当作本地验证替代品。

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
  browser-exploration/
  e2e-playwright/
  logs/
    packets/
    raw/
  issue-bodies/
  pr-bodies/
  final-report.md
```

在 `doc/confirmed-baseline.md` 记录审查范围、自动化授权、默认分支、停止条件、默认合并规则、合并后分支与 worktree 清理规则、DevTools MCP 探索边界、Playwright e2e 截图验收规则、远端 CI/CD 等待规则和账本路径。在 `doc/execution-state.md` 记录执行状态；不要把执行状态混入 `doc/plan.md`。

## Workflow

1. **启动检查**：读取仓库说明，运行 `gh auth status`、确认 GitHub remote、默认分支、本地状态和现有 worktree；若认证、remote 或本地状态阻碍安全执行，停止并报告。
2. **初始确认**：写入需求、基线、编排策略和计划；确认或记录用户已授权的自动化范围。
3. **独立审查**：按 Implementation、Architecture、Dependency 三条线逐文件审查并输出中文 Finding Packet。
4. **合成分批**：Planner 去重、定级、标注架构状态，将可修复项拆成一个 Issue 对一个 PR 的批次；依赖兼容、override、弃用配置清理默认进入修复，只有极少数不可安全自动化事项进入“需要决策”。
5. **创建 Issue**：按 Critical、High、Medium、Low 顺序创建中文 GitHub Issue，正文来自 `issue-bodies/`。
6. **隔离修复**：每个可修复 Issue 从最新默认分支创建仓库外 sibling worktree，在其中修复；网页端问题先用 Chrome DevTools MCP 探索流程与错误线索，再把稳定路径写成 Playwright spec。
7. **本地门禁、远程 CI 与合并**：运行本地验证和 Playwright 截图验收，记录 PR URL、本地验证结果、Playwright spec/trace/截图路径和 diff 范围；若分支保护、仓库规则、合并返回信息或用户要求需要远程 CI，等待远程 CI 结果返回并记录结果；本地门禁通过且必要远程 CI 通过后尝试带 `--delete-branch` 的普通合并。若分支保护阻止普通合并且阻塞与必需 CI 无关并满足受控条件，使用 `--admin` 合并；合并成功后必须确认本流程创建的远端 head branch 已删除，再清理对应本地 worktree；未合并分支不得自动删除，必须记录保留原因。
8. **报告终态**：生成中文 `final-report.md`，包含审查范围、发现、Issue/PR、本地验证、远程 CI 结果、DevTools 探索摘要、Playwright 截图验收、合并结果、证据索引和仍需决策事项。

## References

- `references/protocol.md`：角色边界、账本、Packet、远端 CI 等待、DevTools/Playwright 证据边界、路由和终态。
- `references/review-strategy.md`：全仓逐文件审查范围、三条审查线和 Finding Packet。
- `references/classification.md`：严重级别、架构状态、去重和 Issue 分批。
- `references/github-workflow.md`：`gh` 接口、Issue/PR 模板、外部 worktree、本地验证、按需等待远端 CI、Chrome DevTools MCP 探路、Playwright 固化验收和默认合并规则。
- `references/dependency-audit.md`：本地依赖审计、高自动化依赖修复、禁止 Dependabot API 和极少数决策边界。

## Terminal States

- `COMPLETE_AUDIT`：完整审查完成，所有可行动批次已修复、本地验证、Playwright e2e 截图验收和必要远程 CI 返回通过完成、PR 已创建并已合并，本流程创建的已合并 head branch 已删除且对应本地 worktree 已清理，没有待决策项。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，可安全自动处理的批次已合并或已记录技术阻塞；已合并批次的 head branch 已删除并完成本地 worktree 清理，仍存在极少数真正需要人工决策的 Issue 或事项。
- `DECLARE_UNRESOLVED`：存在认证、范围、本地验证、Playwright e2e 截图验收、必要远程 CI 失败/取消/超时/缺失、推送、PR 创建、普通合并、合并后 head branch 清理失败或其他本地状态阻塞；不得包装为成功。若分支因未合并或阻塞被保留，必须说明原因。
- `PROTOCOL_ERROR`：流程违反关键协议，例如未完整审查却声明完成、需要远程 CI 时未等待结果返回就合并或声明完成、把 DevTools 探索当作通过门禁、使用 `gh pr merge --auto`、用 admin bypass 跳过必需 CI、不满足条件时使用 `--admin`、成功合并后未删除本流程创建的 head branch、未合并分支被自动删除、关闭 Issue、在主 checkout 写修复、或绕过本地验证/Playwright e2e 截图验收。
