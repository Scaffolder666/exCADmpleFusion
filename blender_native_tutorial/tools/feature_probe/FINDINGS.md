# B-rep 特征识别：可行性测量（2026-12-15）

只做测量，没有改 pipeline，没有引入 AI。P0 benchmark 和 P1 的结果、代码都没有动。

## 用到的脚本

- `probe_features.py OUT.json STEP...`：按面积统计每个零件有哪些面的类型，并给出 revolve / extrude / sweep 的面级匹配度。
- `recon_check.py OUT.json STEP...`：在 CAD 内核（OCC）里真的重建一次。
  - extrude：沿方向 d，在每个顶面/底面高度切开，每层用中间截面做拉伸。
  - revolve：取过轴的半平面截面，旋转 360°。
  - 误差 = 体积(零件 XOR 重建) / 体积(零件)。
- `spin_check.py STEP...`：弯管专用。取端面做截面，按两个端面算出角度，做部分角度旋转（对应 Blender 的 Spin）。
- `summary.py SCRATCH`：把上面的结果和 v14 benchmark 的分级对照起来。

## 结果

表中最后一列是当前方法在 v14 的结果，“步”是步数中位数。

### 真实零件（100 个）

| 类别 | 数量 | 当前方法（v14） |
|---|---|---|
| A：一次 revolve 就能重建（误差 <1%） | 31 | 24 exact、1 close、3 wrong、3 failed；中位数 6 步 |
| B：一次分层 extrude 就能重建（误差 <1%） | 48 | 只有 16 exact，1 close、15 wrong、16 failed；中位数 39 步 |
| C：一个特征加少量剩余（1–10%） | 12 | 1 exact、1 close、4 wrong、6 failed |
| D：需要多个特征，或有自由曲面 | 9 | 2 exact、1 wrong、6 failed |

### V8 / spider 零件

- 弯管 V07、V08、V15：一次 Spin 就能重建（45°、45°、76°），误差 0.00%。当前方法 failed，分别用了 105、105、67 步。
- 齿轮 V27：一次 extrude 误差 0.0%。当前方法生成 803 步，failed。
- SP02、SP19：分层 extrude 误差小于 1%。当前方法 failed 或 wrong。
- 还做不了的：
  - Y 型管（V09、V11、V12、V16）：分叉处是 BSPLINE 曲面。
  - 连杆、气门、缸盖。
  - V01、V02、V03、V18、V20：面太多或检查超时，没有测到。

## 这个测量没有证明什么

- 重建是在 CAD 内核里做的，不在 Blender 里。Blender 没有草图功能，截面只能用网格顶点做。像齿形这种 80 个面的截面，必须找到一种值得教的做法（比如先做一个齿再用 Array），Blender 里能不能做出来还没有验证。
- 只测了单一方向的 extrude。其他方向的孔算在“剩余”里。
- 只测了圆弧弯管（torus）。沿样条曲线的 sweep 和圆角（fillet）都没有测。
- 每个零件只取体积最大的那个实体。
