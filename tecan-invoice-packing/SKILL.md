---
name: tecan-invoice-packing
description: 根据明确提供的帝肯订单 Excel、1 至 2 个帝肯信息 Excel 和空运单 PDF，生成标准进口发票箱单 .xlsx。适用于用户提及帝肯或 Tecan、发票箱单、invoice 或 packing list，需要通过固定 MinerU 服务将 PDF 解析为 Markdown、恢复物流数据并使用内置模板时；即使标准物流锚点缺失也必须交付 Excel 并标记风险。
---

# 帝肯发票箱单

生成一份经过校验的进口发票和箱单工作簿。此技能与智能体无关：任何能读取本文件、运行 Python 且可访问固定 MinerU 服务的智能体（包括 Claude）都可以使用。

要求 Python 3.10 或更高版本；唯一的第三方依赖是 openpyxl。

## 所需输入

要求用户明确说明这是帝肯/Tecan 任务。不要根据文件名、数量、扩展名或表头推断业务流程。

- 一份订单 .xlsx：PN、Order Qty、Amount；Net Price 为可选字段。
- 一份或两份信息 .xlsx：料号、英文品名、原产国，以及净重或参考净重。
- 一份由 MinerU 解析的空运单 PDF。

仅当 PDF 已完成解析时，脚本可以改为读取已有的 MinerU Markdown。不要替换 MinerU；标准锚点缺失时使用脚本内置的候选恢复和可审计回退。

## 运行可移植工作流

1. 若尚未安装依赖，在技能目录中安装唯一的运行时依赖。

~~~bash
python -m pip install -r requirements.txt
~~~

2. MinerU 服务地址已固定为 `http://10.11.0.110:6006/`，不需要设置环境变量、地址、令牌或后端参数。

3. 运行内置生成器。它始终遵循 PDF → MinerU → 持久化 Markdown → 从 Markdown 恢复物流数据 → 生成 Excel 的流程。

~~~bash
python scripts/generate_tecan_invoice_packing.py \
  --order /path/to/order.xlsx \
  --info /path/to/Tecan_配件信息.xlsx \
  --info /path/to/Tecan_设备信息.xlsx \
  --air-waybill /path/to/air-waybill.pdf \
  --output /path/to/deliveries/
~~~

命令会输出一份 JSON 结果。默认只向用户交付其中的 `.xlsx`；生成的 Markdown 和规范 JSON 均作为审计产物，除非用户要求，否则无需交付。

不要因为 `No of Pieces`、`Gross Weight` 或 `KGS` 标准锚点缺失而拒绝生成。脚本会先使用当前项目同类的标准锚点、空运单数据行、提单托盘和德文 `Speditionsauftrag` 规则；随后从 MinerU Markdown 的包装数量、重量单位及合理数值候选恢复。仍无法恢复时，按单票 1 件和订单总净重生成，并把风险写进 JSON 的 `manual_check_fields`、`warnings` 和命令输出的 `logistics_warnings`。

若输出包含 `logistics_warnings`，仍交付 Excel，并说明需要核对的字段。若能从 PDF 页面视觉复核到明确数值，可用下面的可选参数覆盖自动值：

~~~bash
python scripts/generate_tecan_invoice_packing.py ... --pieces 1 --gross-weight 295
~~~

## 校验与异常规则

- 保留源行顺序，不要合并重复的订单 PN 行。
- 在信息工作簿中优先使用 Sheet1；仅当 Sheet1 缺少该 PN 的完整记录时，才使用其他工作表。
- 遇到非法订单行、缺少 PN 匹配、同一文件中的歧义行或两份信息表之间的冲突时停止。跨文件冲突必须由用户明确选择，并使用 `--prefer-info /path/to/chosen-info.xlsx` 重新运行。
- 仅从已持久化的 MinerU Markdown 提取件数和总毛重。支持当前英文空运单、提单和德文 Speditionsauftrag 锚点。
- 物流值优先采用唯一、正数且有明确锚点的候选；标准锚点缺失时继续从 MinerU Markdown 恢复候选，不因该问题停止。
- 末级回退会继续生成 Excel：件数为 1，毛重为订单总净重。必须保留审计警告并在交付时提示用户核对，不能声称其为 PDF 的高置信度值。
- 行净重 = 单位净重 × 订单数量。按净重比例分摊总毛重，保留三位小数，最后一行吸收舍入差额。
- 保留内置双工作表模板；超过 25 个明细时延伸明细行样式。

在诊断校验错误或更改映射前，先阅读 [references/input-contract.md](references/input-contract.md)。

## 已有 Markdown

当已有可信的 MinerU 结果时，只跳过网络请求，仍需持久化并读取该 Markdown：

~~~bash
python scripts/generate_tecan_invoice_packing.py \
  --order /path/to/order.xlsx \
  --info /path/to/info.xlsx \
  --air-waybill-markdown /path/to/mineru-result.md \
  --output /path/to/deliveries/
~~~

使用此模式时，不要声称调用了 MinerU；应说明复用了用户提供的 MinerU Markdown。

## 跨智能体交接

分享整个技能目录，包括 `assets`、`scripts`、`requirements.txt` 和 `references`。不要依赖主机专属工具名、隐藏工作区路径或嵌入式凭据。接收环境只需能访问已固定的 MinerU 内网地址；若网络不可达，脚本会安全报错。
