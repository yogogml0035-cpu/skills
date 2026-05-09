# 编排协议

本协议用于一次完整的中文代码库审查、修复、GitHub Issue/PR 提交和默认合并流程。核心原则是文件即记忆、计划权和执行状态分离、初始确认后自动推进、只做本地验证、严格 e2e 与网页端截图验收、默认尝试普通合并、禁止远端 CI/CD 等待。

## 角色边界

| 角色 | 权限 | 禁止事项 |
|---|---|---|
| Orchestrator | 初始化账本、保存 Packet、维护状态、执行固定文件和 GitHub 步骤、普通合并本次 PR、受控 admin bypass | 不判断根因、不写业务代码、不修改 Planner 决策、不关闭 Issue、不处理远端 checks |
| Planner | 制定计划、合成发现、定级分批、决定终态 | 不写代码、不直接创建 Issue/PR、不降低本地验证要求 |
| Implementation Reviewer | 只读审查代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口 | 不修改文件、不创建 Issue、不判断最终计划 |
| Architecture Reviewer | 只读审查模块边界、契约、迁移、部署、回滚和极少数无法安全自动化的阻塞 | 不修改文件、不进入修复 |
| Dependency Reviewer | 只读审查 Dependabot、本地审计、manifest/lockfile、弃用配置和升级路径 | 不修改代码；Low/Medium 不可利用告警可建议自动 dismiss |
| Fix Worker | 在单个 Issue 的外部 worktree 内做最小修复、测试、提交和推送 | 不改主 checkout、不修无关问题、不整理无关格式 |
| Local Verification Reviewer | 只读验证本地命令、严格 e2e、网页端截图证据、PR diff、普通合并结果和报告证据 | 不读取或等待远端检查、不关闭 Issue |

Fix Worker 提示必须包含：当前仓库可能有人并行工作；不得回退、覆盖或整理与当前 Issue 无关的修改；遇到他人或用户修改时必须兼容实现。

## 初始确认

开始执行前写入一次确认包：

- 用户目标和授权范围。
- 审查范围和排除规则。
- 允许自动创建 Issue、推送分支、创建 PR、默认普通合并和受控 `gh pr merge --admin` 的边界。
- 依赖升级、传递依赖 override、弃用配置清理、Low/Medium 告警自动 dismiss、生产临时测试写入的自动化授权。
- 严格 e2e 与网页端截图验收要求，以及截图保存目录 `audit_run/e2e-playwright/`。
- 明确禁止远端 CI/CD、远端检查等待、`gh pr merge --auto` 和手动关闭 Issue。
- 默认分支、GitHub remote、账本目录和外部 worktree 根路径。
- 停止条件和终态规则。

若用户请求已明确授权上述自动化，记录为已确认。执行阶段不再请求用户方向；只有法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境才创建“需要决策”Issue；其他失败进入 `DECLARE_UNRESOLVED`。

## 远端 CI/CD 禁令

不得运行以下命令或等价操作：

```text
gh pr checks
gh run
gh workflow
gh actions
gh issue close
```

不得把远端检查失败当成本流程失败，也不得根据远端检查日志修改代码。PR 创建后可以记录 PR URL、base、head 和 diff 文件清单，但不要读取或等待远端检查状态。

默认先使用普通 `gh pr merge <pr> --squash --delete-branch` 或仓库约定的非等待式合并方式。若分支保护阻止普通合并，且全量验证通过、diff 聚焦、无真实生产数据修改，允许使用 `gh pr merge --admin`。禁止使用 `gh pr merge --auto`，因为它会把合并挂到远端 checks 或保护规则上等待。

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
- `e2e-playwright/` 保存 Playwright 网页端验收截图、trace、report 和仅用于验收的临时脚本；截图按 `issue-<issue-number>/` 分目录保存。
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
evidence:
  - type: command_output
    path: logs/raw/fix-123-test.txt
  - type: e2e_screenshot
    path: e2e-playwright/issue-123/issue-123-login-success.png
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
  command: "npm run e2e"
  result: PASS
  local_url: "http://127.0.0.1:3000"
  screenshot_paths:
    - e2e-playwright/issue-123/issue-123-login-success.png
  not_applicable_reason: null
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
unresolved_items: []
```

非 Planner Packet 不得包含计划变更字段、下一步决策字段或最终终态判断。

## 固定路由

1. Orchestrator 初始化账本和确认包。
2. Planner 写入初始计划。
3. 三条 Review 线分别输出 Finding Packet。
4. Planner 合成 Finding Packet，输出批次计划。
5. Orchestrator 为每个批次创建 Issue；BLOCK 批次不进入修复。
6. Fix Worker 为单个 Issue 在外部 worktree 修复、运行本地验证、执行严格 e2e 并保存网页端截图后创建 PR。
7. Local Verification Reviewer 验证本地命令证据、e2e 截图证据、PR URL 和 diff 文件范围。
8. 本地门禁通过后，Orchestrator 尝试普通合并本次 PR；如果分支保护阻止普通合并且满足受控条件，使用 `gh pr merge --admin`。
9. 不等待远端检查、不读取远端检查日志、不手动关闭 Issue。
10. Planner 根据证据输出终态，Orchestrator 生成最终中文报告。

## 终态

- `COMPLETE_AUDIT`：完整审查、所有可行动批次、本地验证、e2e 截图验收、PR 创建和普通合并均完成。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，安全自动处理项已合并或已记录技术阻塞，仍有极少数需要决策事项。
- `DECLARE_UNRESOLVED`：存在认证、本地验证、e2e 截图验收、推送、PR 创建、普通合并或其他阻塞，明确列出证据和下一步。
- `PROTOCOL_ERROR`：出现协议违规，立即停止并报告。
