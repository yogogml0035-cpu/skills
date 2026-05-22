# 编排协议

本协议用于一次完整的中文代码库审查、修复、GitHub Issue/PR 提交和默认合并流程。核心原则是文件即记忆、计划权和执行状态分离、初始确认后自动推进、本地验证和 Playwright spec 是合并前主门禁、Chrome DevTools MCP 只用于浏览器探路和失败深挖、需要远端 CI 时等待结果返回、默认尝试普通合并。

## 角色边界

| 角色 | 权限 | 禁止事项 |
|---|---|---|
| Orchestrator | 初始化账本、保存 Packet、维护状态、执行固定文件和 GitHub 步骤、按需等待并记录远端 CI、普通合并本次 PR、受控 admin bypass、在合并成功后删除本流程创建的 head branch 并清理对应本地 worktree | 不判断根因、不写业务代码、不修改 Planner 决策、不关闭 Issue、不改写远端自动化设置 |
| Planner | 制定计划、合成发现、定级分批、决定终态 | 不写代码、不直接创建 Issue/PR、不降低本地验证要求 |
| Implementation Reviewer | 只读审查代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口 | 不修改文件、不创建 Issue、不判断最终计划 |
| Architecture Reviewer | 只读审查模块边界、契约、迁移、部署、回滚和极少数无法安全自动化的阻塞 | 不修改文件、不进入修复 |
| Dependency Reviewer | 只读审查本地依赖审计输出、manifest/lockfile、弃用配置和升级路径 | 不修改代码；不读取 GitHub Dependabot alerts；Low/Medium 不可利用发现可建议记录为接受风险 |
| Fix Worker | 在单个 Issue 的外部 worktree 内做最小修复、测试、提交和推送；网页端问题可用 Chrome DevTools MCP 探索流程、console、network、截图和 performance 线索 | 不改主 checkout、不修无关问题、不整理无关格式、不把 DevTools 检查当作通过证明 |
| Local Verification Reviewer | 只读验证本地命令、Playwright spec、网页端截图/trace 证据、必要远端 CI 返回结果、PR diff、普通合并结果和报告证据 | 不关闭 Issue、不接受一次性 DevTools 探索或远端 CI 替代本地 Playwright |

Fix Worker 提示必须包含：当前仓库可能有人并行工作；不得回退、覆盖或整理与当前 Issue 无关的修改；遇到他人或用户修改时必须兼容实现。

## 初始确认

开始执行前写入一次确认包：

- 用户目标和授权范围。
- 审查范围和排除规则。
- 允许自动创建 Issue、推送分支、创建 PR、默认普通合并和受控 `gh pr merge --admin` 的边界，以及合并成功后删除本流程创建的 head branch 与本地 worktree 的规则。
- 依赖升级、传递依赖 override、弃用配置清理、Low/Medium 本地发现接受风险记录、禁止 GitHub Dependabot API、生产临时测试写入的自动化授权。
- Chrome DevTools MCP 探索边界、Playwright e2e 与网页端截图验收要求，以及探索目录 `audit_run/browser-exploration/` 和门禁目录 `audit_run/e2e-playwright/`。
- 明确远端 CI/CD 等待规则：何时需要等待、允许的只读/等待命令、失败后的修复或阻塞处理、禁止 `gh pr merge --auto` 和手动关闭 Issue。
- 明确分支保留规则：成功合并后必须删除本流程创建的 head branch 并清理对应本地 worktree；未合并、合并失败、PR 仍打开或分支删除失败时不得自动删除分支，必须在报告中记录保留原因。
- 默认分支、GitHub remote、账本目录和外部 worktree 根路径。
- 停止条件和终态规则。

若用户请求已明确授权上述自动化，记录为已确认。执行阶段不再请求用户方向；只有法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境才创建“需要决策”Issue；其他失败进入 `DECLARE_UNRESOLVED`。

## 远端 CI/CD 等待规则

本流程不把远端 CI 当作本地验证或 Playwright 的替代品。本地验证和 Playwright e2e 截图验收必须先通过；若出现以下任一情况，必须等待远端 CI 结果返回：

- 用户明确要求等待远端 CI。
- 仓库文档、分支保护或合并返回信息表明必需 checks 必须完成。
- 普通 `gh pr merge` 因 pending/failing required checks 被拒绝。
- 团队流程要求 PR 远端检查通过后才能合并。

允许的只读/等待命令：

```text
gh pr checks <pr-number> --watch
gh pr checks <pr-number> --json name,state,conclusion,startedAt,completedAt,link
gh run watch <run-id>
gh run view <run-id> --log-failed
```

