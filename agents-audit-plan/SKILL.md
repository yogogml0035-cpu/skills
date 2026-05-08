---
name: agents-audit-plan
description: 运行中文化、多智能体 GitHub 代码库审查：通过 Planner、Orchestrator、Review、Fix、Verify、Lessons 角色分离，发现可行动 bug、安全漏洞、可靠性问题和架构阻塞；创建中文 GitHub Issue；在隔离 worktree 修复；创建中文 PR；等待检查、合并通过 PR 并验证 Issue 自动关闭。Use when the user asks for agents-audit-plan, multi-agent codebase audit, comprehensive bug review with follow-through, audit-and-fix, security/reliability/code-quality health checks, or issue-to-PR remediation from audit findings.
---

# Agents-audit-plan

执行一次端到端、多智能体、全中文交互的代码库审查与修复流程：

1. 建立审查运行目录、状态文件、用户确认基线和编排策略。
2. 由 Planner 生成审查计划，Orchestrator 只负责机械落盘、调度和记录。
3. 并行或顺序运行 Implementation Review、Architecture Review、Dependency Review。
4. 综合确认发现，按严重级别与修复形状分批创建中文 GitHub Issue。
5. 对每个可行动 Issue 创建隔离 worktree，修复、验证、提交、推送并创建中文 PR。
6. 等待 CI，修复失败，合并通过的本次 PR，验证关联 Issue 自动关闭。
7. 生成中文最终报告、证据索引和经验沉淀。

除代码标识符、命令、分支名、原始错误输出、GitHub 关闭关键字 `Closes #<issue>` 等必须保持原样的内容外，所有给用户、维护者或审查者阅读的 Issue、PR、报告、证据说明、状态更新和总结都必须使用中文。

## 启动检查

从仓库根目录开始：

1. 阅读仓库说明：`AGENTS.md`、`CONTRIBUTING.md`、测试文档、CI 文档和安全说明。
2. 确认 GitHub CLI：
   ```bash
   gh auth status
   ```
3. 确认远端和默认分支：
   ```bash
   git remote -v
   remote=origin
   default_branch=$(git remote show "$remote" | sed -n '/HEAD branch/s/.*: //p')
   ```
   如果 GitHub 远端不是 `origin`，使用真实远端名。
4. 检查本地状态：
   ```bash
   git status --short --branch
   git worktree list
   ```
5. 不覆盖、不混入无关本地修改。若本地状态阻碍安全创建 worktree、验证或更新分支，停止并询问用户。

## 阶段 0：编排初始化

阅读 `references/orchestration-protocol.md`。

创建一次审查运行目录，例如：

```text
audits/agents-audit-plan-YYYYMMDD-HHMM/
├── doc/
│   ├── requirements.md
│   ├── confirmed-baseline.md
│   ├── orchestration-policy.md
│   ├── plan.md
│   ├── execution-state.md
│   ├── lesson-candidates.md
│   └── lessons-learned.md
├── runs/
├── logs/
└── final-report.md
```

把用户原始目标、仓库范围、允许自动执行的操作、默认分支、停止条件写入 `doc/requirements.md`。Planner 必须生成初始计划、冻结基线和编排策略草稿；用户确认后才进入审查执行。若用户已在本轮明确授权“自动完成审查、提 Issue、修复、提 PR、合并”，仍需记录该授权到 `confirmed-baseline.md` 和 `orchestration-policy.md`。

## 阶段 1：多智能体审查

阅读 `references/review-strategy.md` 和 `references/dependency-audit.md`。

运行三个相互隔离的审查角色：

- **Implementation Review**：安全、运行时错误、错误处理、数据一致性、资源泄漏、类型/契约、性能和关键测试缺口。
- **Architecture Review**：边界、耦合、状态机/API/存储契约、迁移部署风险、需要人类决策的架构阻塞。
- **Dependency Review**：Dependabot、包管理器审计、锁文件、可修复版本、替换或 override 策略。

有可用子智能体时并行运行；不可用时由当前 Codex 顺序扮演各角色，但必须分别保存结果包，直到综合阶段前不得混合判断。

每个审查角色必须：

