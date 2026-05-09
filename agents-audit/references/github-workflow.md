# GitHub 工作流

本流程只使用 GitHub 做 Issue、PR 和默认普通合并，不做远端检查等待、CI/CD 处理、部署或手动 Issue 关闭。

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
mkdir -p "$audit_run"/{doc,runs,e2e-playwright,logs/packets,logs/raw,issue-bodies,pr-bodies}
```

实际修复 worktree 放在仓库外兄弟目录：

```bash
worktree_dir="$(dirname "$repo_root")/${repo_name}-agents-audit-fix-${issue_number}"
```

只在 `audits/` 记录 worktree 路径、命令输出和证据，不把 worktree 建在 `audits/` 里。

## 禁止的远端 CI/CD 操作

不要运行：

```text
gh pr checks
gh run
gh workflow
gh actions
gh issue close
```

不要等待、解释或修复远端检查失败。不要读取远端检查日志。不要手动关闭 Issue。

默认先使用普通合并命令：

```bash
gh pr merge "$pr_number" --squash --delete-branch
```

禁止使用 `gh pr merge --auto`，因为它会等待远端 checks 或保护规则。若分支保护阻止普通合并，且全量验证通过、diff 聚焦、无真实生产数据修改，允许使用 `gh pr merge --admin`。

PR 创建本身可能触发仓库已配置的 GitHub App、保护规则或外部扫描。若用户要求完全避免仓库侧自动化，停在本地提交或补丁报告阶段，不推送分支、不创建 PR。

## Issue 创建

Issue 标题格式：

```text
修复(<范围>): <中文摘要>
```

真实 BLOCK 项使用：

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
- [ ] 仓库要求的本地验证通过
- [ ] 严格 e2e 测试通过，并覆盖受影响网页端路径或关键 smoke 路径
- [ ] 网页端验收截图已保存到当前审计目录的 `e2e-playwright/`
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

本地验证：

```bash
<目标测试或复现命令>
<必要的本地构建、类型检查或静态检查命令>
```

验证等级：

- 能从仓库说明、package scripts、pyproject、Makefile 或其他配置识别全量验证命令时，必须全量通过才允许合并。
- 找不到全量验证命令时，运行目标验证、构建或 smoke 验证；若有既有失败，必须证明与当前修复无关。
- 使用凭证或数据库验证时，只允许创建带审计前缀的可回滚临时测试数据并立即清理；禁止真实用户数据修改、迁移、删除和批量更新。

严格 e2e 和截图验收：

```bash
e2e_dir="$audit_run/e2e-playwright/issue-${issue_number}"
mkdir -p "$e2e_dir"
```

- 对存在网页端或浏览器可访问产品表面的仓库，必须启动本地网页端服务，并用 Playwright 在真实浏览器中访问本地 URL；不能只用单元测试、API 请求或无断言截图替代。
- 优先运行仓库已有 Playwright e2e 脚本，并把截图、trace、report 复制或配置输出到 `$e2e_dir`；已有 Cypress 或其他 e2e 可作为补充，但仍必须用 Playwright 完成网页端截图验收。若没有现成 Playwright e2e，使用当前审计目录下的临时 Playwright 脚本覆盖受影响路径和至少一个关键 smoke 路径，不把临时验收脚本加入业务提交。
- e2e 必须包含可验证断言：页面可达、关键 locator 可见、修复后的行为或失败模式被覆盖；监听并失败化相关 `pageerror`、关键 console error、关键请求 4xx/5xx。
- 每个可修复 Issue 至少保存修复相关页面状态的 PNG 截图到 `$e2e_dir`，命名包含 Issue 编号、页面或流程名和状态，例如 `issue-123-login-success.png`。
- 将本地服务日志、e2e 命令输出保存到 `logs/raw/`，将截图相对路径和中文说明写入 `doc/evidence-register.md`、PR 正文和最终报告。
- 若网页端无法启动、Playwright 无法运行、断言失败或截图缺失，视为本地验证失败；继续修复或进入 `DECLARE_UNRESOLVED`。若项目客观没有网页端，必须在 `doc/evidence-register.md` 记录不适用原因。

如果本地验证失败：

1. 判断失败是否由当前修复引入。
2. 如果是，继续在该 worktree 修复。
3. 如果是既有失败，记录中文说明，不在本 PR 顺手修复。
4. 不查看远端检查状态，不读取远端检查日志。

把本地验证原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`。

