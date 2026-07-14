# Gate 集成与 MCP 路由

## 来源基础

Gate for AI 通过 MCP 和模块化 Skills 给 Agent 提供 CEX、DEX、Wallet、News、Info 能力。README_ZH 描述的核心端点包括：

- `/mcp`：公开行情数据，无需认证，覆盖现货、合约、期权、交割、理财、Alpha 等公开市场数据。
- `/mcp/exchange`：CEX 交易与账户，OAuth2，覆盖现货/合约/钱包/统一账户/理财等私有能力。
- `/mcp/dex`：DEX 钱包与 Swap，Google OAuth，覆盖链上钱包、Swap、代币信息和多链市场数据。
- `/mcp/info`：币种信息、市场快照、技术分析、链上数据、合规检查，无需认证。
- `/mcp/news`：新闻搜索、交易所公告、社交情绪，无需认证。
- `gate-exchange-tradfi`：Gate TradFi 查询和交易，适合 XAU、外汇、商品等传统金融品种；读写操作必须遵守该 skill 的确认规则。

完整文档见 `https://github.com/gate/gate-for-ai/blob/main/README_ZH.md`。

## 基本原则

- K哥分析先要事实层。凡是“当前、现在、最新、实时、资金费率、新闻、情绪、链上、深度”都先查 Gate。
- 当前行情、开单建议、合约计划、持仓处理、反手、止盈止损、加减仓都要先拿 Gate 证据，但证据范围按任务最小化：先查目标标的，只有在横向比较、轮动筛选、跨品种锚定或组合风险审查时才扩展到多标的。
- 优先使用已安装的 Gate skill，因为它们包含 preflight、降级、认证和安全规则。
- 只有在目标 Gate skill 进入 MCP fallback 或本环境直接暴露 MCP 工具时，才直接调用 MCP 工具。
- Gate CLI fallback 只要求如实标注数据来源和边界；不要把 CLI fallback 冒充成 MCP。
- 不要求用户在聊天里粘贴 API Key、Secret、OAuth token、私钥或助记词。
- 读操作可以直接执行；写操作、交易、转账、签名、授权必须由对应 Gate skill 处理并进行明确确认。

## 证据包配方

### 0. 白名单并行面板

只适用于横向比较、轮动筛选、跨品种锚定或组合持仓审查。

建议顺序：

1. 并行查询 BTC、ETH、SOL、XAU、ZEC、DOGE、HYPE 中与任务直接相关的标的；需要全白名单面板时再一次性拉全。
2. 返回统一字段：`symbol`、`price`、`change_24h`、周线/日线/4H/1H 方向、关键支撑阻力、资金费率/深度摘要、`source`、`status`、`notes`。
3. 主 agent 先汇总面板，再分析用户关心标的和跨市场关系。
4. Gate MCP 不可用但 `gate-cli` 可用时，可用 `gate-cli` fallback，并明确标注 `Gate CLI fallback`。

### 1. K线/截图 + 当前交易计划

优先组合：

0. 先获取目标标的的最小必要证据；只有任务明确需要时才补白名单并行面板。
1. `gate-info-research` 的 `trend` 或 `single_coin` 路径，获取市场快照、多周期技术、K线/指标。
2. `gate-exchange-marketanalysis` 的技术/盘口场景，获取深度、资金费率、流动性、滑点或清算线索。
3. 若用户问“为什么涨跌/有没有消息”，加 `gate-news-intel`。

最低证据：现价、24h变化、K线周期、支撑阻力、多周期方向。缺任一关键项时降置信。

### 1.5 历史复盘数据角色

适用于 K哥群消息、历史喊单截图、笔记复盘和规则沉淀。

| 数据角色 | 用途 | 边界 |
|---|---|---|
| 当时可见数据 | 还原当时能看到的大级别性质、4H/1H 结构、量能和同步性 | 只能包含决策节点之前和当时的数据 |
| 决策时未收线 | 保留截点所在 K 线或正在形成的资金费率/指标观察 | 单列为 `partial_at_decision`，只能低置信描述，不得冒充已收线确认 |
| 事后验证数据 | 验证入场、加仓、止盈、失效或观望逻辑后来是否被市场验证 | 只能用于验证，不能倒灌为当时判断理由 |

执行顺序：