远端 CI 原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`、PR 正文或最终报告。若远端 CI 失败、取消、超时或缺失，读取可访问的失败摘要或失败日志，判断是否由当前 PR 引入；若是，继续修复、重跑本地验证和 Playwright，并等待新的远端 CI 结果；若是既有失败、外部服务失败或权限不足，记录证据并进入 `DECLARE_UNRESOLVED`。

禁止的远端操作：

```text
gh workflow
gh actions
gh run rerun
gh run cancel
gh run delete
gh issue close
```

不要修改 workflow、仓库保护规则或远端自动化设置。默认先使用普通 `gh pr merge <pr> --squash --delete-branch` 或仓库约定的非等待式合并方式。若普通合并因必需远端 checks pending/failing 被拒绝，必须等待结果返回并按结果处理，不得用 `--admin` 跳过。若阻塞与必需 CI 无关，且全量验证通过、diff 聚焦、无真实生产数据修改，允许受控使用 `gh pr merge --admin`，并保持 `--delete-branch`。合并成功后必须确认本流程创建的 head branch 已删除；若仍存在，立即显式删除并再次验证。只有远端 head branch 删除确认后，才清理对应本地 worktree。若 PR 未合并、合并失败、仍为 open/draft 或分支删除失败，不得自动删除分支，必须记录保留原因并进入报告。禁止使用 `gh pr merge --auto`，因为它会把合并挂到无人值守等待模式。

PR 创建本身可能触发仓库已配置的 GitHub App、保护规则或外部扫描。若用户要求完全避免仓库侧自动化，流程必须停在本地提交或补丁报告阶段，不推送分支、不创建 PR。

## 账本

运行目录固定为：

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

规则：

- 从主 checkout 计算一次 `audit_run` 的绝对路径，并在所有 worktree 中继续使用。
- `doc/plan.md` 只记录 Planner 计划和批次；`doc/execution-state.md` 只记录执行状态、轮次和当前步骤。
- `logs/packets/` 保存所有结构化 Packet；`logs/raw/` 保存原始命令输出。
- `browser-exploration/` 保存 Chrome DevTools MCP 探路笔记、console/network 摘要和一次性截图；这些证据只用于定位，不参与通过门禁。
- `e2e-playwright/` 保存 Playwright spec、网页端验收截图、trace、report 和仅用于验收的临时脚本；截图按 `issue-<issue-number>/` 分目录保存，是浏览器验收的唯一可信门禁。
- `issue-bodies/` 和 `pr-bodies/` 保存传给 `gh` 的正文文件。
- 不把 `audits/` 下任何内容加入业务提交或 PR diff。

## Packet

### PlanDecisionPacket

```yaml
packet_type: PlanDecisionPacket
packet_version: "1.0"
created_at: "ISO-8601"
decision_type: CONTINUE
reason_summary:
  - "中文说明。"
baseline_impact: none
plan_version_change:
  from_version: plan-v001
  to_version: plan-v001
  change_type: none
next_action:
  target_role: implementation-reviewer
  action: start_review
  batch_id: null
  required_context_files:
    - doc/confirmed-baseline.md
    - doc/plan.md
terminal_state: null
```

`decision_type` 可用值：`STAGE_INITIAL_BASELINE`、`START_REVIEW`、`SYNTHESIZE_FINDINGS`、`CREATE_ISSUES`、`START_FIX`、`RUN_LOCAL_VERIFICATION`、`MERGE_PR`、`COMPLETE_AUDIT`、`COMPLETE_AUDIT_WITH_DECISIONS`、`DECLARE_UNRESOLVED`、`PROTOCOL_ERROR`。

### AuditFindingPacket

```yaml
packet_type: AuditFindingPacket
packet_version: "1.0"
agent_role: implementation-reviewer
created_at: "ISO-8601"
review_scope:
  files_reviewed: []
  files_not_reviewed: []
status: DONE
findings:
  - finding_id: F-001
    lane: Implementation
    architecture_status: CLEAR
    severity: High
    category: Security
    title: "中文标题"
    locations:
      - file: src/example.ts
        lines: "42-55"
    evidence: "中文证据说明。"
    risk: "中文风险说明。"
    suggested_fix: "中文修复方向。"
    acceptance_criteria:
      - "中文验收标准。"
evidence:
  - type: command_output
    path: logs/raw/review-implementation-001.txt
uncertainties: []
```

### FixResultPacket

```yaml
packet_type: FixResultPacket
packet_version: "1.0"
agent_role: fix-worker
issue_number: 123
branch: fix/agents-audit-example-123
worktree: ../repo-agents-audit-fix-123
status: DONE
modified_files: []
tests_run:
  - command: "npm test"
    result: PASS
browser_exploration:
  used: true
  tool: chrome-devtools-mcp
  result: DIAGNOSTIC_ONLY
  artifact_paths:
    - browser-exploration/issue-123/login-console-network.md
  gate_evidence: false
