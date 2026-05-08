# 依赖安全审查

本文件用于发现、分类和修复依赖级安全漏洞。它补充 `review-strategy.md` 的源码审查。

## Step 1: 获取告警

### GitHub Dependabot alerts（优先）

```bash
gh api repos/<owner>/<repo>/dependabot/alerts \
  --jq '.[] | select(.state=="open") | {number, severity: .security_vulnerability.severity, package: .dependency.package.name, ecosystem: .dependency.package.ecosystem, summary: .security_advisory.summary, ghsa: .security_advisory.ghsa_id, patched: .security_vulnerability.first_patched_version.identifier, manifest: .dependency.manifest_path}' \
  | cat
```

Dependabot 是首选，因为它跟踪 advisory 状态和 dismissal。

### 本地审计（补充）

按仓库包管理器选择：

```bash
npm audit --json
pnpm audit --json
yarn npm audit --json
pip-audit -f json
cargo audit --json
```

本地审计用于补充，不替代 Dependabot。

## Step 2: 聚合与优先级

1. **按 package 分组**：同一包的多个 alert 一起分析。
2. **按最高严重级别排序**：
   - Critical：立即修复。
   - High：本次修复。
   - Medium：若修复路径清晰则本次修复，否则创建 Issue。
   - Low：可记录或与相关修复合并。
3. **判断依赖深度**：
   ```bash
   npm ls <package-name> 2>/dev/null | head -20
   ```
4. **检查锁定版本**：
   ```bash
   jq '.packages | to_entries[] | select(.key | contains("<package-name>")) | {key, version: .value.version}' package-lock.json
   ```

## Step 3: 选择修复策略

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

### 策略 A：直接升级

```bash
npm install <package>@<patched-version> --save
npm install <parent-package>@<latest> --save
npm audit fix
```

验证：

```bash
npm ls <package-name>
npm run build
npm test
```

### 策略 B：主版本升级

1. 阅读 changelog 或 migration guide。
2. 识别当前代码实际使用到的 breaking changes。
3. 更新调用方。
4. 运行完整构建与测试。

### 策略 C：替换依赖

1. 选择维护活跃且功能等价的替代包。
2. 更新 import 和调用方。
3. 移除旧包。
4. 运行完整构建与测试。

### 策略 D：Override 传递依赖

当父依赖尚未发布修复时，在 `package.json` 中使用 overrides：

```json
{
  "overrides": {
    "<vulnerable-package>": "<patched-version>"
  }
}
```

针对特定父依赖：

```json
{
  "overrides": {
    "<parent-package>": {
      "<vulnerable-package>": "<patched-version>"
    }
  }
}
```

应用后：

```bash
rm -rf node_modules package-lock.json
npm install
npm ls <vulnerable-package>
npm run build
npm test
```

Override 可能破坏父依赖，必须充分验证。

### 策略 E：带理由 dismiss

只有确认漏洞在本项目上下文不可利用时才考虑 dismiss，例如仅构建期使用且输入完全可信。

```bash
gh api repos/<owner>/<repo>/dependabot/alerts/<number> \
  -X PATCH \
  -f state=dismissed \
  -f dismissed_reason="not_used" \
  -f dismissed_comment="<中文说明为什么在本项目上下文不可利用>"
```

不要在没有用户明确批准的情况下 dismiss Critical 或 High alert。

## Step 4: 执行依赖修复

依赖修复也遵循 `worktree-fix.md`：

1. 为依赖批次创建单独 Issue。
2. 创建隔离 worktree 与分支：
   ```bash
   remote=origin
   default_branch=$(git remote show "$remote" | sed -n '/HEAD branch/s/.*: //p')
   git worktree add ../<repo>-agents-audit-plan-dep-fix-<issue-number> -b fix/agents-audit-plan-deps-<issue-number> "$remote/$default_branch"
   cd ../<repo>-agents-audit-plan-dep-fix-<issue-number>
   ```
3. 执行升级、override 或替换。
4. 重新生成 lockfile。
5. 验证构建和测试。
6. 提交中文摘要：
   ```bash
   git add package.json package-lock.json
   git commit -m 'fix(deps): 升级存在漏洞的依赖

   Closes #<issue-number>'
   ```
7. 创建中文 PR。

## Step 5: 验证解决

合并后检查 Dependabot open alerts：

```bash
gh api repos/<owner>/<repo>/dependabot/alerts \
  --jq '[.[] | select(.state=="open")] | length'
```

同时重新运行适用的本地审计命令。

## 记录格式

每个依赖组用中文记录：

```text
包名: <name>
告警: #<number1>, #<number2>
最高严重级别: Critical|High|Medium|Low
当前版本: <locked version>
修复版本: <target version>
依赖深度: direct|transitive via X
策略: A|B|C|D|E
状态: fixed|dismissed|deferred
说明: <中文上下文>
```

## 常见模式

| 包类型 | 常见修复 |
|---|---|
| 直接 devDependency | 通常可升级到 latest，运行时风险较低 |
| 直接生产依赖 | 仔细读 changelog，可能需要代码改动 |
| 深层传递依赖 | 使用 override，或升级最近的直接父依赖 |
| 不维护依赖 | 替换为维护中的 fork 或替代包 |
| 仅构建期漏洞 | 若输入可信，可能可 dismiss，但 Critical/High 必须经用户批准 |
