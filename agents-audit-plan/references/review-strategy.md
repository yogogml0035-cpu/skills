# 审查策略

## 范围

默认目标是整个仓库，排除生成物、第三方依赖、构建产物和覆盖率输出。

先映射项目：

```bash
rg --files \
  -g '!node_modules/**' \
  -g '!vendor/**' \
  -g '!dist/**' \
  -g '!build/**' \
  -g '!coverage/**' \
  -g '!*.lock'
```

先读仓库说明。审查范围必须包含源代码、测试、配置、API 契约、CI 文件、部署脚本和安全敏感边界。不得抽样；范围内文件必须逐个阅读。

## 三条审查线

审查线在综合前保持隔离。每条线输出独立中文 Packet。

### Implementation Review

负责具体代码行为：

- 安全漏洞。
- 正常使用中的运行时错误。
- 错误处理、超时、重试和可观测性缺口。
- 数据丢失、数据损坏、非原子写入和状态不一致。
- 资源泄漏、临时文件、句柄、计时器、监听器和队列清理问题。
- 类型、schema、API、事件或存储契约缺口。
- 真实使用会触发的性能问题。
- 关键路径缺少回归测试或测试误导。

### Architecture Review

负责系统边界和长期风险：

- 模块、服务、信任边界之间的越界访问。
- 隐式顺序依赖、隐藏耦合、共享可变状态。
- API、存储、事件、状态机或部署契约不一致。
- 迁移、回滚、并发、权限和生产运维假设不安全。
- 会让修复方案不完整或不安全的架构权衡。
- 需要产品、安全或架构决策的 BLOCK 项。

架构状态只能是：

- **CLEAR**：没有架构阻塞，可正常修复。
- **WATCH**：有非阻塞风险，必须写入 Issue 或最终报告。
- **BLOCK**：需要人类决策，不能自动修复。

### Dependency Review

负责依赖风险：

- GitHub Dependabot open alerts。
- `npm audit`、`pnpm audit`、`yarn npm audit`、`pip-audit`、`cargo audit` 等仓库适用审计。
- 直接依赖和传递依赖的修复版本。
- lockfile 与 manifest 是否一致。
- 替换、升级、override、dismiss 的风险与验证策略。

## 审查清单

### 1. 安全

| 检查项 | 查什么 |
|---|---|
| 路径穿越 | 用户可控路径未 canonicalize，未做前缀/allowlist 检查 |
| 命令注入 | shell 字符串拼接、未安全调用 subprocess |
| SQL/NoSQL 注入 | 用户输入拼接进查询 |
| 硬编码秘密 | token、密码、私有 URL、API key 出现在源码、文档、fixture 或前端 env |
| 错误信息泄露 | 栈、内部路径、秘密、客户数据返回给客户端 |
| 输入校验缺失 | API/tool 参数缺少类型、范围、格式、权限校验 |
| Prototype pollution | 用户对象直接 merge/spread 到敏感对象 |
| SSRF | 用户 URL 未校验 scheme、host、allowlist 就 fetch |
| Auth/CORS 边界 | 鉴权缺失、CORS 过宽、provider secret 暴露给浏览器 |
| 依赖漏洞 | direct/transitive dependency 有已知 CVE 或 GHSA |

### 2. 运行时正确性

| 检查项 | 查什么 |
|---|---|
| 正常流程崩溃 | expected flow 中 null、missing、invalid state 导致异常 |
| 竞态条件 | 并发任务、文件写入、事件流、取消、共享缓存 |
| 边界错误 | pagination、chunk、range、slice、循环边界 |
| 条件判断错误 | 布尔逻辑反了、操作符错误、enum/state 未处理 |
| 边缘输入 | 空数组、0 值、重复输入、缺文件、中断请求 |
| 数据一致性 | 部分写入、缓存陈旧、schema 漂移、事务缺失 |

### 3. 错误处理与运维

| 检查项 | 查什么 |
|---|---|
| 缺少处理 | async、网络、文件系统、subprocess、JSON、模型服务失败 |
| 吞错 | catch 隐藏失败或返回类似成功的状态 |
| 清理缺口 | 临时文件、句柄、timer、listener、work queue 未清理 |
| 超时/重试缺口 | 外部调用无边界，重试放大故障 |
| 可观测性缺口 | 关键流程失败时缺少可操作上下文 |

### 4. 类型、Schema 与契约

| 检查项 | 查什么 |
|---|---|
| 不安全 cast | `any`、宽泛断言、忽略类型错误、未校验 JSON shape |
| Nullability | optional 值无 guard 或 fallback |
| 契约漂移 | 前后端、API、测试 fixture、状态、字段、URL、事件不一致 |
| 校验不一致 | 客户端和服务端验证差异会被用户触发 |
| 序列化问题 | 日期、路径、二进制、大 JSON、上传文件处理错误 |

### 5. 可维护性但必须有失败模式

只记录会导致真实未来 bug 或运维风险的可维护性问题。

| 检查项 | 查什么 |
|---|---|
| 重复规则 | 两处实现同一业务规则，未来会漂移 |
| 复杂流程 | 控制流过乱，已经隐藏边界错误 |
| 误导命名 | 名称会导致错误 API、安全或运行时假设 |
| 死代码 | 死分支制造虚假信心或掩盖缺失行为 |
| 测试缺口 | 关键或近期变更路径缺少回归覆盖 |

## 发现格式

每条发现用中文记录：

```text
审查线: Implementation|Architecture|Dependency
架构状态: CLEAR|WATCH|BLOCK
文件: <path>
行号: <start>-<end>
类别: Security|Correctness|Error handling|Contract|Performance|Maintainability|Dependency
严重级别: Critical|High|Medium|Low
标题: <中文一句话摘要>
证据: <具体行为和代码证据，不写猜测>
风险: <为什么重要>
建议修复: <具体代码修改或处理方向>
验收标准: <能证明修复完成的测试/检查>
```

同一根因的多个位置合并为一条发现，并列出全部位置。