- 阅读范围内每个文件，不抽样。
- 只记录有文件/行号证据、明确风险和可验证修复方式的问题。
- 输出中文 `AuditFindingPacket`，并把命令输出等原始证据保存到运行目录。
- 不创建 Issue，不修改代码，不判断最终计划。

## 阶段 2：综合与 Issue 计划

阅读 `references/classification.md`。

Planner 综合各审查结果：

1. 按根因、修复形状和影响面去重。
2. 标注严重级别：Critical、High、Medium、Low。
3. 标注架构状态：CLEAR、WATCH、BLOCK。
4. 把可行动发现分批；每批对应一个 GitHub Issue 和一个 PR。
5. BLOCK 项只创建或报告“需要决策”的中文 Issue，不进入自动修复。

除非出现停止条件，已确认基线内的非 BLOCK 批次应自动继续进入 Issue 创建和修复循环。

## 阶段 3：创建中文 GitHub Issue

阅读 `references/issue-workflow.md`。

按 Critical、High、Medium、Low 顺序创建 Issue。所有标题、正文、验收标准、证据说明和评论使用中文。记录 Issue 编号、URL、严重级别、架构状态和对应批次。

## 阶段 4：修复、PR、合并与关闭验证

阅读 `references/worktree-fix.md` 和 `references/verification.md`。

对每个已创建的可修复 Issue：

1. 从最新默认分支创建隔离 worktree 和分支。
2. 在 worktree 内复核 Issue 与相关代码。
3. 实现最小可维护修复，添加或更新测试。
4. 先跑目标验证，再按影响面跑更广检查。
5. 提交并推送分支。
6. 创建中文 PR；PR 正文必须包含 `Closes #<issue-number>`。
7. 等待 CI。失败时查看日志、修复、重新推送，最多 3 轮。
8. 仅当所有合并门禁通过时，合并本次流程创建的 PR。
9. 验证关联 Issue 是否自动关闭。
10. 清理 worktree，更新默认分支，再处理下一个 Issue。

## 合并门禁

只合并本次流程创建的 PR，且必须同时满足：

- 必需检查通过；仅环境依赖型跳过项可明确记录为可接受。
- PR 目标分支是预期默认分支。
- diff 只包含该 Issue 的修复。
- PR 正文包含 `Closes #<issue-number>` 或仓库要求的等价关闭关键字。
- 没有 reviewer 请求修改。
- 分支可干净合并。

## 路由

| 任务 | 读取 |
| --- | --- |
| 多智能体角色、用户参与、Packet、状态机 | `references/orchestration-protocol.md` |
| 审查范围、三条审查线、发现格式 | `references/review-strategy.md` |
| 严重级别、架构状态、去重、分批 | `references/classification.md` |
| 中文 GitHub Issue 模板和创建规则 | `references/issue-workflow.md` |
| 隔离 worktree 修复和中文 PR 流程 | `references/worktree-fix.md` |
| CI、合并门禁、Issue 关闭、中文最终报告 | `references/verification.md` |
| 依赖漏洞审查与修复 | `references/dependency-audit.md` |

## 停止条件

停止并请求用户方向：

- `gh auth status` 失败，或无法识别 GitHub 远端。
- 本地修改可能被覆盖或混入修复分支。
- 发现需要产品、法律、凭据、生产数据、破坏性数据操作或架构决策。
- Planner 判断基线、范围或编排策略需要变更。
- 验证失败原因无法归因到当前 Issue。
- 必需检查经过 3 轮聚焦修复后仍失败。
- 合并门禁不通过。

## 最小自检

- 是否审查了范围内每个文件，而不是抽样？
- 各审查角色是否在综合前保持隔离？
- 是否所有对人展示内容都为中文？
- 是否每个 Issue 都有文件/行号证据、严重级别、架构状态和验收标准？
- 是否每个可行动 Issue 对应一个聚焦 PR？
- 是否每个 PR 正文包含 `Closes #<issue-number>`？
- 是否在合并前等待检查通过并应用合并门禁？
- 是否验证每个已合并 PR 自动关闭关联 Issue？
- 是否清理 worktree，并生成中文最终报告、证据索引和未处理事项？
