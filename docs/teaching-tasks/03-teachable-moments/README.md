# exCAMple 任务 03｜什么时候值得老师停下来指一下

**给编程 AI。先复现下表，回报实际播放效果、拟改文件和测试，等 Shuo 确认后再改代码。未经另行许可不提交、不推送、不部署。**

本轮只做 Blender Player 已经识别的支撑关系。目标是学生放一根横梁时，知道该看哪两个面，下一次自己能找到，位置关系改变时又能注意到变化。用现有手势、现有重播，不加按钮、题目、旁白或 AI 请求。

## 一段教程，三个时刻

三根横梁一样长，都放在两根立柱上。学生每次都亲手放。只改变老师在操作前是否额外描出支撑面。

| 情况 | 学生看到什么 | 保留什么 |
|---|---|---|
| ① 第一次，两柱靠近横梁两端 | 老师沿两块柱顶描边，再把横梁指向柱顶 | 现有两段支撑示范和操作引导 |
| ② 第二组只整体平移，学生已看完①并完成放置 | 直接示范怎么移动，学生自己找对应的两个面 | 省去两段支撑示范。目标轮廓、工具、语音操作提示、检查和重播照旧 |
| ③ 左柱向内移，右柱没变 | 重新描两块柱顶，学生能看到左端多伸出一截 | 恢复完整示范。即使支撑数量仍然是二，也不能当成② |
| 主动点完整重播 | 只要两块面都看得清，就再指一次 | 无需猜学生是否已经学会 |

类似临摹一排开间。第一跨指给学生看柱子，第二跨让他自己找，到柱距变化的地方再指一次。桌子、货架、椅子都使用同一规则。不要识别项目名或硬编码零件编号。

## 先复现，再改

任务单在 `history-based-studio`，实际代码在 `blender-puree-ui`。先核对当前 HEAD、工作区、`AGENTS.md` 和 `blender_native_tutorial/FEATURE_CONTRACT.md` 中 F12–F18 的适用项。保留[任务 02](../02-guided-reconstruction/README.md) 已实现的对照和整组复制。

在 Blender 分支根目录执行。这个合成样本只验证几何识别和提示生成，避开会把相同构件合成一次复制的 STEP 生成器。

```bash
cd blender_native_tutorial/tests
python3 - <<'PY'
from test_relating import table, relating
steps=[]
for n, (dy,dx) in enumerate([(0,0),(300,0),(600,20)]):
    group = table()
    for j,s in enumerate(group):
        s['id'] += str(n)
        s['object'] += str(n)
        for p in s['frames'][0]['vertices']:
            p[1] += dy
            if j == 0: p[0] += dx
    steps.extend(group)
    found = relating.supports(steps,len(steps)-1)
    print(n+1,[p[0] for p in found], [b['say'] for b in relating.beats(found)] if found else [])
PY
```

在 [1.50.0 代码快照](https://github.com/Scaffolder666/exCADmpleFusion/tree/1d9dce5ab5843a7af015959f540fc0a483f44a03) 上实测，三次均识别两个支撑面、生成相同两句。**保留这个结果。** 是否播放是下一层的决定。另用真实导出教程核对视口和实际步序，若被合并成一次复制，保留合并结果，另选确有多次放置的片段。不要伪造三次实际操作。

## 如何决定这次要不要提示

入口均在 `blender_native_tutorial/src/native_tutorial/tutorial/runtime/`。先看 [relating.py](https://github.com/Scaffolder666/exCADmpleFusion/blob/1d9dce5ab5843a7af015959f540fc0a483f44a03/blender_native_tutorial/src/native_tutorial/tutorial/runtime/relating.py) 的 `supports`、`beats`，再看 [blender_adapter.py 的 _need_acts 和 _supports_seen](https://github.com/Scaffolder666/exCADmpleFusion/blob/1d9dce5ab5843a7af015959f540fc0a483f44a03/blender_native_tutorial/src/native_tutorial/tutorial/runtime/blender_adapter.py#L2308-L2343)。

1. **此刻用得上吗？** 沿用当前移动或复制到位前的触发点。没有可靠支撑、被挡或出画就不加提示，不抢镜头，不算看过。不要给切割工具添加支撑说明。
2. **上一次真的示范过吗？** 仅比较本次连续学习、同一小节中上一次已完成的有效支撑放置。首次需完整播完支撑示范且学生自己通过。纯预览、跳过、播放中断、只生成动画都不算。相同情形连续成功后可沿用。跳转、换节、换课或重开清空，不写入存档。操作熟练度 `_known` 不能代替关系识别。
3. **真的只平移了吗？** 第一版只对可确认的单件、同操作、同向、同尺寸平移省略。以目标件成品位置为基准，比较目标几何与全部支撑面轮廓、法向和相对位置，忽略名称及枚举顺序。使用现有局部几何容差，记录采用值。数量相同不够。转向、镜像、支点或跨度变化、整组复制、无法匹配时保留原示范。不得用整机过关容差来合并局部差异。
4. **只控制附加提示。** 在拼接 `relating.beats(found)` 前决定是否保留整段，不能只删声音或留下停顿。显式完整重播优先。不要在计算手势、渲染或缓存时标记已教。沿用现有完成事件，取消或中断时不能误记。不得改变学生模型、选择、工具、Undo、相机保护、检查容差和原有进度。

## 验收和交付

- 先加纯逻辑测试。上表三次正常完成后，额外支撑段数应为 **2、0、2**。第二次主动完整重播应为 **2**。首组遮挡或跳过、次组可见时应为 **0、2**（跳过指未播放）。随机改名、调换两柱的列表顺序不影响结果。原检查器即使放宽，也不能把第三组当成重复。
- 跑 `test_relating`、`test_whole_sets`、相关播放与重播回归及 `git diff --check`。核对仓库要求的教学规则同步与 `GenerationPromptTests`，若需改生成端先列入方案。不要改通用分组和复制策略。
- 交真实 Blender 录屏或连续截图，标出步骤 ID、看到的参照、提示出现或省略的原因。另选一个其他项目检查误省略。没有可用片段就说明哪些只通过合成测试。脚本通过不能算真人学会。

**研究观察留给研究者。** 新手做第二组时能否自己找到两个柱顶，第三组是否注意到左端伸出量改变？记下看错、主动重播和需要帮助的时刻。先验证这一种关系，再决定是否推广到同轴和孔位对齐。
