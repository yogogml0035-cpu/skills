<div align="center">

# K哥 Crypto

> *「复盘不是看后来涨没涨，而是还原当时到底看得见什么。」*

[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-kge--crypto-blueviolet)](SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**把截图、群聊和 Gate 数据还原到决策时点，再分别审计方向判断与交易资格。**

[看效果](#效果示例) · [快速开始](#快速开始) · [触发方式](#触发方式) · [安全边界](#安全边界) · [验证](#验证与测试)

</div>

---

## 它解决什么问题

历史交易最容易被后来走势污染：未收完的 K 线被当成当时已经确认，次日资金费率被写回入场理由，顶栏币种被误认成活动图表，甚至缺失附件里的旧结论继续流传。

K哥 Crypto 先锁定证据和决策时点，再做行情判断。它把“方向后来走对”与“当时这单值得做”拆成两个结论，缺证据时宁可降级，也不补猜历史。

这套方法沉淀自 [190 篇原始转录与 3373 张远程截图的来源分层记录](references/rule-evolution-log.md)，但公开 Skill 不依赖本地原始语料目录。

## 效果示例

三个最容易静默出错的场景已经做成可查看的验收快照：

- [附件缺失：不继承旧图片结论](examples/regression/08.md)
- [活动图表与未来空白轴分离](examples/regression/09.md)
- [未收4H与事后资金费率机械截断](examples/regression/11.md)

决策截点报告会明确留下这些字段：

```text
last_completed_candle: 决策前最后一根完整收盘的4H K线
partial_at_decision: 决策所在、尚未完成的4H K线
cutoff_applied: yes
post_decision_validation: 次日极端资金费率只进入事后验证
analysis_direction: 不可验证 / 成立 / 部分成立 / 不成立
trade_qualification: 不可验证 / 合格 / 只适合头仓 / 不合格
```

## 快速开始

```bash
npx skills add yogogml0035-cpu/skills --skill kge-crypto -g -y
```

安装后对 Agent 说：

```text
使用 $kge-crypto 复盘这组聊天和K线截图。先还原决策时点，只用当时已收线数据，并分别判断方向依据和交易资格。
```

纯截图分流和方法论复盘不需要 API Key。当前行情需要可用的 Gate 公共行情能力；账户持仓查询需要用户自行完成 Gate 认证，Skill 不会要求在聊天中粘贴凭据。

## 触发方式

- “用 K 哥框架看看现在 BTC 能不能开多。”
- “这张K线图的活动交易对和周期是什么？”
- “我的 ETH 持仓要不要减仓或推保护？”
- “复盘这组群聊，不要用后来行情倒推。”
- “这根4H还没收，哪些数据当时能用？”
- “方向看对了，但当时追空到底合不合格？”
- “附件找不到了，还能不能从旧记录提炼规则？”

## 它会交付什么

| 场景 | 交付物 |
|---|---|
| 当前行情 | Gate 数据摘要、级别与性质、五闸门、条件化计划和不交易条件 |
| 持仓处理 | 只读持仓快照、风险判断、减仓/止损/推保护条件 |
| 历史复盘 | 决策证据审计报告、机械截点、双轴评分和事后验证 |
| 截图识别 | `active_symbol` / `context_symbols`、五层时间字段和证据置信度 |
| 规则提炼 | 可迁移相对结构、禁止外推项和来源层级 |

## 它和普通加密分析 Skill 有什么不同

| 维度 | 常见做法 | K哥 Crypto |
|---|---|---|
| 历史数据 | 展示完整后验走势 | 先按 `decision_time` 机械截断 |
| 截图币种 | OCR 扫到什么就分析什么 | 活动图表与顶栏/观察列表分角色 |
| 未收K线 | 和已收线一起解释 | 单列 `partial_at_decision` |
| 结果评价 | 后来涨跌决定对错 | `analysis_direction` 与 `trade_qualification` 分开 |
| 缺失附件 | 沿用旧摘要或猜测 | fail-closed，只报告证据缺口 |
| 最终产物 | 一段行情观点 | 字段完整、可验收的证据审计报告 |

## 安全边界

- 默认只读分析，不直接下单、平仓、撤单、转账、Swap、授权或签名。
- 真实交易必须路由到对应 Gate 交易 Skill，并重新获得明确确认。
- 不承诺收益，不提供无止损喊单，不鼓励梭哈、重仓或固定高杠杆。
- 不要求用户发送 API Key、Secret、OAuth token、cookie、私钥或助记词。
- 时间、交易对、周期或市场无法可靠确认时，停止历史拉数并说明缺口。
- 本 Skill 是研究与教育工具，不代替适用于用户所在地的持牌投资建议。

## 文件结构

```text
kge-crypto/
├── SKILL.md                  # 精简控制面、硬闸门和强制报告
├── README.md                 # 安装、示例和安全边界
├── test-prompts.json         # 11个验收场景及字符串断言
├── scripts/check_outputs.py  # 零依赖输出检查器
├── examples/regression/      # 11个验收契约快照
├── agents/openai.yaml        # OpenAI/Codex 展示配置
└── references/               # 方法论、Gate路由、品种规则与来源记录
```

## 验证与测试

检查仓库内 11 个验收契约：

```bash
python scripts/check_outputs.py --require-all
```

检查某几个真实运行输出：

```bash
python scripts/check_outputs.py --ids 8 9 11
```

运行时输出按 `01.md` 到 `11.md` 保存到 `examples/regression/`，再执行检查器。仓库自带文件是**验收契约快照**，用于固定红线和报告字段，不冒充市场回测成绩；真实 Agent 回归时应使用同名运行产物覆盖后再验收。

## 致谢

- [Gate for AI](https://github.com/gate/gate-for-ai)：市场数据、账户与交易能力路由。
- K哥原始转录与图表材料：用于提炼交易框架；公开 Skill 只发布规则化结果，不发布私人语料路径。

## License

[MIT](LICENSE)

---

<div align="center">

*先锁证据，再判方向；先看交易资格，再谈动作。*

</div>