提交：

```bash
git add <changed-files>
git commit -m 'fix(<scope>): <中文摘要>

修复 #<issue-number> 中记录的问题，并补充相应本地验证。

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

## 本地验证

- [x] `<目标验证命令>` 通过
- [x] `<必要的更广本地验证>` 通过
- [x] `<严格 e2e 命令>` 通过
- [x] 网页端验收截图：`audits/agents-audit-YYYYMMDD-HHMM/e2e-playwright/issue-<issue-number>/...png`
- [x] 未引入无关格式或行为变更

Closes #<issue-number>

备注：本流程不等待远端检查；本地验证通过后会尝试普通合并。
```

PR 标题、正文和评论必须使用中文。保留 `Closes #<issue-number>`，以便普通合并后由 GitHub 关联关闭。

创建 PR 后记录元数据：

```bash
gh pr view "$pr_number" --json number,title,url,baseRefName,headRefName,state,isDraft
gh pr diff "$pr_number" --name-only
```

记录后不要等待远端检查，不要读取远端检查日志。通过本地门禁后默认尝试普通合并：

```bash
gh pr merge "$pr_number" --squash --delete-branch
```

合并前确认：

- 本地验证通过。
- 严格 e2e 测试通过，且网页端 PNG 截图已保存到当前 `audit_run/e2e-playwright/issue-<issue-number>/`。
- PR 目标分支是预期默认分支。
- PR diff 只包含该 Issue 的修复。
- PR 正文包含 `Closes #<issue-number>`。
- `gh pr view` 的元数据未显示 draft 或明显的 reviewer 请求修改。

如果合并失败，记录 `gh pr merge` 返回的错误摘要，不运行 `gh pr checks`、不读取远端日志、不进入远端检查修复循环。

如果合并失败原因是分支保护且本地全量验证通过、diff 聚焦、无真实生产数据修改，允许：

```bash
gh pr merge "$pr_number" --squash --delete-branch --admin
```

仍然不要运行 `gh pr checks` 或读取远端日志。合并成功后可以查看关联 Issue 状态：

```bash
gh issue view "$issue_number" --json state,url
```

不要手动关闭 Issue。

## 清理 Worktree

PR 合并或记录合并阻塞后清理 worktree：

```bash
cd "$repo_root"
git worktree remove "$worktree_dir"
```

只有确认工作已提交并推送且无需保留时，才可以移除脏 worktree，并必须记录原因。

## 最终报告

保存到 `final-report.md`：

```markdown
# Agents Audit 审查报告 — <date>

## 执行摘要

- 审查文件数：N
- 未审查文件数：N
- 发现总数：N（Critical: X，High: Y，Medium: Z，Low: W）
- 创建 GitHub Issue：N
- 创建 PR：N
- 本地验证通过批次：N
- e2e 截图验收通过批次：N
- 已合并 PR：N
- 合并阻塞 PR：N
- 极少数人工决策事项：N
- 终态：COMPLETE_AUDIT|COMPLETE_AUDIT_WITH_DECISIONS|DECLARE_UNRESOLVED|PROTOCOL_ERROR

## Issue 与 PR

| Issue | PR | 标题 | 严重级别 | 状态 |
|---|---|---|---|---|
| #101 | #201 | 修复路径穿越校验 | Critical | 本地验证通过，PR 已合并 |

## 证据索引

| 项目 | 路径 | 说明 |
|---|---|---|
| 审查发现 | `logs/packets/...` | 中文发现 Packet 与原始证据 |
| 本地验证 | `logs/raw/...` | 本地测试命令输出与中文摘要 |
| e2e 截图验收 | `e2e-playwright/...` | Playwright 浏览器验收截图、trace 或 report |
| 合并结果 | `doc/issue-registry.md` | PR 合并或阻塞状态 |

## 未处理事项

| 事项 | 原因 | 下一步 |
|---|---|---|
| <中文描述> | 需要架构决策 | 等待负责人确认 |
```
