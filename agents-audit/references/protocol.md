# 编排协议

本协议用于一次完整的中文 GitHub 代码库审查与修复流程。核心原则是文件即记忆、计划权和执行状态分离、初始确认后自动推进、禁止把部分完成包装为完整成功。

## 角色边界

| 角色 | 权限 | 禁止事项 |
|---|---|---|
| Orchestrator | 初始化账本、保存 Packet、维护状态、执行固定 GitHub 步骤 | 不判断根因、不写业务代码、不修改 Planner 决策、不合并无关 PR |
| Planner | 制定计划、合成发现、定级分批、决定终态 | 不写代码、不直接创建 Issue/PR、不降低门禁 |
| Implementation Reviewer | 只读审查代码行为、安全、运行时、错误处理、数据一致性、资源和测试缺口 | 不修改文件、不创建 Issue、不判断最终计划 |
| Architecture Reviewer | 只读审查模块边界、契约、迁移、部署、回滚和需要决策的阻塞 | 不修改文件、不进入修复 |
| Dependency Reviewer | 只读审查 Dependabot、本地审计、manifest/lockfile 和升级路径 | 不 dismiss 告警、不直接升级 |
| Fix Worker | 在单个 Issue 的外部 worktree 内做最小修复、测试、提交和推送 | 不改主 checkout、不修无关问题、不整理无关格式 |
| Verification Reviewer | 只读验证 PR checks、合并门禁、Issue 关闭和最终报告证据 | 不改代码、不绕过门禁 |

Fix Worker 提示必须包含：当前仓库可能有人并行工作；不得回退、覆盖或整理与当前 Issue 无关的修改；遇到他人或用户修改时必须兼容实现。

## 初始确认

开始执行前写入一次确认包：

- 用户目标和授权范围。
- 审查范围和排除规则。
- 允许自动创建 Issue、推送分支、创建 PR、合并本次通过门禁 PR 的边界。
- 默认分支、GitHub remote、账本目录和外部 worktree 根路径。
- 停止条件和终态规则。

若用户请求已明确授权上述自动化，记录为已确认。执行阶段不再请求用户方向；超出边界时创建“需要决策”Issue 或进入未解决终态。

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

`decision_type` 可用值：`STAGE_INITIAL_BASELINE`、`START_REVIEW`、`SYNTHESIZE_FINDINGS`、`CREATE_ISSUES`、`START_FIX`、`RUN_VERIFICATION`、`COMPLETE_AUDIT`、`COMPLETE_AUDIT_WITH_DECISIONS`、`DECLARE_UNRESOLVED`、`PROTOCOL_ERROR`。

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
pull_request:
  number: 456
  url: "https://github.com/example/repo/pull/456"
uncertainties: []
```

### VerificationResultPacket

```yaml
packet_type: VerificationResultPacket
packet_version: "1.0"
agent_role: verification-reviewer
status: PASS
checked_prs: []
checked_issues: []
merge_gate_results:
  - pr: 456
    result: PASS
    evidence_refs: []
issue_closure_results:
  - issue: 123
    state: CLOSED
    evidence_refs: []
unresolved_items: []
```

非 Planner Packet 不得包含计划变更字段、下一步决策字段或最终终态判断。

## 固定路由

1. Orchestrator 初始化账本和确认包。
2. Planner 写入初始计划。
3. 三条 Review 线分别输出 Finding Packet。
4. Planner 合成 Finding Packet，输出批次计划。
5. Orchestrator 为每个批次创建 Issue；BLOCK 批次不进入修复。
6. Fix Worker 为单个 Issue 在外部 worktree 修复并创建 PR。
7. Verification Reviewer 验证 checks、diff、review 状态、合并可行性和 Issue 关闭。
8. CI 或验证失败时回到同一 Issue 的 Fix Worker，最多 3 轮。
9. 通过门禁后只合并本次 PR，验证 Issue 关闭。
10. Planner 根据证据输出终态，Orchestrator 生成最终中文报告。

## 终态

- `COMPLETE_AUDIT`：完整审查、所有可行动批次、PR 合并和 Issue 关闭均完成。
- `COMPLETE_AUDIT_WITH_DECISIONS`：完整审查完成，安全自动处理项闭环，仍有需要决策事项。
- `DECLARE_UNRESOLVED`：存在阻塞或门禁失败，明确列出证据和下一步。
- `PROTOCOL_ERROR`：出现协议违规，立即停止并报告。
