# 审查策略

## 范围

默认目标是整个仓库。排除生成物、依赖目录、构建产物、覆盖率输出和本次审查账本：

```bash
rg --files \
  -g '!node_modules/**' \
  -g '!vendor/**' \
  -g '!dist/**' \
  -g '!build/**' \
  -g '!coverage/**' \
  -g '!audits/**' \
  -g '!*.lock'
```

先读取仓库说明、贡献指南、测试文档、安全说明和发布说明。审查范围必须包含源代码、测试、配置、API 契约、部署脚本和安全敏感边界。不得抽样；范围内文件必须逐个阅读。

如果仓库过大或工具限制导致无法逐文件完成，记录 `files_not_reviewed`、原因和影响，终态不得使用完整成功。

## 三条审查线

三条审查线在合成前保持隔离，分别保存中文 Finding Packet。

### Implementation Reviewer

查找具体行为风险：

- 安全漏洞：路径穿越、命令注入、SQL/NoSQL 注入、SSRF、鉴权/CORS 边界、硬编码秘密、错误信息泄露、输入校验缺失、prototype pollution。
- 运行时正确性：空值、状态缺失、边界错误、布尔逻辑错误、分页/范围错误、并发竞态、数据丢失或损坏。
- 错误处理与资源：async、网络、文件系统、subprocess、JSON、模型服务失败；吞错；超时/重试缺口；句柄、timer、listener、队列和临时文件清理。
- 契约和类型：宽泛断言、未校验 JSON shape、前后端/API/fixture/schema 漂移、序列化问题。
- 性能和测试：真实使用会触发的性能问题、关键路径缺少回归测试或测试误导。

### Architecture Reviewer

查找系统性风险：

- 模块、服务、信任边界之间的越界访问。
- 隐式顺序依赖、隐藏耦合、共享可变状态。
- API、存储、事件、状态机或部署契约不一致。
- 迁移、回滚、并发、权限和生产运维假设不安全。
- 让修复方案不完整或不安全的架构权衡。
- 法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境这类 BLOCK 项。

### Dependency Reviewer

查找依赖风险：

- 适用包管理器的本地审计输出；禁止读取 GitHub Dependabot open alerts 或 GitHub security alerts API。
- manifest 和 lockfile 不一致。
- 直接依赖、传递依赖、父依赖升级路径和 override 修复路径。
- 不维护依赖、替代包、破坏性升级、弃用配置清理和验证策略。

## Finding 要求

只记录可行动且有具体失败模式的问题。不要为风格偏好、抽象整洁度或没有证据的猜测创建发现。

每条发现必须包含：

```text
审查线: Implementation|Architecture|Dependency
架构状态: CLEAR|WATCH|BLOCK
文件: path/to/file
行号: start-end
类别: Security|Correctness|Error handling|Contract|Performance|Maintainability|Dependency
严重级别: Critical|High|Medium|Low
标题: 中文一句话摘要
证据: 具体行为和代码证据
风险: 为什么重要
建议修复: 具体代码修改或处理方向
验收标准: 能证明修复完成的测试或检查
```

同一根因的多个位置合并为一条发现，并列出全部位置。网页端或浏览器可访问产品表面的发现，验收标准必须包含浏览器验证分层：先用 Chrome DevTools MCP 探路受影响流程、console、network 和截图；再用 Playwright spec 固化稳定断言，例如登录跳转、角色按钮、接口返回后的 UI 状态变化和错误态消失；截图、trace 或 report 保存到当前审计目录的 `e2e-playwright/`。DevTools 证据只能帮助定位，不能替代 Playwright 门禁。不要把依赖兼容风险、override、弃用配置清理或可验证升级标为 BLOCK；BLOCK 只用于法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境。
