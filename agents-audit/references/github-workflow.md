# GitHub 工作流

## 启动检查

必须从主 checkout 的仓库根目录开始：

```bash
gh auth status
git remote -v
remote=origin
default_branch=$(git remote show "$remote" | sed -n '/HEAD branch/s/.*: //p')
git status --short --branch
git worktree list
```

如果 GitHub remote 不是 `origin`，使用真实 remote 名称。`gh auth status` 失败、无法识别 GitHub remote、无法确定默认分支或本地修改会混入修复时，停止并报告。

初始化账本：

```bash
repo_root=$(git rev-parse --show-toplevel)
repo_name=$(basename "$repo_root")
audit_run="$repo_root/audits/agents-audit-$(date +%Y%m%d-%H%M)"
mkdir -p "$audit_run"/{doc,runs,logs/packets,logs/raw,issue-bodies,pr-bodies}
```

实际修复 worktree 放在仓库外兄弟目录：

```bash
worktree_dir="$(dirname "$repo_root")/${repo_name}-agents-audit-fix-${issue_number}"
```

只在 `audits/` 记录 worktree 路径、命令输出和证据，不把 worktree 建在 `audits/` 里。

## Issue 创建

Issue 标题格式：

```text
修复(<范围>): <中文摘要>
```

BLOCK 或无法安全修复项使用：

```text
需要决策(<范围>): <中文摘要>
```

Issue 正文保存到 `issue-bodies/`，再传给 `gh`：

```bash
issue_body="$audit_run/issue-bodies/B-001.md"
gh issue create \
  --title "修复(security): 校验上传路径避免越界写入" \
  --body-file "$issue_body" \
  --label "bug"
```

正文模板：

```markdown
## 问题

<1-2 句话说明哪里错了、为什么重要。>

## 证据

| 文件 | 行号 | 发现 |
|---|---:|---|
| `path/to/file.ts` | 42-55 | 缺少输入校验 |

## 严重级别

**High** — <中文理由。>

## 架构状态

**CLEAR** — <决策或权衡说明。>

## 建议修复

<具体修复方向。>

## 验收标准

- [ ] 受影响行为已修复
- [ ] 回归测试覆盖该失败模式
- [ ] 仓库要求的验证通过
- [ ] 没有无关行为或格式 churn

## 审查上下文

由 agents-audit 审查发现。关联审查证据位于 `<audit-run-path>`。
```

创建后把 Issue 编号、URL、严重级别、架构状态、批次和是否进入修复写入 `doc/issue-registry.md`。

## 外部 Worktree 修复

每个可修复 Issue 单独创建 worktree：

```bash
git fetch "$remote"
issue_number=123
slug="path-validation"
branch="fix/agents-audit-${slug}-${issue_number}"
worktree_dir="$(dirname "$repo_root")/${repo_name}-agents-audit-fix-${issue_number}"
git worktree add "$worktree_dir" -b "$branch" "$remote/$default_branch"
cd "$worktree_dir"
```

修复规则：

- 只修改当前 Issue 授权范围。
- 沿用仓库现有模式、helper、测试框架和命名。
- 安全、契约、运行时和数据一致性问题优先补回归测试。
- 不做顺手重构、无关格式化或无关依赖更新。
- 不在主 checkout 写业务代码。

验证：

```bash
<目标验证命令>
<共享路径变化后的更广验证命令>
```

把目标验证和更广验证的原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`。

提交：

```bash
git add <changed-files>
git commit -m 'fix(<scope>): <中文摘要>

修复 #<issue-number> 中记录的问题，并补充相应验证。

Closes #<issue-number>'
git push -u "$remote" "$branch"
```

## PR 创建

PR 正文保存到 `pr-bodies/`：

```bash
pr_body="$audit_run/pr-bodies/${issue_number}.md"
gh pr create \
  --title "修复(<范围>): <中文摘要>" \
  --body-file "$pr_body" \
  --base "$default_branch" \
  --head "$branch"
```

PR 正文模板：

```markdown
## 变更

<中文说明修复了什么、如何修复。>

## 影响文件

- `path/to/file`

## 验证

- [x] `<目标验证命令>` 通过
- [x] `<必要的更广验证>` 通过
- [x] 未引入无关格式或行为变更

Closes #<issue-number>
```

PR 标题、正文和评论必须使用中文。`Closes #<issue-number>` 必须保留英文关键字。

## CI 与合并门禁

等待 checks：

```bash
gh pr checks "$pr_number" --watch
gh pr view "$pr_number" --json baseRefName,headRefName,mergeStateStatus,reviewDecision,isDraft,body,url
gh pr diff "$pr_number" --name-only
```

CI 失败时读取日志、回到同一 worktree 修复并推送；每个 Issue 最多 3 轮聚焦修复。原始日志保存到 `logs/raw/`，中文摘要写入证据索引。

只在同时满足以下条件时合并：

- required checks 通过，或仅有明确可接受的环境依赖型跳过项并已中文记录。
- PR 目标分支是预期默认分支。
- PR diff 只包含该 Issue 的修复。
- PR 正文包含 `Closes #<issue-number>` 或仓库要求的精确关闭关键字。
- 没有 reviewer 请求修改。
- 分支可干净合并。
- PR 是本次流程创建的 PR。

合并并验证关闭：

```bash
gh pr merge "$pr_number" --squash --delete-branch
gh issue view "$issue_number" --json state,url
```

如果 Issue 未自动关闭，先检查 PR 正文和仓库自动化。不要直接手动关闭，除非已确认自动关闭条件无法触发并把原因写入报告。

清理 worktree：

```bash
cd "$repo_root"
git worktree remove "$worktree_dir"
```

只有确认工作已推送且无需保留时，才可以移除脏 worktree，并必须记录原因。

## 最终报告

保存到 `final-report.md`：

```markdown
# Agents Audit 审查报告 — <date>

## 执行摘要

- 审查文件数：N
- 未审查文件数：N
- 发现总数：N（Critical: X，High: Y，Medium: Z，Low: W）
- 创建 GitHub Issue：N
- 提交 PR：N
- CI 通过 PR：N
- 已合并 PR：N
- 自动关闭 Issue：N
- 仍需人工决策事项：N
- 终态：COMPLETE_AUDIT|COMPLETE_AUDIT_WITH_DECISIONS|DECLARE_UNRESOLVED|PROTOCOL_ERROR

## Issue 与 PR

| Issue | PR | 标题 | 严重级别 | 状态 |
|---|---|---|---|---|
| #101 | #201 | 修复路径穿越校验 | Critical | 已合并，Issue 已关闭 |

## 证据索引

| 项目 | 路径 | 说明 |
|---|---|---|
| 审查发现 | `logs/packets/...` | 中文发现 Packet 与原始证据 |
| 修复验证 | `logs/raw/...` | 测试命令输出与中文摘要 |

## 未处理事项

| 事项 | 原因 | 下一步 |
|---|---|---|
| <中文描述> | 需要架构决策 | 等待负责人确认 |
```
