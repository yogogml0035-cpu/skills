# 输入约定

## 源工作簿

| 输入 | 必需字段 | 规则 |
| --- | --- | --- |
| 订单 Excel | PN、Order Qty、Amount | 只读取第一个工作表。Net Price 为可选字段；缺失时按 Amount / Order Qty 计算。 |
| 信息 Excel | 料号、英文品名、原产国、净重或参考净重 | 检查全部工作表。每个 PN 优先使用 Sheet1，后续工作表仅作为回退。 |
| 空运单 PDF | 可由 MinerU 解析的物流文件 | 通过固定 MinerU 服务解析，持久化 Markdown，再从 Markdown 提取物流数据。 |

只接受 `.xlsx` 源工作簿。订单中的所有金额单元格必须使用同一币种；脚本会识别普通数字、带币种文本的数字和币种数字格式。

## 输出映射

`assets/Tecan_进口_发票箱单_空运.xlsx` 是输出模板。除非用户要求新布局，否则不要用新设计的工作簿替换它。

| 工作表 | 行 / 列 | 映射 |
| --- | --- | --- |
| Customs invoice | 明细从第 33 行开始：B、C、D、F、G、H、I | 序号、PN、英文品名、数量、原产国、单价、金额 |
| Customs invoice | H24、I24；E/H/I 合计行 | 币种标签和总金额 |
| Packing List | 明细从第 33 行开始：B、C、D、F、G、H | 序号、PN、英文品名、数量、行净重、分摊毛重 |
| Packing List | D/G 的第 68–70 行 | 总件数、总净重、总毛重 |

模板包含 25 行已设置样式的明细。每多一项就在第 58 行插入一行，复制前一明细行样式，并以相同数量下移合计行。

## 物流数据提取

优先接受唯一、正数且无歧义的值：

- 英文空运单：No of Pieces RCP 和 Gross Weight。
- 提单：PALLETS 件数和 KGS 重量，按唯一行求和。
- 德文 Speditionsauftrag：Anzahl / EW-Pal / Pal / Europalette 为件数，Gewicht kg 为毛重。

尺寸、体积、计费重量、箱号、跟踪号或附近任意数字不能作为标准提取值。标准锚点缺失时，脚本会排除尺寸、长编号、年份和明显超出订单总净重合理范围的数字，再从剩余的重量/数值候选中选择最大值；该路径必须写入高风险审计提示。

## 安全失败行为

- 信息冲突需要显式指定 `--prefer-info`；不要静默选取第一个文件。
- 不因物流标准锚点缺失或歧义拒绝生成。先从 MinerU Markdown 的包装数量、带重量单位及合理数值候选恢复；仍失败时以单票 1 件和订单总净重作为末级回退，照常写出 Excel，并在 canonical JSON 的 `manual_check_fields`、`warnings` 和结果的 `logistics_warnings` 中标记高风险。
- 若订单 PN 未取自 Sheet1，报告实际使用的回退工作表。
