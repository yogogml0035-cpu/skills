# 多智能体代码审查编排协议

本协议把 PPT 多智能体流程中的核心思想迁移到代码审查：文件即记忆、计划权与执行状态分离、用户只确认目标与边界、结构化 Packet 控制流程、禁止把失败包装为成功。

## 角色与权限

| 角色 | 中文名 | 核心定位 | 是否有计划权 | 是否可改代码 |
|---|---|---|---:|---:|
| User | 用户 | 确认目标、边界、自动化授权和基线变更 | 否 | 否 |
| Orchestrator | 编排器 | 启动角色、保存 Packet、维护状态、执行 GitHub/文件机械步骤 | 否 | 仅白名单落盘 |
| Audit Planner | 审查计划智能体 | 唯一计划、分批、重规划和结束判断权威 | 是 | 否 |
| Implementation Reviewer | 实现审查智能体 | 只读代码，发现安全、运行时、错误处理和测试缺口 | 否 | 否 |
| Architecture Reviewer | 架构审查智能体 | 只读代码，发现边界、契约、迁移、部署和决策阻塞 | 否 | 否 |
| Dependency Reviewer | 依赖审查智能体 | 只读依赖与告警，分析漏洞和升级路径 | 否 | 否 |
| Fix Worker | 修复智能体 | 在单 Issue worktree 内实现最小修复 | 否 | 是 |
| Verification Reviewer | 验证智能体 | 只读验证 PR、CI、Issue 关闭和最终验收 | 否 | 否 |
| Lessons Curator | 经验沉淀智能体 | 根据证据整理可复用经验 | 否 | 否 |

Orchestrator 不生成计划、不修改计划、不判断失败根因、不写业务代码、不降低验收标准、不宣布项目完成。Planner 不写代码、不直接创建 Issue/PR、不绕过用户确认修改基线。

## 文件即记忆

所有影响后续判断的内容都必须落盘。推荐运行目录：

```text
audits/agents-audit-plan-YYYYMMDD-HHMM/
├── doc/
│   ├── requirements.md
│   ├── user-clarifications.md
│   ├── requirements-addendum.md
│   ├── confirmed-baseline.md
│   ├── orchestration-policy.md
│   ├── plan.md
│   ├── plan-changelog.md
│   ├── execution-state.md
│   ├── lesson-candidates.md
│   └── lessons-learned.md
├── doc/staging/
├── doc/plans/
├── runs/
│   ├── review-implementation/
│   ├── review-architecture/
│   ├── review-dependencies/
│   ├── synthesis/
│   ├── issues/
│   ├── fixes/
│   └── verification/
├── logs/orchestrator-log.md
└── final-report.md
```

执行状态只写入 `doc/execution-state.md`；计划只写入 `doc/plan.md` 和 `doc/plans/*`。不要把执行状态写进计划文件。

## 用户参与边界

用户必须确认：

- 初始审查计划。
- 初始 `confirmed-baseline.md`。
- 初始 `orchestration-policy.md`，尤其是是否允许自动创建 Issue、推送分支、创建 PR、合并通过的本次 PR。
- Planner 发起的 ASK_USER。
- 任何会改变范围、基线、自动化授权或合并策略的事项。

用户不参与：

- 普通审查执行。
- 普通 Fix/Test 修正循环。
- Planner 在基线内的分批、排序、重规划。
- Verification Reviewer 的事实验证。
- Planner 的 COMPLETE_AUDIT 或 DECLARE_UNRESOLVED 判断。

用户确认动作只有三种：`APPROVE`、`REJECT_WITH_REASON`、`REQUEST_REVISION`。Orchestrator 只原样记录用户反馈，不解释、不润色、不改写。

## Staging 与 Promotion

以下文件必须先写入 `doc/staging/`，等待用户确认后再提升到正式路径：

- 初始计划草稿。
- `confirmed-baseline` 草稿。
- `orchestration-policy` 草稿。
- 需求补充或范围变更草稿。
- 影响自动化授权、合并策略或验收标准的策略变更草稿。

Planner 通过 `exact_file_writes` 请求落盘，Orchestrator 只按白名单原样写入。禁止 Orchestrator 补全、改写或语义修正 Planner 内容。

## Packet 类型

### PlanDecisionPacket

Planner 的每次输出必须是结构化决策包：

