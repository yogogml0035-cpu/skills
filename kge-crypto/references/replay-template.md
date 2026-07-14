# 无锚点复盘协议

## 目标

历史复盘只回答两件事：当时的方向/性质判断有没有证据，以及当时的位置、止损和盈亏比是否让交易合格。节点后的走势只能验证判断，不能补造当时理由。

## 1. 样本分流

| `sample_type` | 最低证据 | 允许动作 | 禁止动作 |
|---|---|---|---|
| `chart` | 清晰 `active_symbol`、周期、结构和可复原时点 | 历史窗口复原 | 用顶栏币种或未来空白轴补字段 |
| `mixed_chart_chat` | 原始图表 + 同一语境的原始聊天/转录 | 图表供事实，文字供时点和动作 | 用文字覆盖图表事实 |
| `same_day_text_chat` | 消息时间 + 用户给定日期/时区 + 明确文本标的 | 同日背景和部分验证 | 编造图片周期或完整后验 |
| `position_card` | 卡面交易对、方向、杠杆、价格/收益状态 | 记录卡面暴露，做同日部分验证 | 把卡面当结构图或账户全量快照 |
| `text_minutes` | 有原始文字，但无行情横轴 | 提炼判断链和方法论候选 | 构造历史窗口 |
| `derived_summary_only` | 只有 AI 摘要 | 列待核验命题 | 当原话、独立计票或写入核心规则 |
| `missing_attachment` | 正文只有不可访问的附件引用 | 仅报告证据缺口 | 沿用旧图片结论、识别币种/周期、拉 Gate 或提炼规则 |

关键字段不足时必须停在低置信样本：`active_symbol` 或明确文本交易对、`decision_time/date`、`timezone`、`timeframe`、`replay_window`。

附件缺失样本固定输出：

```text
sample_type: missing_attachment
confidence: 不可验证
missing_evidence: [缺失附件]
allowed_actions: 仅报告证据缺口
Gate: 跳过（附件缺失，无法确认交易对、周期与时间窗口）
可迁移规则: 无（当前文件不可独立计票）
```

旧记录提到的币种、观点或规则只能被列为“未验证旧主张”。只有其他可访问、独立的原始证据支持时，才能以那个真实来源另行提炼，不能算回缺失文件。

## 2. 视觉与时间字段

视觉角色：

- `active_symbol`：活动 OHLC 行、选中标签、图表标题或大号收益卡标题确认的标的。
- `context_symbols`：顶栏、观察列表、浏览器标签、侧栏出现的币种；不触发独立 Gate 拉数。
- `primary_symbol`：真正带入场、止损或加仓动作的标的。
- `anchor_symbol`：只提供同步、相对强弱或触发条件的锚币。

时间字段必须分开：

- `decision_time`：观点或动作发生时点。
- `cursor_candle_time`：光标/OHLC 对应的单根 K 线时间。
- `visible_axis_range`：画布可见刻度，不代表都有 K 线。
- `observed_candle_end`：最后一根实际绘制 K 线的结束边界。
- `replay_window`：复盘主动选择的背景、结构和验证窗口。

未来日期刻度、右侧空白画布和手绘箭头属于预测层，不能延长 `observed_candle_end`。用户补充的日期、时区和市场类型必须标注为“用户补充元数据”。

## 3. Gate 机械截点

历史拉数前先校验精确交易对、市场类型、价格量级、时区和周期；空 `market`、别名歧义或异常价格量级使整批结果无效。

```text
last_completed_candle = max(candle where candle_start + interval <= decision_time)
partial_at_decision   = candle where candle_start <= decision_time < candle_start + interval
cutoff_applied        = yes
```

- `last_completed_candle` 才能进入收线结构判断。
- `partial_at_decision` 单列，只作低置信实时观察。
- 资金费率、持仓量和指标历史也按 `decision_time` 分割。
- 事后部分统一进入 `post_decision_validation`。
- 若工具不能程序化分割，降级样本；不能靠肉眼挑选“看起来属于当时”的数据。
- `7d` / `30d` 固定桶不能冒充交易所原生周K/月K。

每次历史数据调用至少记录：

| symbol | timeframe | decision_time | last_completed_candle | partial_at_decision | cutoff_applied | source | market_check | notes |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  | yes/no/skipped |  |  |  |

MCP 不可用但精确交易对的 Gate CLI 可用时，可以 fallback，`source` 必须写 `Gate CLI fallback`。全部历史数据不可得时写明缺口，不伪造数值。

## 4. 决策节点与双轴评分

同一素材有多条消息时，先按时间记录节点，不能压成一句“当时看多/看空”。

| node_time | symbol_role | action | still_valid_at_cutoff |
|---|---|---|---|
|  | primary/anchor | entry/stop/add/reduce/wait/condition | yes/no |

评分必须分开：

- `analysis_direction`：`成立 / 部分成立 / 不成立 / 不可验证`，只评价方向和行情性质的证据。
- `trade_qualification`：`合格 / 只适合头仓 / 不合格 / 不可验证`，只评价位置、止损、盈亏比、追单和杠杆风险。

后来方向兑现不能证明当时追单合格；后来止损也不能自动否定一笔风险受限的合理试错。

## 5. 路径与规则提炼

- “先扫低再反弹/先扫高再回落”必须记录极值顺序；窗口里同时出现高低点不等于路径命中。
- 只沉淀相对结构：前高/前低、支撑阻力互换、区间边界、实体收复、反抽不过、回踩不破、近止损和时间撤单。
- 不沉淀具体日期、消息时间、固定价位、收益率、杠杆倍数、仓位层数、箭头路径或事后最高最低点。
- 背离、斐波那契、插针、楔形、资金费率和宏观叙事只能增加或降低证据权重，不能独立生成开仓规则。
- 单一样本只生成候选规则；核心规则必须有多个独立来源或明确验证记录。

## 6. 输出

使用 `SKILL.md` 中的“历史交易决策证据审计报告”。每个字段都要出现；未知时写“未知/不适用/跳过（原因）”，不要省略。输出前执行 `anti-anchor-checklist.md`。
