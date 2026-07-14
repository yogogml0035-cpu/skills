# AI Review 输出模板

默认使用完整模板。用户要求「简短」时，可只用「精简模板」。

---

## 完整模板

```markdown
# AI Review 报告

## 结论
- **Gate**：PASS | PASS_WITH_RISK | BLOCK
- **摘要**：<一句话：最大风险是什么，能不能 Push>
- **范围**：base=`...` → HEAD；N files；spec=`有|无|部分`
- **Harness**：`AGENTS.md` 路径 | 无

## Spec 对齐
| 验收/意图 | 状态 | 证据 |
|---|---|---|
| ... | aligned / partial / missing / scope-creep / assumed | 文件或需求句 |

**Spec 依据**：<路径列表或「缺失，以下为假设」>
**假设**（仅无完整 Spec 时）：
1. ...

## Findings

### P0
#### F01 · correctness · auto-fix
- **位置**：`path:line`
- **问题**：...
- **建议**：...
- **compound**：yes/no/maybe — <一句话>
- **resolution**：pending | fixed | deferred | dismissed — <说明>

### P1
...

### P2 / Info
...

（无 findings 时写：`未发现阻塞性问题；仍建议确认 Spec 与关键路径证据。`）

## Evidence / Verification
| 检查 | 命令或方式 | 结果 |
|---|---|---|
| unit | `...` | pass/fail/skip（原因） |
| typecheck | `...` | ... |
| lint | `...` | ... |
| 手测/其他 | ... | ... |

**missing_evidence**：
- ...

## 复利沉淀（改 harness）
> 修程序解决这一次；下列规则试图解决下一次。

### 候选 / 已写规则
#### C01 ← F01
- **状态**：proposed | written | skipped | merged-into-existing
- **落点**：`AGENTS.md` §...
- **规则**：
  > 具体可执行的一条...
- **为何能防再发**：...

### AGENTS 变更
- 未修改 / 已追加 N 条 / 已合并强化既有规则
- 如有 diff，用简短前后对比或引用标题列表

## 下一步
1. <必须处理的 P0/P1>
2. <需要用户决策的 ask-user>
3. <Push 建议：可以 / 先别 / 仅在 defer 被接受后>
```

---

## 精简模板

```markdown
# AI Review · GATE

**摘要**：...

| ID | 维 | 级 | 位置 | 问题 → 建议 | 沉淀 |
|---|---|---|---|---|---|
| F01 | spec | P0 | a.py:10 | ... → ... | C01 |

**Evidence**：test/type/lint = pass|fail|skip

**Harness**：proposed/written — `规则一句话...`

**Next**：...
```

---

## Finding 字段速查

```text
id            F01
axis          spec | correctness | architecture | evidence
severity      P0 | P1 | P2 | Info
action        auto-fix | ask-user | defer | no-op
location      path:line
problem       有证据的问题描述
suggestion    可执行修改建议
compound      yes | no | maybe
resolution    pending | fixed | deferred | dismissed + detail
```

严重度与 Gate：

| 情况 | Gate |
|---|---|
| 任意 P0 未 fixed/dismissed(误报) | BLOCK |
| 无 P0，有未修 P1 且已说明 | PASS_WITH_RISK |
| 无 P0，P1 已处理，证据够 | PASS |
| 无 Spec 且需求敏感变更 | 至少 PASS_WITH_RISK，并在摘要标明 |

---

## Resolution 记录示例

```markdown
- **resolution**：fixed — 在 `auth.py` 增加 `requireAdmin`，并补 `test_export_forbidden`
- **resolution**：deferred — 用户确认下个迭代做缓存；issue: ...
- **resolution**：dismissed — 误报：该路径仅内网 job 调用，已有 mTLS（见 `deploy/job.yaml`）
```

推送/交付前，所有非 Info finding 都应有 resolution；否则 Gate 不能为 PASS。

---

## 复利规则块（可直接贴进 AGENTS 的形态）

在报告里给用户看时用引用块；真正写入文件时去掉 `F0x` 过程编号：

```markdown
## 敏感导出必须服务端鉴权

实现导出/下载类能力时：
- 必须在服务端校验权限；
- 仅前端隐藏入口不算完成；
- 至少覆盖未授权访问返回 401/403 的测试。
```

---

## 语气

- 结论先行，短句
- 不说教、不刷存在感
- 不把 Verification 失败伪装成 Review 通过
- 中文正文；标识符、路径、命令保持原样
