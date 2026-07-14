---
name: ai-review
description: |
  个人工作空间本地 Code Review skill：对当前 git 变更做双轴审查（需求 Spec Review + 技术 Review），
  再把可复用问题沉淀为 harness 规则写入 AGENTS.md。覆盖 Spec / Correctness / Architecture / Evidence
  四维，输出结构化 findings、门禁结论，并强制执行“修程序 + 改 harness”复利闭环。
  触发：/ai-review、ai-review、本地 review、code review、push 前审查、评审沉淀、复利 review、
  把 review 写进 AGENTS、这次问题能不能沉淀成规则。
  不要用于远程 CI 配置、整库健康审计（除非用户明确要求）、或只做格式化/lint 的机械检查。
---

# AI Review（本地双轴审查 + 复利沉淀）

在**个人工作空间、Push 前**对本次变更做语义级 Code Review，并把值得复用的问题沉淀进项目 harness。

核心公式：

```text
Quality = Review + Verification
复利    = 修程序（这一次） + 改 harness（下一次）
```

本 skill 主责 **Review** 与 **Harness 沉淀**；Verification（test / typecheck / lint）只做与本次 diff 相关的轻量证据收集，不替代 CI 硬门禁。

## 何时使用

- 准备 Push / 开 PR 前，想先本地过一遍
- AI 刚写完功能，需要独立审查（Reviewer 与 Coder 角色分离）
- 用户说「review 一下」「有没有需求偏差」「能不能沉淀到 AGENTS」
- 修完 bug 后，想把同类坑写成规则

不要用本 skill：

- 只想跑测试 / lint（那是 Verification，直接跑命令）
- 配置团队 CI Required Check / 分支保护
- 整库周期性健康扫描（除非用户明确要「全库 architecture review」）

## 双轴模型（必须同时做）

对齐雷哥笔记 + 图示：

```text
              code review
             /            \
      需求 Review          技术 Review
           |                    |
    Spec Review          Correctness Review
  做的是不是需求要求的？   有没有 Bug、边界、安全、数据问题？
                         Architecture Review
                         是否导致代码腐蚀和架构漂移？
                         Evidence Review
                         测试和证据是否足以支撑交付？
```

| 轴 | 维度 | 核心问题 | 无依据时 |
|---|---|---|---|
| 需求 | **Spec** | 实现是否等于需求/验收，而非“能跑的别的东西” | 标 `spec-gap`，降置信，不假装对齐 |
| 技术 | **Correctness** | Bug、边界、安全、权限、契约、数据一致性 | 按 diff 与调用链推断，写清假设 |
| 技术 | **Architecture** | 重复逻辑、错误依赖方向、临时抽象、边界腐蚀 | 对照 AGENTS / 既有模块边界 |
| 技术 | **Evidence** | 测试/类型/lint/手测是否支撑本次交付 | 缺证据就写 missing，不写“看起来没问题” |

补充映射（需要更深时展开，不必每次全开长文）：

- Spec ↔ 需求与验收对齐
- Correctness ↔ 行为正确性、接口契约、权限安全、可靠性并发
- Architecture ↔ 架构与可维护性
- Evidence ↔ 可测试性与交付完整性

## 硬约束

1. **角色分离**：以独立 Reviewer 视角审查；禁止用“我刚才就是这么实现的”自我合理化。
2. **证据优先**：每个 finding 必须能指向 diff 行、需求句、测试缺口或架构事实；没有证据就降级为疑问，不写 P0。
3. **先审后改**：默认只输出审查与沉淀建议；用户明确说「一并修」「fix and compound」后才改代码。
4. **修程序 ≠ 结束**：任一非 `Info` finding 处理完后，必须问并尝试回答：  
   > 这次问题能不能沉淀成一条规则，让下次不再发生？
5. **规则质量门**：能写入 harness 的规则必须 **具体、可执行、可验证**；拒绝“注意代码质量”“小心空指针”这类空话。
6. **AGENTS 克制**：根 `AGENTS.md` 只收全局、稳定、多数任务有用的规则；一次性事故、工具细节、子项目内部实现不要堆进根文件。
7. **不绕过门禁**：存在未闭环的 P0 时，结论必须是 **BLOCK**，不得建议 Push。
8. **中文输出**（除非用户要求英文）。

