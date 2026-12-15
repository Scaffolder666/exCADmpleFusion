# P0-A + P0-B 合并覆盖率（2026-12-15）

只读分析，没有重跑 Blender，也没有重跑任何重建。
逐个零件的结果在 `combined_coverage.json`（只有名称和评级）。

- **P0-A**：Boolean 分解，基准 v14。
- **P0-B**：基于特征的 Extrude，留出测试（`holdout_results.json`）。
- 两者评级标准相同：exact = 偏差 ≤ 0.5% 且体积误差 ≤ 1%；close = 偏差 ≤ 3% 且体积误差 ≤ 5%。

## 数据来源与名称匹配

| 来源 | 零件数 | P0-A 结果取自 |
|---|---|---|
| real | 97 | `v14/real/results.json` |
| v8 | 28 | `v14_v8.log`（该次运行中断，没有 results.json） |
| spider | 7 | `v14/spider/results.json` |
| 合计 | **132** | |

- 名称按 STEP 文件名（去掉 `.step`）与 P0-A 的 `name` 完全一致匹配，没有模糊匹配。
- real/parts 有 100 个 STEP，去掉 3 个开发零件是 97 个；bench_v8 有 29 个，去掉 V27 是 28 个。
  所以是 97 + 28 + 7，不是 96 + 29。总数 132 不变。

## 数据缺口

- **V34_Kegelrad1、V38_Welle、V40_Kurvenscheibe 在 v14 中没有运行**，表中记为 "not run"，不猜评级。
- 旧版 v13 有它们的结果（V34 失败、V38 exact、V40 失败），但没有计入。
- 若 V38 在 v14 中也是 exact，"任一 exact" 会从 51 变成 52。
- `nocap/` 不限步数的重跑：10 个零件中有 6 个从 failed 变成 wrong，没有一个变成 exact 或 close。计数只用 v14。
- P0-A 的 53 个 failed 中，33 个是超过 80 步操作上限。

## 1. 以 exact 为成功

| | 数量 |
|---|---|
| 只有 P0-B exact | 5 |
| 只有 P0-A exact | 24 |
| 两者都 exact | 22 |
| **任一 exact（合并覆盖）** | **51 / 132（39%）** |
| 都不是 exact | 81 |

单独看：P0-B 27 个，P0-A 46 个。

## 2. 以 exact 或 close 为成功

| | 数量 |
|---|---|
| 只有 P0-B | 5 |
| 只有 P0-A | 24 |
| 两者都成功 | 25 |
| **任一成功** | **54 / 132（41%）** |
| 都不成功 | 78 |

单独看：P0-B 30 个，P0-A 49 个。

## 3. P0-B 不识别的 99 个零件

| P0-A 结果 | 数量 |
|---|---|
| exact | 22 |
| close | 2 |
| wrong | 21 |
| failed | 52 |
| not run | 2（V34、V40） |

- P0-A 能补上 **24 个**（22 exact + 2 close）。
- 两种方法都不行的有 **75 个**，其中 2 个是 P0-A 没运行，确认的是 73 个。

两者都不行的 75 个，按 P0-B 拒绝原因和来源：

| 拒绝原因 | real | v8 | spider | 合计 |
|---|---|---|---|---|
| 不是单方向拉伸 | 22 | 22 | 7 | 51 |
| 多层台阶 | 14 | 1 | 0 | 15 |
| 截面有洞 | 8 | 0 | 0 | 8 |
| 轮廓无法识别 | 1 | 0 | 0 | 1 |
| 合计 | 45 | 23 | 7 | 75 |

P0-A 补上的 24 个，主要是"截面有洞"（14 个）。
另有"不是单方向拉伸" 7 个、"多层台阶" 3 个。

## 4. 两者结果不一致的零件（P0-B 已识别的 33 个）

| 零件 | P0-B | P0-A |
|---|---|---|
| R_56458_c027ed41_0004 | exact（trace） | wrong |
| S_48220_87941c4e_25 | exact（trace） | wrong |
| S_55574_19c6c72e_1 | exact（trace） | wrong |
| R_30384_95e72fc2_0000 | exact（trace） | failed |
| R_102293_5d04e48d_0000 | exact（trace） | close |
| S_133472_33ff6773_1 | close（segment） | exact |
| S_51432_5a098ae6_4 | close（segment） | exact |
| V38_Welle | close（segment） | not run |

- 没有 "P0-B wrong 而 P0-A exact" 的零件。P0-B 的 3 个 wrong，P0-A 也是 wrong。
- P0-B 的 trace 能做出 P0-A 做错或做不出的 5 个零件。
- P0-B 的 2 个 close 是细圆棒分段不够，P0-A 在这两个上是 exact。

## 结论

- 合并后 exact 覆盖 51 / 132，比 P0-A 单独多 5 个，比 P0-B 单独多 24 个。
- 大部分零件（约 57%）两种方法都做不出，主要是"不是单方向拉伸"的零件。

## 修复两个通用问题之后

用 `holdout_results_after_fixes.json` 重算，P0-A 不变（v14）。逐个零件的结果在 `combined_coverage_after_fixes.json`。

| 以 exact 为成功 | 修复前 | 修复后 |
|---|---|---|
| 只有 P0-B exact | 5 | 8 |
| 只有 P0-A exact | 24 | 22 |
| 两者都 exact | 22 | 24 |
| **任一 exact** | **51（39%）** | **54（41%）** |
| 都不是 exact | 81 | 78 |

- 以 exact 或 close 为成功：任一方法 56 个（42%），修复前 54 个。
- P0-B 识别不了的 99 个零件没有变化：P0-A 能覆盖其中 24 个，75 个两种方法都不行。要提高覆盖率，得靠阶段 2（回转）和后面的方法。
