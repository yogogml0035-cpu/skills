# Worktree 修复流程

## 为什么使用 worktree

每个 Issue 使用一个隔离 worktree：

- 不同修复互不干扰。
- 主 checkout 保持稳定。
- 每个 PR 只对应一个 Issue。
- 修复失败时只影响该 worktree。

## 命名约定

```text
Worktree 目录: ../<repo-name>-agents-audit-plan-fix-<issue-number>
分支名:        fix/agents-audit-plan-<slug>-<issue-number>
```

示例：Issue #101 是路径穿越问题：

- Worktree：`../cloudbase-agents-audit-plan-fix-101`
- 分支：`fix/agents-audit-plan-path-traversal-101`

## 修复前检查

```bash
git branch --show-current
git status
git remote -v
remote=origin
git remote show "$remote" | sed -n '/HEAD branch/s/.*: //p'
git fetch "$remote"
git worktree list
```

使用仓库真实 GitHub 远端和默认分支。不要假设 `origin/main`。

## 修复循环

### 1. 创建 worktree

```bash
remote=origin
default_branch=$(git remote show "$remote" | sed -n '/HEAD branch/s/.*: //p')
git worktree add ../<repo>-agents-audit-plan-fix-<N> -b fix/agents-audit-plan-<slug>-<N> "$remote/$default_branch"
cd ../<repo>-agents-audit-plan-fix-<N>
```

后续所有代码修改都在该 worktree 内完成。

### 2. 复现或确认问题

```bash
<仓库安装或准备命令>
<目标测试或复现命令>
```

安全问题可以用单元测试、集成测试或严谨代码路径 walkthrough 证明。把复现证据保存到运行目录，并附中文摘要。

### 3. 实现修复

规则：

- **最小修改**：只修复 Issue 描述的问题。
- **不混合关注点**：不做顺手重构、不改无关格式。
- **遵循现有模式**：沿用仓库风格、helper、测试框架和命名。
- **补测试**：安全、契约、运行时和数据一致性问题必须优先补回归测试。
- **尊重并行工作**：如果使用 Fix Worker，提示中必须写明它不是唯一正在工作的智能体，不得回退他人修改。

### 4. 本地验证

```bash
<目标验证命令>
<共享路径变更后的更广验证命令>
```

如果验证失败：

1. 判断失败是否由当前修复引入。
2. 如果是，继续在该 worktree 修复。
3. 如果是既有失败，记录中文说明，不在本 PR 修复。

### 5. 提交

提交信息摘要可以保留 conventional commit 前缀，但摘要使用中文：

```bash
git add <changed-files>
git commit -m 'fix(<scope>): <中文摘要>

修复 #<issue-number> 中记录的问题，并补充相应验证。

Closes #<issue-number>'
```

### 6. 推送并创建中文 PR

```bash
git push -u "$remote" fix/agents-audit-plan-<slug>-<N>

gh pr create \
  --title "修复(<范围>): <中文摘要>" \
  --body-file /tmp/agents-audit-plan-pr.md \
  --base "$default_branch"
```

PR 正文模板：

```markdown
## 变更

<中文说明修复了什么、如何修复。>

## 影响文件

- `path/to/file`

## 验证

- [x] <目标验证命令> 通过
- [x] <必要的更广验证> 通过
- [x] 未引入无关格式或行为变更

Closes #<issue-number>
```

PR 标题、正文和评论必须使用中文。`Closes #<issue-number>` 必须保留英文关键字，以触发 GitHub 自动关闭。

### 7. 等待、合并、验证关闭

使用 `verification.md` 的 CI 与合并门禁。

```bash
gh pr checks <pr-number> --watch
gh pr merge <pr-number> --squash --delete-branch
gh issue view <issue-number> --json state
```

只有合并门禁通过才能合并。合并后必须确认 Issue 已关闭。

### 8. 清理 worktree

```bash
cd <original-repo-dir>
git worktree remove ../<repo>-agents-audit-plan-fix-<N>
```

只有确认工作已推送且无需保留时，才可以强制移除脏 worktree：

```bash
git worktree remove --force ../<repo>-agents-audit-plan-fix-<N>
```

## 多 Issue 会话

1. 完成 Issue A 的完整流程后再开始 Issue B。
2. 每个 Issue 单独跟踪进度。
3. 如果两个 Issue 触及同一文件，先合并第一个并刷新默认分支，再创建第二个 worktree。

## 失败处理

| 情况 | 动作 |
|---|---|
| 构建在修复后失败 | 在 worktree 中诊断，不切回主 checkout 修改 |
| 测试失败且为既有问题 | 写入 PR 和最终报告，不在本 PR 顺手修复 |
| 测试失败且由当前变更引入 | 修复后再推送 |
| worktree 创建失败 | 检查 `git worktree list`，清理陈旧 worktree |
| 推送失败 | 检查远端权限、分支保护和认证 |
| PR 创建失败 | 确认分支已推送，检查 `gh auth status` |

## 安全边界

- 修复阶段不要在主 checkout 写业务代码。
- 不 force-push，除非用户明确要求。
- 不 amend 已推送提交。
- 推送前必须验证。
- 只合并本次 agents-audit-plan 创建且门禁通过的 PR。
- 每个合并 PR 必须验证关联 Issue 关闭。
- 每个 Issue 一个 worktree；不要例外。