```yaml
packet_type: PlanDecisionPacket
packet_version: "1.0"
planner_agent_id: "agent-id"
created_at: "ISO-8601"
project_id: "repo-name"
active_plan_version_before: "plan-v001"
decision_type: CONTINUE_CURRENT_PLAN # STAGE_INITIAL_PLAN / STAGE_BASELINE / STAGE_ORCHESTRATION_POLICY / CONTINUE_CURRENT_PLAN / PATCH_PLAN / ASK_USER / RUN_VERIFICATION / COMPLETE_AUDIT / DECLARE_UNRESOLVED / PROTOCOL_ERROR_ESCALATION
reason_summary:
  - "中文说明。"
baseline_reference:
  confirmed_baseline_path: doc/confirmed-baseline.md
  baseline_impact: none # none / possible / required
  unchanged_baseline_items:
    - "中文说明。"
plan_version_change:
  from_version: plan-v001
  to_version: plan-v002
  change_type: none
  affected_batch_ids: []
next_action:
  target_agent: implementation-reviewer # implementation-reviewer / architecture-reviewer / dependency-reviewer / fix-worker / verification-reviewer / lessons-curator / user / none
  action: start_review
  batch_id: null
  agent_lifecycle: create_new # create_new / resume_existing / none
  resume_agent_id: null
  task_payload:
    task_title: "中文任务标题"
    required_context_files:
      - doc/confirmed-baseline.md
      - doc/plan.md
    target_files: []
    output_requirements:
      - "必须输出中文 Packet。"
file_write_mode: NONE # STAGE_FOR_USER_CONFIRMATION / COMMIT_DIRECTLY / NONE
exact_file_writes: []
requires_user_confirmation: false
questions: []
```

### AuditFindingPacket

审查智能体只输出事实发现：

```yaml
packet_type: AuditFindingPacket
packet_version: "1.0"
agent_role: implementation-reviewer
agent_id: "agent-id"
created_at: "ISO-8601"
review_scope:
  files_reviewed: []
status: DONE # DONE / BLOCKED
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
    path: runs/review-implementation/evidence/001.txt
uncertainties: []
lessons_candidates: []
```

非 Planner Packet 禁止出现 `decision_type`、`replan_suggestion`、`plan_change_request`、`next_task_recommendation`、`root_cause_judgment` 字段。

### FixResultPacket

Fix Worker 完成单个 Issue 后输出：

```yaml
packet_type: FixResultPacket
packet_version: "1.0"
agent_role: fix-worker
issue_number: 123
branch: fix/agents-audit-plan-example-123
worktree: ../repo-agents-audit-plan-fix-123
status: DONE # DONE / BLOCKED
modified_files: []
tests_run:
  - command: "npm test"
    result: PASS
evidence:
  - type: command_output
    path: runs/fixes/123/evidence/001-test.txt
pull_request:
  number: 456
  url: "https://github.com/..."
uncertainties: []
lessons_candidates: []
```

### VerificationResultPacket

```yaml
packet_type: VerificationResultPacket
packet_version: "1.0"
agent_role: verification-reviewer
status: PASS # PASS / FAIL / BLOCKED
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

## 固定路由规则

- Planner `STAGE_*` 且需要用户确认：写入 staging，展示给用户，等待确认。
- 审查角色 `DONE`：保存 Packet，等所有审查线完成后交给 Planner 综合。
- 审查角色 `BLOCKED`：保存证据，交给 Planner。
- Planner `ASK_USER`：原样展示问题，记录用户原始回答，再交给 Planner。
- Planner 创建可行动批次：Orchestrator 按中文 Issue 模板创建 Issue。
- Issue 创建成功：为该 Issue 启动 Fix Worker。
- Fix Worker `DONE`：进入 Verification Reviewer。
- Fix Worker `BLOCKED`：交给 Planner。
- Verification `FAIL` 且重试次数未达上限：resume Fix Worker。
- Verification `FAIL` 达上限：交给 Planner。
- Verification `PASS`：合并门禁通过后合并 PR，验证 Issue 关闭。
- Planner `COMPLETE_AUDIT`：生成最终中文报告。
- Planner `DECLARE_UNRESOLVED`：生成中文未完成报告，不伪装为成功。

## 子智能体提示词约束

创建或恢复子智能体时，prompt 只传 Planner 的 `task_payload` 和必要路径，不重复大段协议。Fix Worker prompt 必须包含：

```text
你不是此代码库中唯一正在工作的智能体。不要回退、覆盖或整理与你当前 Issue 无关的修改；如果遇到他人或用户的修改，请在其基础上兼容实现。
```

Review、Verification、Lessons 角色必须明确“只读代码，不修改代码”。Fix Worker 必须明确“只修改当前 Issue 授权范围”。

## 禁止低质量通过

不允许以下终态：

- LOW_QUALITY_PASS
- FORCE_PASS
- ACCEPTED_WITH_KNOWN_BASELINE_VIOLATIONS

审查只能以 `COMPLETE_AUDIT`、`DECLARE_UNRESOLVED` 或 `PROTOCOL_ERROR` 结束。
