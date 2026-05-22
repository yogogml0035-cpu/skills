# GitHub 工作流

本流程使用 GitHub 做 Issue、PR、必要远端 CI 等待和默认普通合并，不做部署、远端自动化设置改写或手动 Issue 关闭。浏览器验证采用分层策略：Chrome DevTools MCP 用来开发探路和失败深挖，Playwright spec 用来固化稳定流程并作为本地与 CI 可重复证据；当分支保护、仓库规则、合并返回信息或用户要求需要远端 CI 时，必须等待结果返回再继续。成功合并后必须删除本流程创建的远端 head branch 并清理对应本地 worktree；未合并分支不得自动删除，必须在报告里说明为什么保留。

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
mkdir -p "$audit_run"/{doc,runs,browser-exploration,e2e-playwright,logs/packets,logs/raw,issue-bodies,pr-bodies}
```

实际修复 worktree 放在仓库外兄弟目录：

```bash
worktree_dir="$(dirname "$repo_root")/${repo_name}-agents-audit-fix-${issue_number}"
```

只在 `audits/` 记录 worktree 路径、命令输出和证据，不把 worktree 建在 `audits/` 里。

## 远端 CI/CD 等待规则

本地验证和 Playwright e2e 截图验收必须先通过。若用户明确要求、仓库文档/保护规则要求、普通合并提示 required checks pending/failing，或团队流程要求远端 CI 通过，必须等待远端 CI 结果返回。

允许的只读/等待命令：

```text
gh pr checks <pr-number> --watch
gh pr checks <pr-number> --json name,state,conclusion,startedAt,completedAt,link
gh run watch <run-id>
gh run view <run-id> --log-failed
```

原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`。远端 CI 失败、取消、超时或缺失时，读取可访问的失败摘要或失败日志，判断是否由当前 PR 引入；若是，继续修复、重跑本地验证和 Playwright，再等待新的远端 CI 结果；若是既有失败、外部服务失败或权限不足，记录证据并进入 `DECLARE_UNRESOLVED`。

禁止的远端操作：

```text
gh workflow
gh actions
gh run rerun
gh run cancel
gh run delete
gh issue close
```

不要修改 workflow、仓库保护规则或远端自动化设置。不要手动关闭 Issue。

默认先使用普通合并命令：

```bash
gh pr merge "$pr_number" --squash --delete-branch
```

禁止使用 `gh pr merge --auto`，因为它会进入无人值守等待模式。若普通合并因为必需 checks pending/failing 被拒绝，先等待远端 CI 结果返回并按结果处理，不得用 `--admin` 跳过必需 CI。若阻塞与必需 CI 无关，且全量验证通过、diff 聚焦、无真实生产数据修改，允许受控使用 `gh pr merge --admin`，并保持 `--delete-branch`。合并成功后必须确认本流程创建的远端 head branch 已删除；若 `--delete-branch` 没有删除成功，立即显式补删并再次验证。只有远端 head branch 删除确认后，才清理对应本地 worktree。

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
- [ ] Chrome DevTools MCP 探索记录已保存，或说明该批次不需要浏览器探路
- [ ] 稳定流程已固化为 Playwright spec，覆盖受影响网页端路径或关键 smoke 路径
- [ ] Playwright trace/report 和网页端验收截图已保存到当前审计目录的 `e2e-playwright/`
- [ ] 若分支保护、仓库规则或用户要求需要远端 CI，远端 CI 已返回并记录结果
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

浏览器探索、Playwright 固化和截图验收：

```bash
explore_dir="$audit_run/browser-exploration/issue-${issue_number}"
e2e_dir="$audit_run/e2e-playwright/issue-${issue_number}"
mkdir -p "$explore_dir" "$e2e_dir"
```

