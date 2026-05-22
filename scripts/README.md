# 需求目录工作流

## 流程

1. 使用 `prd` skill 创建需求 PRD。

   产物会保存到：

   ```text
   tasks/<requirement-slug>/prd.md
   ```

2. 如需实现计划，使用 `plan-feature` 并显式传入 PRD 路径。

   输入：

   ```text
   tasks/<requirement-slug>/prd.md
   ```

   输出：

   ```text
   tasks/<requirement-slug>/plan.md
   ```

3. 使用 `ralph` skill 生成 Ralph 执行用的 `prd.json`。

   可只基于 PRD：

   ```text
   tasks/<requirement-slug>/prd.md
   ```

   也可基于 PRD + plan：

   ```text
   tasks/<requirement-slug>/prd.md
   tasks/<requirement-slug>/plan.md
   ```

   输出：

   ```text
   tasks/<requirement-slug>/prd.json
   ```

4. Ralph 执行过程中会使用同一需求目录下的运行产物：

   ```text
   tasks/<requirement-slug>/progress.txt
   tasks/<requirement-slug>/screenshots/
   tasks/<requirement-slug>/logs/
   ```

5. 覆盖或重置当前产物前，会先快照到：

   ```text
   tasks/<requirement-slug>/history/<timestamp>/
   ```

## 最终运行脚本

```bash
python3 scripts/ralph/ralph.py  --agent codex --prd-json tasks/multi-session-thinking-audit/prd.json --dashboard-port 7331  
```

`--dashboard-port` 可省略，默认从 `7331` 开始；如果端口被占用，会自动使用下一个可用端口。