1. 先从原始材料识别 `active_symbol`、`context_symbols`、时间、时区、市场类型、图片周期和置信度。顶栏/观察列表币种不能替代活动交易对。
2. 时间窗口不完整时，记录“跳过：时间窗口不足”，不要用当前行情或猜测日期代替。
3. 周期组合按 `multi-timeframe-framework.md` 决定；默认周线/日线/4H/1H，15m/5m 只有任务明确时加入。
4. 图表若只给出 `decision_time`、`active_symbol` 和 `image_timeframe`，但完整横轴起止不清，允许围绕 `decision_time` 主动选取背景窗口、结构窗口和验证窗口；这些时间属于 `replay_window`，不是图片原生事实。横轴未来空白、未来刻度和手绘箭头不计入 `observed_candle_end`。
5. 纯文字聊天截图若能高置信识别币种别名和消息时间戳，且用户明确说明“发言日期就是当天”或直接给出具体日期/时区，允许按“同日文字聊天样本”处理：`decision_time` 来自截图时间，`decision_date_source` 来自用户或线程环境，`image_timeframe` 仍然是不确定；只验证消息前后的背景结构和已发生的部分后续走势。
6. 持仓收益卡样本若能高置信识别 `symbol`、市场类型、方向、杠杆、开仓价、最新价、收益率和持仓状态，允许把这些字段记为图片事实；若外层聊天时间清晰且用户确认当天日期，可围绕 `decision_time` 做同日背景/结构/部分验证。卡面里的 open_price/latest_price/pnl 只用于描述当时暴露和盈亏状态，不参与大级别定性，也不能替代账户持仓证据包。
7. 优先使用直接 MCP 或 Gate skill 暴露的历史 K 线接口，例如 `info_marketdetail_get_kline`（精确 spot/futures 1m-1d）和 `info_markettrend_get_kline`（标准 OHLCV + 指标）。每批结果先校验精确交易对、`market`、市场类型和价格量级；空 `market`、别名歧义或异常量级视为无效，不得进入评分。MCP / skill 路由不可用或无效时，降级到精确交易对的 `gate-cli cex ... candlesticks`，source 写 `Gate CLI fallback (cex candlesticks)`。
   - K线判断集必须满足 `candle_start + interval <= decision_time`；最后一根满足条件的才是 `last_completed_candle`。
   - `candle_start <= decision_time < candle_start + interval` 的记录单列为 `partial_at_decision`。
   - 资金费率、持仓量、技术指标等时间序列同样按时间戳截断；决策后的极端资金费率或指标变化只能进入 `post_decision_validation`。
   - 工具一次返回决策前后数据时，必须先程序化分割再分析；不能只靠阅读时“注意不要倒灌”。
8. 若 `gate-cli cex ... candlesticks` 只能返回最新窗口，覆盖不到目标历史时间，允许最后降级到 Gate 官方公开 REST：`/api/v4/spot/candlesticks?currency_pair=XXX&interval=...&from=...&to=...`。source 写 `Gate official REST fallback (spot candlesticks)`；仍须校验交易对、时间顺序和价格量级。REST 不可用则该样本不计分。
9. `cex ... candlesticks` 的 `7d` / `30d` 只是固定天数分桶，不保证和交易所 UI 的 `周K` / `月K` 起始锚点一致。图片明确显示 `周K` / `月K` 时，不得把 `7d` / `30d` 直接冒充成同一根高周期 K 线；优先保留图片原生高周期事实，或用 1d 数据自行解释背景，并在 notes 写明“CLI fallback 周/月锚点不完全对齐”。
10. 图片标题、活动 OHLC 行或交易所角标若提示“永续/合约”，优先按 futures 取数；浏览器标签和观察列表只能作为市场线索。若只写 `BTC/USDT` 但市场类型不清，允许并行检查 spot/futures 最近一组已收线，再选择更贴近图片的一组，并在 notes 写“市场类型中置信/待确认”。
11. 若样本属于“同日文字聊天样本”或“持仓收益卡样本”，事后验证窗口只能延伸到当前已发生的时间；若任务发生在当天且后续走势尚未完整走出，notes 必须写“部分验证/当日窗口未结束”，不能假装拿到了完整历史结论。
12. 每次调用都记录 `window_id`、`symbol`、`timeframe`、`data_role`、`start_time`、`end_time`、`decision_time`、`last_completed_candle`、`partial_at_decision`、`cutoff_applied`、`source`、`status`、`market_check`、`notes`。
13. 输出时把 Gate 原始数值压缩为结构证据，禁止把具体历史价位写成未来规则。
14. 对“先破低再反弹/先扫高再回落”这类路径判断，事后验证必须记录极值发生顺序；只看同一窗口同时出现新低和新高，不足以证明路径命中。
15. 复盘结果分开输出 `analysis_direction` 与 `trade_qualification`。前者只评价方向/性质证据，后者评价位置、止损、盈亏比和追单风险；不得用一个胜负标签覆盖两者。

