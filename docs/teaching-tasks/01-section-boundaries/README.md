# exCAMple 任务 01｜一组做完，再换小节

**给编程 AI 的工作单 · 范围为 Studio 本地规则分段 · 待 Shuo 确认后实施**

拿到这份文件，先用本目录的模拟数据复现第 1 节。回报分支、现有改动冲突、复现结果、拟改文件和测试。无需提出教学理论、替代设计或新功能。Shuo 确认范围后再改代码。若他转交时已明确批准本单，可在告知开工范围后按单实施。未经另行同意不提交、不推送、不部署。

## 1. 要解决的一个问题

建筑临摹时，老师可以让学生先画完整的一跨窗，再把同样的构成带到下一跨。把这条原则用到建模教程中，**在学生完成一整组可比较的构件时结束一节**。第一组在后面可以当参照。先把小节分清楚，本单不做视觉提示。上一份计划中的 V4 视觉原型是独立任务，不与本单捆绑。

在历史 V8 录制样本中，左侧第二组依次包含火花塞、护套、排气支管、法兰和两颗螺栓。旧规则在第一颗螺栓后结束小节，学生开始下一节时，还在补上一组的最后一颗螺栓。

| 录制操作，含首尾 | 原来的小节 | 改后的小节 |
|---|---|---|
| 66–83 | 第二组前五件 | 第二组六件，66–86 |
| 84–86 | 被放到了 84–97 这一节的开头 | 留在第二组结尾 |
| 87–107 | 第三组被切在 97 和 98 之间 | 第三组六件，87–107 |

**范围限制。** 这是连续重复的几何构件组合，不声称它们构成独立的机械总成。保留顺序和全部操作。不要因第一组已教完而跳过后续操作，或撤掉新手的工具引导。

## 2. 复现场景与代码入口

**直接使用本目录的数据，不需要下载交接包。**

| 文件 | 用处 |
|---|---|
| [parts.json](./parts.json) | 129 个模拟零件，保留 V8 样本的各零件操作数和两段重复组合的排列。名称、尺寸和坐标均为构造数据 |
| [expected.json](./expected.json) | 修改前与目标章界、节界、重复组的起点、长度和操作范围 |
| [small-cases.json](./small-cases.json) | 9 个小样本，含正例、反例和应原样回退的情形 |

从仓库根目录运行以下只读检查。实施前两行应显示 `baseline`。实施后应显示 `expected`。

```bash
node <<'JS'
const assert = require('node:assert/strict')
const base = './docs/teaching-tasks/01-section-boundaries/'
const parts = require(base + 'parts.json')
const expected = require(base + 'expected.json')
const assets = './blender_native_tutorial/tools/workflow/viewer/assets/'
const { byRule } = require(assets + 'grouping.js')
const { partTitle } = require(assets + 'emphasis.js')
const { assemblies } = byRule(parts, partTitle)
const sizes = new Map(parts.map(p => [p.name, p.steps]))
for (const [key, spans] of [
  ['chapterEnds', assemblies],
  ['sectionEnds', assemblies.flatMap(a => a.sections)]
]) {
  assert.deepEqual(spans.flatMap(r => r.parts), parts.map(p => p.name))
  let n = 0
  const ends = spans.map(r => n += r.parts.reduce((s, id) => s + sizes.get(id), 0))
  const tag = ['baseline', 'expected'].find(k => JSON.stringify(ends) === JSON.stringify(expected[k][key]))
  assert.ok(tag, key + ' ' + JSON.stringify(ends))
  console.log(key, tag, ends.join(','))
}
JS
```

### 分支与文件

