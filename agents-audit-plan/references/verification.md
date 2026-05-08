# 验证、合并与最终报告

## 推送后的 CI 验证

创建 PR 后等待 CI 触发：

```bash
gh pr checks <number>
```

### CI 状态处理

| 状态 | 动作 |
|---|---|
| 全部检查通过 | 应用合并门禁，合并，然后验证关联 Issue 关闭 |
| 检查失败 | 回到该 Issue worktree，诊断、修复、推送 |
| 检查仍在运行 | 等待约 2 分钟后重查 |
| 部分检查跳过 | 只有明确属于环境依赖型跳过时才可接受，并写入中文说明 |

### 重新修复循环

CI 失败后：

1. 读取失败日志：
   ```bash
   gh run list --branch fix/agents-audit-plan-<slug>-<N> --limit 1 --json databaseId --jq '.[0].databaseId'
   gh run view <run-id> --log-failed 2>/dev/null | tail -100
   ```
2. 回到 worktree：
   ```bash
   cd ../<repo>-agents-audit-plan-fix-<N>
   ```
3. 修复、局部验证、提交、推送。
4. 每个 Issue 最多 3 轮 CI 聚焦修复；仍失败则停止该 Issue 并写入中文报告。

原始 CI 日志可以保留英文输出，但必须另存中文摘要，说明失败命令、关键错误、判断和下一步。

## 合并与 Issue 关闭验证

只处理本次 agents-audit-plan 创建的 PR。合并前确认：

- 必需检查通过。
- PR 目标分支是预期默认分支。
- PR diff 只包含对应 Issue 的修复。
- PR 正文包含 `Closes #<issue-number>` 或仓库要求的关闭关键字。
- 没有 reviewer 请求修改。
- 分支可干净合并。

通过门禁后：

```bash
gh pr checks <pr-number> --watch
gh pr merge <pr-number> --squash --delete-branch
gh issue view <issue-number> --json state
```

如果 Issue 合并后仍未关闭，先检查 PR 正文和仓库自动化。不要直接手动关闭，除非已确认自动关闭条件无法触发并把原因写入报告。

## 最终中文报告

所有 Issue、PR、合并、关闭和未处理项完成后，生成中文报告：

```markdown
# Agents-audit-plan 审查报告 — <date>

## 执行摘要

- 审查文件数：N
- 发现总数：N（Critical: X，High: Y，Medium: Z，Low: W）
- 创建 GitHub Issue：N
- 提交 PR：N
- CI 通过 PR：N
- 已合并 PR：N
- 自动关闭 Issue：N
- 仍需人工决策事项：N

## Issue 与 PR

| Issue | PR | 标题 | 严重级别 | 状态 |
|---|---|---|---|---|
| #101 | #201 | 修复路径穿越校验 | Critical | 已合并，Issue 已关闭 |
| #102 | #202 | 修复错误处理缺口 | High | 已合并，Issue 已关闭 |
| #103 | — | 需要确认架构边界 | Medium | 仅创建 Issue，等待决策 |

## 证据索引

| 项目 | 路径 | 说明 |
|---|---|---|
| 审查发现 | `runs/review-implementation/...` | 中文发现 Packet 与原始证据 |
| 修复验证 | `runs/fixes/101/...` | 测试命令输出与中文摘要 |
| CI 验证 | `runs/verification/...` | PR 检查结果与中文摘要 |

## 未处理发现

| 发现 | 原因 | 下一步 |
|---|---|---|
| <中文描述> | 需要架构决策 | 等待负责人确认 |

## 建议

1. <基于本次模式总结的中文建议>
2. <流程或测试改进建议>
3. <未来审查需要关注的区域>
```

## 报告交付

1. 保存到运行目录，例如 `audits/agents-audit-plan-YYYYMMDD-HHMM/final-report.md`。
2. 在聊天里用中文概述关键指标、Issue 链接、PR 链接、合并状态和关闭状态。
3. 明确列出需要用户或维护者决策的事项。

## 完整性清单

声明审查完成前确认：

- [ ] 范围内文件都已审查，不是抽样。
- [ ] Critical 和 High 发现都有 GitHub Issue。
- [ ] 可行动 Issue 都已提交 PR，或记录了阻塞原因。
- [ ] 所有 PR 都有 CI 验证，通过或记录失败原因。
- [ ] 已合并 PR 都由本次 agents-audit-plan 创建并通过门禁。
- [ ] 已合并 PR 关闭了关联 Issue，或记录了例外。
- [ ] worktree 已清理。
- [ ] 最终中文报告与证据索引已生成。
- [ ] 需要人工判断的事项已用中文告知用户。