### 2. 合约多空计划

优先组合：

0. 新开合约、反手新增敞口和加仓新增敞口只限 BTC、ETH、SOL、XAU、ZEC、DOGE、HYPE。
1. `gate-exchange-marketanalysis`：资金费率、深度、流动性、挤仓/爆仓、基差。
2. `gate-info-research`：技术分析和 K线历史。
3. 用户问自己的持仓/仓位/止盈止损/减仓/平仓/反手时，先执行下面的“账户持仓证据包”，不要先向用户索要持仓。

输出时必须额外写：资金费率拥挤方向、插针风险、强平/止损距离提醒。

### 2.5 账户持仓证据包

适用于“我的持仓怎么办”“要不要减仓/止损/止盈”“帮我处理仓位”“推保护”“平仓/反手吗”等请求。

强制顺序：

1. 先读并遵守目标 Gate skill 的 `SKILL.md` 和 runtime rules；只用其允许的只读命令，不要求用户在聊天里粘贴 API Key、Secret、OAuth token、私钥或助记词。
2. 先查账户侧真实持仓，再做 K哥框架判断。默认路由：
   - 总资产/币种余额/现货或统一账户：`gate-exchange-assets`，常用只读命令包括 `gate-cli cex wallet balance total`、`gate-cli cex spot account get`、`gate-cli cex unified account get`。
   - USDT 永续持仓：`gate-exchange-futures`，先用 `gate-cli cex futures account get` 判断 `position_mode`，再按该 skill 的规则用 `gate-cli cex futures position list`、`gate-cli cex futures position get-dual` 或 `gate-cli cex futures position get` 查询持仓。
   - 现货委托/复杂现货加合约组合：`gate-exchange-spot` 或 `gate-exchange-trading`。
   - TradFi/XAU 持仓：`gate-exchange-tradfi`。
3. 同时补市场侧证据：现价、多周期技术、资金费率、深度/流动性；持仓处理不能只看账户浮盈浮亏。
4. 用户没有说明币种时，先用账户查询找出非零持仓；若有多笔持仓，只列出与问题相关或风险最高的 1-3 笔，并请用户选择要处理哪一笔。
5. 只有在 CLI/MCP 未安装、未认证、权限不足、查询失败，或用户明确说不要查账户时，才问用户补方向、入场价、数量、杠杆、市场类型中的最关键一项。
6. 若账户里是非白名单合约，只能给减仓/止损/平仓类去风险建议；不输出新增敞口计划。

持仓快照最少包含：

| 类型 | 必要字段 |
|---|---|
| 现货/统一账户 | 币种、可用/冻结、估值、账户类型 |
| 合约 | 合约、方向、数量、入场均价、标记/最新价、未实现盈亏、杠杆、保证金模式、强平价、保证金/风险率 |
| 委托/条件单 | 合约/交易对、方向、触发价/委托价、数量、reduce-only/止盈止损含义 |

输出时只展示交易决策必要字段；不要复述无关资产、完整账户分布或敏感标识。

### 3. 新闻驱动和事件归因

用 `gate-news-intel`，事实和社区观点分开：

- 事实：新闻、公告、交易所事件、时间线。
- 社区：X/UGC/Reddit/YouTube/情绪指数，必须标注来源类型。
- 交易结论只能说“可能影响哪类结构”，不能直接把新闻当买卖信号。

### 4. DEX/链上代币

优先组合：

1. `gate-dex-market`：DEX K线、流动性、交易统计、代币信息、风险审计。
2. `gate-info-risk`：合约/代币安全、税费、持币集中度。
3. `gate-info-web3`：地址、聪明钱、链上活动、TVL。