## 资源导航

按需加载，不要一次读完：

| 场景 | 读什么 |
|---|---|
| 执行审查清单与 finding 字段 | `references/review-dimensions.md` |
| 把 finding 变成 AGENTS 规则 | `references/compound-rules.md` |
| 报告模板与门禁表 | `references/output-templates.md` |

## 工作流

### 0. 定位范围

在当前 git 工作区：

```bash
git status --short --branch
git rev-parse --show-toplevel
```

确定 base（优先顺序）：

1. 用户指定的 base / 文件范围
2. `origin/main` 或 `origin/master` 与 `HEAD` 的 merge-base
3. 仅 staged / 工作区未提交 diff（无提交时）

收集：

```bash
git diff --stat <base>...HEAD
git diff <base>...HEAD
# 若有未提交改动，再叠加：
git diff
git diff --cached
```

同时定位 harness 入口（存在才读）：

- 根 `AGENTS.md` / `agents.md` / `.agents/AGENTS.md`
- 用户点名的 PRD、Spec、Story、验收清单、Test Matrix
- 子项目 `CONVENTIONS.md` / `CONCERNS.md` / architecture 文档（仅当 diff 触及该边界）

### 1. 建立审查上下文（简短，可写入报告头）

```text
scope: <files / commits>
base: <branch or commit>
spec_sources: <paths or "missing">
harness: <AGENTS path or "none">
reviewer_mode: independent
```

### 2. Spec Review（需求轴）

若有 Spec/PRD/验收：

- 逐条对照：目标、包含/不包含、验收口径、异常场景、非功能要求
- 标记：`aligned` / `partial` / `missing` / `scope-creep`（擅自扩大）

若无 Spec：

- 从 commit message、PR 描述、用户口述、相关测试名推断**意图假设**
- 明确写出：`Spec 依据不足；以下为基于 diff 的意图假设，置信度：低/中`

禁止在无 Spec 时给出“完全符合需求”的结论。

### 3. 技术 Review（三维度）

对 diff 及相关调用链做审查（细节见 `references/review-dimensions.md`）：

1. **Correctness**：正常/异常路径、空值极值、状态机、错误处理、权限、注入、敏感信息、API/DB 契约、事务幂等
2. **Architecture**：模块边界、依赖方向、重复实现、绕过既有抽象、命名是否表达业务意图、是否在腐蚀主干
3. **Evidence**：是否有有价值测试；测试是否在验证正确行为而非错误实现；typecheck/lint/相关单测是否跑过；缺什么证据

机械问题（格式、import 排序、已被 formatter/lint 覆盖的样式）**降级为 Info 或忽略**，把注意力留给语义问题。

### 4. 结构化 Findings

每个 finding 使用统一字段（可 markdown 表或列表）：

| 字段 | 说明 |
|---|---|
| id | `F01`, `F02`… |
| axis | `spec` / `correctness` / `architecture` / `evidence` |
| severity | `P0` 阻塞 / `P1` 应修 / `P2` 建议 / `Info` |
| action | `auto-fix` / `ask-user` / `defer` / `no-op` |
| location | `path:line` 或模块 |
| problem | 一句话问题 + 证据 |
| suggestion | 怎么改 |
| compound_candidate | `yes` / `no` / `maybe` — 是否值得沉淀规则 |

严重度启发式：

- **P0**：错误实现需求、安全越权、数据损坏/丢失、破坏兼容契约、无证据却宣称完成关键路径
- **P1**：明显边界缺口、架构腐蚀入口、缺关键测试、权限模型可疑
- **P2**：可维护性改进、命名、小范围重复、非阻塞补强
- **Info**：背景、已有缓解、误报说明

处理方式：

- `auto-fix`：局部、机械、语义明确、不涉及产品选择
- `ask-user`：产品口径、架构取舍、破坏性变更、需求不清
- `defer`：本次不修，但必须留下后续任务描述（不能假装消失）
- `no-op`：误报或已满足，写明理由

### 5. 轻量 Verification（可选但推荐）

在仓库惯用命令存在时，只跑与本次改动相关的：

- 相关 unit test / 包级 test
- typecheck
- lint（若很快）