- 对存在网页端或浏览器可访问产品表面的仓库，必须启动本地网页端服务。开发时先用 Chrome DevTools MCP 打开本地页面探路：走一遍受影响流程或登录流程，检查 console、network、截图和必要的 performance 线索，将中文摘要、关键请求、错误栈和一次性截图保存到 `$explore_dir`。
- DevTools MCP 探索只回答“流程在哪里、断言该写什么、失败线索是什么”；不能作为本地通过、CI 通过或合并通过证据。
- 确认流程稳定后，用 Playwright 固化成可重复测试。优先运行并扩展仓库已有 Playwright e2e spec；登录成功后跳转 URL、角色按钮可见、接口返回后的 UI 状态变化、错误态消失、权限边界等都应写成 `expect` 断言。
- 如果仓库已有 Playwright 基建，面向真实回归风险的 spec 应提交到业务测试目录；若仓库没有 Playwright 基建或本次只做审计 smoke，使用当前审计目录下的临时 Playwright 脚本覆盖受影响路径和至少一个关键 smoke 路径，并在 PR/报告中记录“未纳入长期 CI”的测试缺口。
- 优先运行仓库已有 Playwright e2e 脚本，并把截图、trace、report 复制或配置输出到 `$e2e_dir`；已有 Cypress 或其他 e2e 可作为补充，但仍必须用 Playwright 完成网页端截图验收。
- Playwright 必须包含可验证断言：页面可达、关键 locator 可见、修复后的行为或失败模式被覆盖；监听并失败化相关 `pageerror`、关键 console error、关键请求 4xx/5xx。
- 每个可修复 Issue 至少保存修复相关页面状态的 PNG 截图到 `$e2e_dir`，命名包含 Issue 编号、页面或流程名和状态，例如 `issue-123-login-success.png`。
- Playwright 失败时，先查看 trace、report、截图和命令输出；仍不足时再用 Chrome DevTools MCP 看 live 页面、network、console 和 performance。定位并修复后必须重新运行 Playwright；不要用“DevTools 看起来正常”覆盖失败的 Playwright。
- 将本地服务日志、DevTools 探索摘要、Playwright 命令输出保存到 `logs/raw/` 或对应证据目录，将 spec 路径、trace、截图相对路径和中文说明写入 `doc/evidence-register.md`、PR 正文和最终报告。
- 若网页端无法启动、Playwright 无法运行、断言失败或截图缺失，视为本地验证失败；继续修复或进入 `DECLARE_UNRESOLVED`。若项目客观没有网页端，必须在 `doc/evidence-register.md` 记录不适用原因。

如果本地验证失败：

1. 判断失败是否由当前修复引入。
2. 如果是，继续在该 worktree 修复。
3. 如果是既有失败，记录中文说明，不在本 PR 顺手修复。
4. 在 PR 创建前不处理远端 CI；若 PR 阶段需要远端 CI，按“远端 CI/CD 等待规则”等待返回并记录结果。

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
- [x] Chrome DevTools MCP 探索：`audits/agents-audit-YYYYMMDD-HHMM/browser-exploration/issue-<issue-number>/...`（仅诊断）
- [x] Playwright e2e：`<严格 e2e 命令>` 通过
- [x] Playwright spec/trace/截图：`audits/agents-audit-YYYYMMDD-HHMM/e2e-playwright/issue-<issue-number>/...`
- [x] 远端 CI：`<不需要 / gh pr checks ... --watch 通过 / 阻塞原因>`
- [x] 未引入无关格式或行为变更

Closes #<issue-number>

备注：DevTools MCP 只用于探路和排障，Playwright 才是可重复门禁；若仓库或用户要求远端 CI，本流程会等待远端结果返回后再合并。
```

PR 标题、正文和评论必须使用中文。保留 `Closes #<issue-number>`，以便普通合并后由 GitHub 关联关闭。

创建 PR 后记录元数据：

```bash
gh pr view "$pr_number" --json number,title,url,baseRefName,headRefName,state,isDraft
gh pr diff "$pr_number" --name-only
```

记录后判断是否需要等待远端 CI。若分支保护、仓库规则、合并返回信息或用户要求需要远端 CI，等待结果返回并记录原始输出：

```bash
ci_log="$audit_run/logs/raw/ci-${pr_number}-checks.txt"
gh pr checks "$pr_number" --watch | tee "$ci_log"
gh pr checks "$pr_number" --json name,state,conclusion,startedAt,completedAt,link > "$audit_run/logs/raw/ci-${pr_number}-summary.json"
```

若 `gh pr checks` 暴露具体 run 链接或 run id，失败时只读取失败日志：

```bash
gh run view "$run_id" --log-failed > "$audit_run/logs/raw/ci-${pr_number}-${run_id}-failed.log"
```

通过本地门禁且必要远端 CI 通过后默认尝试普通合并：

```bash
gh pr merge "$pr_number" --squash --delete-branch
```

合并成功后的分支清理与验证：

- 必须确认本流程创建的远端 head branch 已删除；优先依赖 `--delete-branch`，若远端分支仍存在，立即显式删除并再次验证。
- 只有在远端 head branch 删除确认后，才删除对应本地 worktree。
- 若 PR 未合并、合并失败、仍为 open/draft、必要远端 CI 未通过或分支删除失败，保留分支，不得自动删除，并在 `doc/issue-registry.md` 和 `final-report.md` 记录保留原因、当前 PR 状态和下一步。