低流动性、未审计、持币集中、税费异常时，默认不给激进入场计划。

### 5. XAU / TradFi 黄金计划

优先组合：

1. `gate-exchange-tradfi`：查询 XAU/XAUUSD/XAUTUSDT 可用品种、ticker、K线、合约规格、最小下单量和交易限制。
2. `gate-news-intel`：宏观、美元、美债、地缘、央行增持相关事件。
3. `gate-info-research` 或可用公开行情：辅助检查与 BTC、ETH、美股的风险偏好联动。

输出时必须额外写：美元/美债线索、宏观叙事是否支持、交易时段/合约规格是否明确、是否作为加密仓位对冲。若用户要求真实下单，路由 `gate-exchange-tradfi` 并二次确认。

### 6. DOGE / 大市值情绪资产

优先组合：

1. `gate-info-research`：DOGE 市场快照、多周期技术、K线。
2. `gate-exchange-marketanalysis`：资金费率、深度、流动性、滑点、挤仓风险。
3. `gate-news-intel`：社交情绪、交易所公告、突发催化。

输出时必须额外写：BTC 是否支持、DOGE/BTC 或相对强弱、社交情绪是否拥挤、资金费率是否过热。DOGE 在 K哥原始材料中覆盖少，默认置信度下调一档。

### 6.5 HYPE / 高 beta 热门主流山寨

优先组合：

1. `gate-info-research`：HYPE 市场快照、多周期技术、K线。
2. `gate-exchange-marketanalysis`：资金费率、深度、流动性、滑点、挤仓风险。
3. `gate-news-intel`：题材热度、交易所公告、突发催化。

输出时必须额外写：BTC 是否支持、HYPE 与 ETH/SOL 的相对强弱、资金费率和深度是否过热、是否只是短线情绪扩散。HYPE 在 K哥原始材料中覆盖相对少，默认置信度下调一档。

## 直接 MCP fallback 工具提示

如果 Gate skill 指示走 legacy MCP fallback，常见只读工具包括：

- Info：`info_marketsnapshot_get_market_snapshot`
- Info：`info_marketdetail_get_kline`
- Info：`info_markettrend_get_kline`
- Info：`info_markettrend_get_indicator_history`
- Info：`info_markettrend_get_technical_analysis`
- Info：`info_coin_get_coin_info`
- News：`news_feed_search_news`
- News：`news_feed_get_social_sentiment`

只调用目标 Gate skill 明确列出的 MCP 工具，不因为工具列表存在就越权调用。

## 数据合成标准

| 数据 | 用途 | 输出要求 |
|---|---|---|
| 市场快照 | 现价、涨跌、成交量、市值、情绪 | 写入“Gate 数据摘要” |
| K线/指标 | 支撑阻力、RSI、MACD、均线、多周期信号 | 写入“技术证据” |
| 深度/资金费率 | 拥挤交易、流动性和插针风险 | 写入“合约/盘口证据” |
| 新闻/公告 | 解释异动、识别催化 | 与社区观点分开 |
| 链上/风险 | 安全性、持币集中、聪明钱 | 影响是否给交易计划 |
| TradFi/XAU | 黄金价格、合约规格、美元/美债/宏观线索 | 写入“XAU/宏观证据” |

## 降级口径

- 公开行情成功、新闻失败：继续分析，新闻部分写“暂无 Gate News 数据”。
- 技术数据失败、只有新闻：不能给高置信交易计划，只能给事件影响和需要观察的技术触发。
- Gate 全部不可用：明确“本次没有 Gate 实时数据”，基于截图/用户数据低置信分析。
- `info markettrend get-kline` 空集但 `cex ... candlesticks` 成功：继续复盘，但明确这是 `Gate CLI fallback (cex candlesticks)`，并说明缺少资金费率/持仓量等补充维度。
- Info 返回空 `market`、别名歧义或价格量级异常：废弃整批结果，改用精确交易对 CEX 路由；不得因为命令退出码为 0 就标记验证成功。
- CLI 最新窗口覆盖不到目标历史时间，但 Gate 官方 REST 成功：继续复盘，source 写 `Gate official REST fallback`；若 REST 也失败，该样本标记“不计分：历史窗口不可得”。
- 用户要求继续但数据缺失：给“条件清单”，例如“等 Gate 可用后先确认 X/Y/Z”。