evidence:
  - type: command_output
    path: logs/raw/fix-123-test.txt
  - type: playwright_trace
    path: e2e-playwright/issue-123/trace.zip
  - type: e2e_screenshot
    path: e2e-playwright/issue-123/issue-123-login-success.png
remote_ci:
  required: true
  status: PASS
  commands:
    - "gh pr checks 456 --watch"
  artifact_paths:
    - logs/raw/ci-456-checks.txt
pull_request:
  number: 456
  url: "https://github.com/example/repo/pull/456"
uncertainties: []
```

### LocalVerificationPacket

```yaml
packet_type: LocalVerificationPacket
packet_version: "1.0"
agent_role: local-verification-reviewer
status: PASS
issue_number: 123
pull_request:
  number: 456
  url: "https://github.com/example/repo/pull/456"
local_checks:
  - command: "npm test"
    result: PASS
browser_e2e:
  required: true
  method: playwright
  command: "npm run e2e"
  result: PASS
  local_url: "http://127.0.0.1:3000"
  committed_spec_paths:
    - tests/e2e/login.spec.ts
  temporary_spec_paths: []
  trace_paths:
    - e2e-playwright/issue-123/trace.zip
  screenshot_paths:
    - e2e-playwright/issue-123/issue-123-login-success.png
  not_applicable_reason: null
devtools_mcp:
  used: true
  artifact_paths:
    - browser-exploration/issue-123/login-console-network.md
  gate_evidence: false
remote_ci:
  required: true
  status: PASS # PASS / FAIL / CANCELLED / TIMEOUT / NOT_REQUIRED / UNAVAILABLE
  commands:
    - "gh pr checks 456 --watch"
  artifact_paths:
    - logs/raw/ci-456-checks.txt
validation_level: full # full / target_fallback
diff_scope:
  files_changed: []
  result: FOCUSED
production_write:
  used: false
  temporary_data_prefix: null
  cleanup_result: null
merge_result:
  attempted: true
  status: MERGED
  detail: "中文说明。"
branch_cleanup:
  remote_head_deleted: true
  local_worktree_removed: true
  retained_reason: null
  artifact_paths:
    - logs/raw/branch-123-cleanup.txt
unresolved_items: []
```

非 Planner Packet 不得包含计划变更字段、下一步决策字段或最终终态判断。

## 固定路由

1. Orchestrator 初始化账本和确认包。
2. Planner 写入初始计划。
3. 三条 Review 线分别输出 Finding Packet。
4. Planner 合成 Finding Packet，输出批次计划。
5. Orchestrator 为每个批次创建 Issue；BLOCK 批次不进入修复。
6. Fix Worker 为单个 Issue 在外部 worktree 修复；网页端问题先用 DevTools MCP 探路，再把稳定断言写入或运行 Playwright spec，保存 trace/report/截图后创建 PR。
7. Local Verification Reviewer 验证本地命令证据、Playwright spec/trace/截图证据、PR URL 和 diff 文件范围；DevTools MCP 证据只能作为诊断附录。
8. 本地门禁通过后，若分支保护、仓库规则、合并返回信息或用户要求需要远端 CI，Orchestrator 等待远端 CI 结果返回并记录证据；失败时按当前 PR 引入、既有失败、外部失败或权限不足分类处理。
9. 本地门禁通过且必要远端 CI 通过后，Orchestrator 尝试带 `--delete-branch` 的普通合并本次 PR；如果分支保护阻止普通合并且阻塞与必需 CI 无关并满足受控条件，使用带 `--delete-branch` 的 `gh pr merge --admin`。
10. 若 PR 合并成功，Orchestrator 必须确认本流程创建的远端 head branch 已删除，再清理对应本地 worktree；若 PR 未合并或分支删除失败，保留分支并在 `doc/issue-registry.md` 与最终报告记录原因。
11. 不使用 `gh pr merge --auto`，不改写远端自动化设置，不手动关闭 Issue。
12. Planner 根据证据输出终态，Orchestrator 生成最终中文报告。

## 终态

- `COMPLETE_AUDIT`：完整审查、所有可行动批次、本地验证、Playwright e2e 截图验收、必要远端 CI 返回通过、PR 创建和普通合并均完成，且本流程创建的已合并 head branch 已删除、对应本地 worktree 已清理。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，安全自动处理项已合并或已记录技术阻塞；已合并批次的 head branch 已删除并完成本地 worktree 清理，仍有极少数需要决策事项。
- `DECLARE_UNRESOLVED`：存在认证、本地验证、Playwright e2e 截图验收、必要远端 CI 失败/取消/超时/缺失、推送、PR 创建、普通合并、合并后 head branch 清理失败或其他阻塞，明确列出证据和下一步；若分支被保留，必须说明原因。
- `PROTOCOL_ERROR`：出现协议违规，例如成功合并后未删除本流程创建的 head branch、未合并分支被自动删除，立即停止并报告。