示例：

```bash
branch_cleanup_log="$audit_run/logs/raw/branch-${issue_number}-cleanup.txt"
git ls-remote --heads "$remote" "$branch" > "$branch_cleanup_log"
if [ -s "$branch_cleanup_log" ]; then
  git push "$remote" --delete "$branch" | tee -a "$branch_cleanup_log"
  git ls-remote --heads "$remote" "$branch" | tee -a "$branch_cleanup_log"
fi
```

以最终检查无输出作为“远端 head branch 已删除”的通过条件；若最终检查仍有输出，记录 `DECLARE_UNRESOLVED`，不要把该批次包装为完全成功。

合并前确认：

- 本地验证通过。
- Playwright e2e 测试通过，且 spec、trace/report 和网页端 PNG 截图已保存到当前 `audit_run/e2e-playwright/issue-<issue-number>/`。
- 必要远端 CI 已返回通过，或已明确记录为不需要。
- PR 目标分支是预期默认分支。
- PR diff 只包含该 Issue 的修复。
- PR 正文包含 `Closes #<issue-number>`。
- `gh pr view` 的元数据未显示 draft 或明显的 reviewer 请求修改。

如果合并失败，记录 `gh pr merge` 返回的错误摘要。若失败原因是 required checks pending/failing，等待远端 CI 返回并按结果处理；若失败由当前 PR 引入，继续修复、重跑本地验证和 Playwright，并等待新的远端 CI；若是既有失败、外部服务失败或权限不足，记录 `DECLARE_UNRESOLVED`。分支必须保留，并在 `doc/issue-registry.md` 与最终报告中说明保留原因。

如果合并失败原因是分支保护但与必需 CI 无关，且本地全量验证通过、必要远端 CI 通过或不适用、diff 聚焦、无真实生产数据修改，允许：

```bash
gh pr merge "$pr_number" --squash --delete-branch --admin
```

不得用 `--admin` 跳过 pending/failing required checks。合并成功后可以查看关联 Issue 状态：

```bash
gh issue view "$issue_number" --json state,url
```

不要手动关闭 Issue。

## 清理 Worktree

只有在 PR 已成功合并且远端 head branch 删除确认后，才清理本地 worktree：

```bash
cd "$repo_root"
git worktree remove "$worktree_dir"
```

若 PR 未合并、合并失败、仍阻塞，或远端 head branch 删除失败：

- 不要自动删除本流程创建的远端分支。
- 默认保留对应本地 worktree 以便续修和取证。
- 在 `doc/issue-registry.md` 和 `final-report.md` 记录保留原因；只有确认工作已提交并推送且明确不再需要本地副本时，才可以移除脏 worktree，并必须记录原因。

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
- Playwright e2e 截图验收通过批次：N
- 必要远端 CI 通过批次：N
- 已合并 PR：N
- 已删除远端分支：N
- 已清理本地 worktree：N
- 保留分支：N
- 合并阻塞 PR：N
- 极少数人工决策事项：N
- 终态：COMPLETE_AUDIT|COMPLETE_AUDIT_WITH_DECISIONS|DECLARE_UNRESOLVED|PROTOCOL_ERROR

## Issue 与 PR

| Issue | PR | 标题 | 严重级别 | 分支状态 | 状态 |
|---|---|---|---|---|---|
| #101 | #201 | 修复路径穿越校验 | Critical | 已删除 `fix/agents-audit-path-validation-101` | 本地验证和必要远端 CI 通过，PR 已合并 |

## 证据索引

| 项目 | 路径 | 说明 |
|---|---|---|
| 审查发现 | `logs/packets/...` | 中文发现 Packet 与原始证据 |
| 本地验证 | `logs/raw/...` | 本地测试命令输出与中文摘要 |
| DevTools MCP 探索 | `browser-exploration/...` | 一次性浏览器探路、console/network 摘要和截图，仅作诊断 |
| Playwright e2e 截图验收 | `e2e-playwright/...` | Playwright spec、浏览器验收截图、trace 或 report |
| 远端 CI | `logs/raw/ci-...` | 必要远端检查结果、失败日志和中文摘要 |
| 分支清理 | `logs/raw/branch-...` | 合并后 head branch 删除验证、显式补删记录或保留原因 |
| 合并结果 | `doc/issue-registry.md` | PR 合并或阻塞状态 |

## 未处理事项

| 事项 | 原因 | 下一步 |
|---|---|---|
| <中文描述> | 需要架构决策 | 等待负责人确认 |
```