- 仓库 [Scaffolder666/exCADmpleFusion](https://github.com/Scaffolder666/exCADmpleFusion)，分支 `history-based-studio`。核对基线 [3173659d](https://github.com/Scaffolder666/exCADmpleFusion/tree/3173659d19fdbfcf61de4809bc3d1b3af30ae205)。先读当前 `AGENTS.md`。工作根目录为 `blender_native_tutorial/tools/workflow/viewer/`。
- [index.html 中的 partsSummary 和 applyAssemblies](https://github.com/Scaffolder666/exCADmpleFusion/blob/3173659d19fdbfcf61de4809bc3d1b3af30ae205/blender_native_tutorial/tools/workflow/viewer/index.html#L585-L627) 提供零件摘要和落地到操作的逻辑。[groupParts、groupByRule 和 groupNow](https://github.com/Scaffolder666/exCADmpleFusion/blob/3173659d19fdbfcf61de4809bc3d1b3af30ae205/blender_native_tutorial/tools/workflow/viewer/index.html#L1728-L1762) 区分本地规则、缓存和后到的 AI 分组。
- 计划改 [assets/grouping.js](https://github.com/Scaffolder666/exCADmpleFusion/blob/3173659d19fdbfcf61de4809bc3d1b3af30ae205/blender_native_tutorial/tools/workflow/viewer/assets/grouping.js) 和 `tests/grouping.test.js`。允许在 `index.html` 的 `groupByRule` 调用处加只读适用性检查。不要在 `applyAssemblies` 里强行改结果。
- 用 `parts.json` 直接调用原 `Grouping.byRule(parts, Emphasis.partTitle)`。每节的 `parts` 按输入表对应 `steps` 累加，得到本节结束操作号。对照 `expected.json` 中 `baseline`。比较的是全程累计的操作号，从 1 起算。不能把它当作数组索引、`rec` 或 `recorded.seq`。
- 如本地另有同版 V8 录制数据，可额外核验 `partsSummary(m) → byRule → applyAssemblies(m, asm)`。模拟数据足够完成分段测试。真实几何、历史录制文件和压缩包留在仓库外。

**原始 V8 样本的本地核验**　旧规则在八组内各切了一次。把本单指定的目标分段传给现有 `applyAssemblies`，可以保持 468 条操作及顺序、7 章和 28 节。自动识别及新分段尚未在产品实现。此数据没有 `blender_lesson.modules`，不能据此声称普通上传、AI 分章或 Player 已有同样结果。

## 3. 要编写的逻辑

### A. 新增纯函数 `findRepeatedUnits(parts)`

返回按出现顺序排列的 `{startPartIndex, unitLength, repeats}` 数组，起点为从零开始的零件索引。名称只用来追踪身份。禁止按模型名、英文词、编号、固定坐标或具体步骤号识别。

本次先覆盖最容易可靠检查的情形。下列数值是试作参数，集中放在一处，不是通用教学定律。

1. 按现有零件顺序，从每个起点检查长度为 2 至 8 的连续小组。要求相邻至少 3 组。组内至少有两种不同的零件特征，避免把单排相同螺栓随意凑成几件一组。
2. 零件特征取 `operations` 的有序序列和 `size` 三个分量。三维数据沿用 `partsSummary` 的两位小数，乘 100 取整后比较。对应位置的零件特征一致才继续。当前摘要没有专门的工具标记，用对象引用关系保守排除已知工具。任一必要字段缺失、非有限、存在依赖或仅为切割工具时，拒绝该候选。
3. 对每个成员算 `centre[j] - centre[0]`。同组内的相对位置必须逐个对上。每组起点要不同。只接受整体平移，不要求相邻两组移动相同距离。第一版不处理旋转、镜像和跨步骤找回散件。模拟样本的相邻间距为 18、23、19。
4. 对同一起点和长度取向后连续匹配的最大次数。按覆盖零件数降序、单组长度升序、起点升序取互不重叠的候选，最后按起点排序。超过四组不截断，分节阶段仍须满足原有章、节容量。
5. 函数不得改输入。`small-cases.json` 是九个输入及对应输出，包括无名称规律的正例、偏移异常、尺寸异常、换工具、缺数据和依赖反例。

### B. 对原有分界做最小调整

1. 保存原 `byRule` 结果作为回退。只有在本地自动分组且没有作者修改时应用。若同一对象在原始操作里分多段出现、名字无法唯一定位、出现前后依赖或工具归属不确定，首版整个模型沿用旧路径。这个检查要在操作摘要丢失前完成。不要改变原有的 Boolean、Mirror 或工具归属处理。
2. 把每个完整重复单元的前后边界列为必须保留的分界。删掉单元内部的旧小节分界，保留其他所有旧小节分界。两个相邻单元共用一个分界。不增删、移动或复制操作。
3. 若旧章界落在单元内部，挪到最近的单元边缘，按累计操作数衡量，同距取较早处。保留挪动后的章界作为节界。其余章界不动。重建章节和小节时复用原有标题函数，保持输出字段、章节部分列表和小节部分列表一致。
4. 任一章为空、章界重合、超过原 7 章或每章 4 节限制、顺序改变、零件遗漏或重复、单元仍被拆开，整份退回原结果。无命中时输出应与旧结果深度相等。暂不为容纳候选扩充 UI，也不影响已存教程。
5. 不改 `api/assemble.js`、提示词、`Placed`、Blender、Notes、导出数据或人工章节。AI 结果、缓存、STEP 预分组或原生模块可能接管显示。若发生接管，记录路径，不在这张单内覆盖它们。

**保留函数签名。** 在现有 `byRule(parts, say)` 里先产生旧分组，然后用候选调整边界。把原算法保留成独立的内部函数，便于回退和做深度相等测试。对外保留 `byRule`，额外导出 `findRepeatedUnits` 供测试。小节既有标题生成与首字母处理照旧。

## 4. 唯一验收表

| 指标 | 旧规则实测 | 预期 |
|---|---|---|
| 左侧每节 | 组内切在 48、83、97、114 后 | 45–65，66–86，87–107，108–128 |
| 右侧每节 | 组内切在 167、184、202、234 后 | 157–177，178–198，199–219，220–240 |
| 被拆开的重复组 | 8 / 8 | 0 / 8，每组独占一节 |
| 第三章末尾 | 202 | 198，其他章界不变 |
| 零件 / 操作 / 章 / 节 | 129 / 468 / 7 / 28 | 数量不变，操作 ID、参数及顺序与基线完全相同 |

从 `blender_native_tutorial/tools/workflow/viewer/` 目录执行以下核验。先写回归测试，记录修改前失败与修改后结果。

```bash
node --test tests/grouping.test.js
node --test tests/*.test.js
git diff --check
```

- 逐项核对 `expected.json` 的两个分界数组。再把全部零件改成随机无语义名称，仍应识别左右两段。检查旧测试里的切割工具、镜像和 100 件容量限制。补两个回退测试，一例用同一对象的非连续操作，一例让候选导致某章超过 4 节。
- 交付时附本地真实截图，显示第 83 至 87 条附近旧版及新版的小节切换。再给一张右侧第 198 至 203 条附近的截图。若测试环境仅有数据，交前后分界表并注明尚未核对 UI，不能伪造截图。
- 最后只回答四件事。改了哪些文件，哪些测试通过或失败，哪些路径确实生效，怎么撤回。若最终 AI 或 Placed 路径仍拆开同一组，附实际边界给 Shuo。下一张单再指定处理位置。

**教学效果另验。** 八组不被拆开只能证明分段符合这份设计。后续观察新手做完第一组后，能否在另一组独立找到对应的两颗螺栓。本次不在产品内增加提问或考试。
