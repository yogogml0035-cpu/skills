# 依赖安全审查

依赖审查补充源码审查，用于发现、分类和修复依赖级安全漏洞、版本约束冲突、传递依赖风险、弃用配置和未使用配置。默认自动修复、验证、创建 PR 并合并；“需要决策”只保留给法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境。

## 获取告警

优先读取 GitHub Dependabot open alerts：

```bash
gh api repos/<owner>/<repo>/dependabot/alerts \
  --jq '.[] | select(.state=="open") | {number, severity: .security_vulnerability.severity, package: .dependency.package.name, ecosystem: .dependency.package.ecosystem, summary: .security_advisory.summary, ghsa: .security_advisory.ghsa_id, patched: .security_vulnerability.first_patched_version.identifier, manifest: .dependency.manifest_path}'
```

再按仓库包管理器运行本地审计作为补充：

```bash
npm audit --json
pnpm audit --json
yarn npm audit --json
pip-audit -f json
cargo audit --json
```

原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`。不要读取远端检查、远端扫描日志或 GitHub App 面板。允许联网查询 package registry、release notes、changelog 和安全公告，用于选择最小满足版本并记录证据。

## 聚合与优先级

1. 按 package、ecosystem、manifest/lockfile 分组。
2. 按最高严重级别排序：Critical、High、Medium、Low。
3. 判断依赖深度：
   ```bash
   npm ls <package-name> 2>/dev/null | head -20
   ```
4. 检查锁定版本和修复版本。
5. 判断最小满足版本：优先选择能解决约束、漏洞或解析失败的最小版本，而不是默认升到 latest。

## 修复策略

```text
是否能用最小满足版本解决？
├─ 能 → 策略 A：直接升级或升级父依赖
└─ 不能 → 是否为传递依赖？
        ├─ 是 → 策略 D：使用 package manager override
        └─ 否 → 包是否仍维护？
                ├─ 是 → 策略 B：主版本升级并处理 breaking changes
                └─ 否 → 策略 C：替换为维护中的替代包
```

策略要求：

- **策略 A：直接升级或升级父依赖**。更新 manifest 和 lockfile，优先最小满足版本，运行本地验证。
- **策略 B：主版本升级**。阅读 changelog 或 migration guide，处理实际 breaking changes，运行本地验证。
- **策略 C：替换依赖**。选择维护活跃且功能等价的替代包，更新调用方，移除旧包，运行本地验证。
- **策略 D：override 传递依赖**。当父依赖暂无修复或约束冲突需要收敛时使用，并验证父依赖行为没有破坏。
- **策略 E：弃用/未使用配置清理**。确认无有效引用后删除配置、文档和测试残留，运行本地验证。

不要把“修复风险较高”“可能存在兼容性变化”“需要 override”“需要主版本升级”直接列为人工决策；这些默认进入自动修复。Low/Medium 告警若有充分证据证明在当前项目上下文不可利用，可以自动 dismiss 并记录证据。High/Critical 不自动 dismiss，必须修复；无法修复时保留 Issue 和报告。

示例规则：

- `deepagents>=0.5` 传递约束需要 `langchain>=1.2.15` 时，查询版本信息，选择满足约束的最小 `langchain` 版本，更新 manifest/lockfile 或 override，运行验证。
- `deepseek_timeout_seconds` 这类弃用、未使用或不再影响行为的配置，确认无有效引用后自动清理，不延后给维护者处理。

## 依赖修复执行

依赖修复也遵循一个 Issue 对一个 PR：

1. 为依赖批次创建中文 Issue。
2. 创建仓库外 sibling worktree 和 `fix/agents-audit-deps-<issue-number>` 分支。
3. 执行升级、override 或替换。
4. 重新生成 lockfile。
5. 运行本地验证和严格 e2e 截图验收：能识别全量验证命令时必须全量通过；没有全量命令时运行目标验证、构建或 smoke 验证，并证明既有失败与本修复无关。若仓库存在网页端，必须启动本地网页端，运行 Playwright e2e，并把验收截图保存到当前 `audit_run/e2e-playwright/issue-<issue-number>/`。
6. 创建中文 PR，正文包含 `Closes #<issue-number>`。
7. 本地验证通过后尝试普通合并；不要等待远端检查，不要使用 `gh pr merge --auto`，不要手动关闭 Issue。

## 记录格式

每个依赖组用中文记录：

```text
包名: <name>
告警: #<number1>, #<number2>
生态: npm|pip|cargo|...
最高严重级别: Critical|High|Medium|Low
当前版本: <locked version>
修复版本: <target version>
依赖深度: direct|transitive via X
策略: A|B|C|D|E|dismiss-low-medium|blocked
状态: fixed|dismissed|blocked
本地验证: <命令与结果>
e2e截图: <e2e-playwright/issue-<issue-number>/...png 或不适用原因>
说明: <中文上下文>
```

## 可写凭证和数据库验证

允许使用已有凭证和生产可写连接完成验证，但只允许：

- 创建带 `agents_audit_` 或仓库约定审计前缀的临时测试数据。
- 验证结束后立即清理临时测试数据。
- 保存可回滚证据、清理命令和结果摘要。

禁止修改真实用户数据、执行迁移、删除真实数据、批量更新生产数据或导出敏感数据。触及这些边界时进入 BLOCK。

## 需要决策模板

只有法律/合规、缺必要权限或凭证、不可逆生产操作、真实用户数据修改、无法获得验证环境时，Issue 才使用“需要决策”。正文必须包含：

- 告警来源和编号。
- 当前依赖路径和受影响版本。
- 漏洞影响和项目上下文。
- 可选方案及风险：升级、替换、override、接受风险。
- 推荐决策和需要负责人确认的点。
- 为什么不能自动修复、验证、PR 和合并。