把命令与通过/失败写入 Evidence 节。全量 E2E、完整安全扫描留给 CI，不在本地强行撑满。

### 6. 门禁结论

```text
Gate = 所有 P0 已闭环（fixed 或经用户明确接受的替代方案）
     ∧ 无“伪对齐”（无 Spec 却声称完成验收）
     ∧ Evidence 对 P0/P1 路径不是空白
```

| 结论 | 条件 |
|---|---|
| **PASS** | 无 P0；P1 已修或用户明确 defer；证据足够 |
| **PASS_WITH_RISK** | 无 P0；存在未修 P1/P2 且已记录 defer 理由 |
| **BLOCK** | 存在未闭环 P0，或关键路径零证据且风险高 |

本地 Gate 是**软门禁**（流程约定）。不要声称已经替代 CI 硬门禁。

### 7. 复利沉淀（第二轴，强制执行思考）

对每个 `severity ∈ {P0,P1}` 且 `compound_candidate ≠ no` 的 finding，按 `references/compound-rules.md` 判断：

1. 根因是「模型/开发者不知道项目约定」还是「一次性笔误」？
2. 能否写成**下次可自动遵守**的一条规则？
3. 规则落点：根 `AGENTS.md` vs 子文档 vs 仅本次 defer？

默认策略：

- 用户未说「不要改 AGENTS」时：**先给出候选规则 diff 草案**，再询问是否写入（1 次确认）。
- 用户说了「沉淀」「写进 AGENTS」「复利」：**直接最小补丁写入**，并汇报增删点。
- 无 `AGENTS.md`：建议创建极简文件，只含「项目一句话 + 本次规则 + 后续可扩展」；不要塞满空模板。

写入原则（复利笔记）：

- 一条经验 → 一条可执行规则（二级标题或 bullet）
- 具体 > 抽象；可检查 > 口号
- 早期集中追加，不过早拆一堆文件
- 已存在等价规则 → 加强原规则，不重复堆砌

### 8. 输出报告

使用 `references/output-templates.md` 的完整模板。顺序固定：

1. 结论（PASS / PASS_WITH_RISK / BLOCK）与一句话摘要  
2. Spec 对齐结果  
3. Findings 列表（按 P0→P2）  
4. Evidence / Verification  
5. 复利沉淀：候选规则 + 是否已写入 AGENTS  
6. 下一步（修哪些、问用户哪些、能否 Push）

## 与「只修代码」的边界

| 用户意图 | 行为 |
|---|---|
| 只 review | 只出报告 + 候选规则，不改代码不改 AGENTS |
| review 并修复 | 修 P0/可 auto-fix 项 → 再扫一轮 → 仍要给 compound 建议 |
| review 并沉淀 | 报告 + 写入 AGENTS（最小 diff） |
| review + 修复 + 沉淀 | 完整闭环；修复后若规则仍成立再写入 |

修复后若代码变更：对触及的 finding **重新 Review**，更新 resolution；最多自动循环 2 轮，仍失败则 BLOCK 并交还用户。

## 失败与降级

- **不是 git 仓库**：对用户指定文件做静态 review，门禁改为「文件级意见」，不做 Push 建议。
- **无 diff**：说明工作区干净；可改为审查用户点名的文件/PR，或退出。
- **无 AGENTS 且用户拒绝创建**：复利节只输出「建议规则清单」，标注 `not_written`。
- **子代理可用时**：可用隔离 reviewer 跑第 2–4 步，但 schema/输出字段必须与本 skill 一致；父代理负责 compound 与门禁。

## 反模式（禁止）

- 把 lint 问题刷成十几条 P1，淹没真实语义问题  
- 无 Spec 却写「需求已完整实现」  
- 只说「建议加强测试」却不指出缺哪条路径  
- 把一次性 typo 写进 AGENTS  
- 把 CI/CD 工具实现细节写进项目 AGENTS  
- 发现 P0 仍输出「可以 Push」  
- 修完代码却跳过「能否沉淀规则」的思考  

## 一句话心法

> 本地 Review 负责快速发现；Verification 负责可重复证明；  
> 复利工程负责让**同类问题在 harness 里死掉**，而不是只在这一次 diff 里消失。
