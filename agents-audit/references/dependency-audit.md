# 依赖安全审查

依赖审查补充源码审查，用于发现、分类和修复依赖级安全漏洞。依赖告警不得自动 dismiss；无法安全修复时创建“需要决策”中文 Issue 并写入最终报告。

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

原始输出保存到 `logs/raw/`，中文摘要写入 `doc/evidence-register.md`。

## 聚合与优先级

1. 按 package、ecosystem、manifest/lockfile 分组。
2. 按最高严重级别排序：Critical、High、Medium、Low。
3. 判断依赖深度：
   ```bash
   npm ls <package-name> 2>/dev/null | head -20
   ```
4. 检查锁定版本和修复版本。
5. 判断是否存在安全、兼容且可验证的升级路径。

## 修复策略

```text
是否为直接依赖？
├─ 是 → 能否无破坏升级到修复版本？
│       ├─ 能 → 策略 A：直接升级
│       └─ 不能 → 包是否仍维护？
│                 ├─ 是 → 策略 B：主版本升级并处理 breaking changes
│                 └─ 否 → 策略 C：替换为维护中的替代包
└─ 否 → 能否升级父依赖带入修复？
        ├─ 能 → 策略 A：升级父依赖
        └─ 不能 → 策略 D：使用 package manager override
```

策略要求：

- **策略 A：直接升级**。更新 manifest 和 lockfile，运行构建、测试和审计。
- **策略 B：主版本升级**。阅读 changelog 或 migration guide，处理实际 breaking changes，运行完整验证。
- **策略 C：替换依赖**。选择维护活跃且功能等价的替代包，更新调用方，移除旧包，运行完整验证。
- **策略 D：override 传递依赖**。只在父依赖暂无修复时使用，并验证父依赖行为没有破坏。

不得自动 dismiss 告警。若判断漏洞在当前项目上下文不可利用、修复风险高于漏洞风险、或需要业务/安全负责人确认，创建“需要决策”Issue，说明证据、影响、建议选择和验证缺口。

## 依赖修复执行

依赖修复也遵循一个 Issue 对一个 PR：

1. 为依赖批次创建中文 Issue。
2. 创建仓库外 sibling worktree 和 `fix/agents-audit-deps-<issue-number>` 分支。
3. 执行升级、override 或替换。
4. 重新生成 lockfile。
5. 运行构建、测试、包管理器审计和 Dependabot 验证。
6. 创建中文 PR，正文包含 `Closes #<issue-number>`。
7. 通过合并门禁后合并，并验证 Issue 关闭。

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
策略: A|B|C|D|needs-decision
状态: fixed|deferred|needs-decision
验证: <命令与结果>
说明: <中文上下文>
```

## 需要决策模板

当无法安全自动修复时，Issue 必须包含：

- 告警来源和编号。
- 当前依赖路径和受影响版本。
- 漏洞影响和项目上下文。
- 可选方案及风险：升级、替换、override、接受风险。
- 推荐决策和需要负责人确认的点。
- 为什么本流程未自动 dismiss 或自动修复。
