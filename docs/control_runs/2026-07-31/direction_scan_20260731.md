# Round 9 方向扫描（只论证，不实现）

日期：2026-07-31  
边界：零新增模型运行、零新增 probe 提交、零 C-lockbox 身份或标签访问；不使用已污染的
goldprobe 结果来选择形状。本文只讨论可由 exact-BYOD 现有产物和测试输入做出的
`<2min` 向量化事后算术。

## 1. public / private 切分事实

- `[公开]` [Leaderboard 页面](https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/leaderboard)
  明确写明：public leaderboard 使用约 `26%` 的 test data，最终结果使用另外 `74%`。
- `[公开]` [Data 页面](https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/data)
  只说明隐藏 test 约有 `200` 口井。
- `[公开]` Kaggle Staff 的
  [Private Test Update and Rescore](https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/discussion/707695)
  只确认 private test 中一口异常井被排除计分，没有说明 usage assignment 的单位。
- `[转述]` 一篇参赛者帖子把 `26%` 解释为约 `52` 口固定井，但正文同时承认隐藏井数
  未经核实；它不是官方规则证据。

**结论：比例 `26% / 74%` 已确认；按行切分还是按井切分严格为
`NOT ESTIMABLE`。** 因此现在不能确认 public-LB 拟合或 public best-of-N 对 private
的迁移性。只有官方规则、官方 staff 明文说明 usage assignment 单位，或可核验的评分
实现，才能推翻这个边界。

## 2. “剩余 99.3%”不能直接等同于可利用结构

`[自测]` 常数方向只解释 `0.696%` 的平方误差，数学上只说明误差向量在全 1 向量上的
投影很小；其正交补还同时包含：

1. 井间不同的相位/锚点误差；
2. 随 MD 累积的斜率与曲率误差；
3. GR 重复纹理导致的局部错层；
4. exact-BYOD 的 PF/sp45 run-to-run 随机变化；
5. 当前输入无法识别的误差。

所以不能把 `99.304%` 写成“尚未找到的确定性增益”。在没有代表性隐藏真值的条件下，
这里最多能根据模型结构提出低维、可 falsify 的候选。

`[自测·静态源码]` exact-BYOD 已经使用 typewell GR、multi-scale NCC、beam search、
PF 的 GR likelihood、`Z` 导数、已知段斜率以及接触/guard 逻辑。因此“再用一次 GR”
或“再用一次井斜”不是独立新引擎；合理目标是检查最终混合输出是否仍违反这些已有信号，
而不是重复运行模型。

## 3. 候选方向

### A. 几何斜率缺口的积分形状（优先级 1）

对每口井只用已知段拟合

```text
d(TVT_input)/dMD ≈ alpha_w + beta_w * dZ/dMD
```

然后在隐藏段计算当前提交 `p` 的斜率缺口：

```text
e_i = alpha_w + beta_w * dZ_i/dMD_i - dp_i/dMD_i
v_i = cumulative_integral(e_i, MD)
```

对 `v` 先做稳健平滑，再依次从常数、S1、S2 方向做 Gram–Schmidt，最后在全部提交行上
单位 RMS 归一化，得到固定形状 `u_G`；单次 probe 用 `p + 1.0*u_G`。

依据：TVT 是沿井轨迹积累出来的位置，局部斜率的持续小错会形成 toe 端低频偏差；
这个形状直接测“最终混合轨迹是否偏离该井自己的已知段几何关系”。它比单纯 MD ramp
多利用 `Z` 的局部变化，也能表达狗腿带来的非线性。

风险：exact-BYOD 的 PF-Z 分支本来就拟合相似关系，剩余缺口可能只是混合噪声；
已知段关系也未必外推到隐藏段。禁止调平滑窗、拟合阶数或不同 K；预先固定一版后
最多三抽，`|g|<0.6` 即关闭。

### B. GR 局部相位梯度形状（优先级 2）

在当前预测 `p_i` 处对 typewell GR 插值，定义

```text
r_i = GR_horizontal_i - GR_typewell(p_i)
h_i = robust_clip(r_i * dGR_typewell/dTVT at p_i)
```

`h` 是局部 GR 匹配损失对 TVT 位移的一阶方向。只保留 GR 有限且 typewell 梯度不退化
的行，沿 MD 做一次固定尺度平滑；然后从常数、S1、S2、`u_G` 中正交化并单位 RMS
归一化，得到 `u_GR`。这只需要插值、差分与滚动平滑，不重新运行 PF/GBM。

依据：如果最终混合/guard 在部分区间离开了 GR 的局部最优相位，该方向可直接指出修正
符号，而不是预设“heel 到 toe 单调偏移”。

风险：GR 周期性和非唯一性会产生错误局部梯度；typewell 与 horizontal GR 存在幅度/
噪声差；上游已经大量使用 GR，独立剩余信号的先验低于 A。若要测，只允许一个事先固定
的裁剪与平滑定义，不能用 public 分数选窗或阈值。

### C. 已有分支分歧的置信度门控（仅保留为低优先级研究题）

exact-BYOD 已落盘 `learned_trajectory_submission.csv`、
`sp45_projection_submission.csv` 与多个阶段快照。理论上可用分支差值的绝对值作为
不确定性代理，对 A/B 的形状做连续门控，再重新正交化。

不建议在本赛季继续测：

- `[公开]` `w_sp45=0.00` 已回 `6.553`，相对 exact-BYOD 均值没有正增益；
- 同一差值再作为门控，很容易变成已淘汰权重线的隐式变体；
- 门控函数、阈值与方向组合会引入超过三抽才能区分的自由度。

只有一个完全预注册、无需阈值搜索、且能证明不是重写 `w_sp45` 的解析门控，才可重新
进入候选池；当前没有。

## 4. 明确不建议的“新”形状

- heel 边界跳跃后指数衰减：主要是 S2 的局部版本，新增衰减长度只会制造调参自由度。
- 纯狗腿度或曲率绝对值：它只给“哪里可能错”，不给 TVT 修正符号；硬赋符号没有物理
  依据。
- typewell 接触面距离：测试 horizontal 文件没有训练期的地层面真值列；无法在部署侧
  对等构造。
- 逐井 residual-scale 加权 ramp：已知段残差尺度只能表示噪声大小，不给 bias 符号；
  而逐井校正器的 LOOCV 已为负。
- Global U / Track B、goldprobe、C-lockbox、C1/C2、gold prefix、`w_sp45` 扫描、
  seed 集成、第二遍模型、换公开底座、随机噪声注入：沿用 handoff 的冻结结论，不复活。

## 5. 是否存在“不改预测、只改提交构成”的自由度

**当前未发现。**

提交格式要求一套精确 `id,tvt`；改变行顺序、删行、重复行或拼接不同井会破坏格式或实际
改变预测。现有可选择的阶段文件中：

- gold 三档在可见侧位移恒 0、隐藏侧不可估计，已冻结；
- `sp45/learned` endpoint 已实测无正增益；
- 从多个随机 run 中挑文件属于 best-of-N，仍然依赖 public 抽签且 private 迁移单位未知，
  不是新的无预测改动自由度。

因此没有可与 gold 三档类比、同时又不改变预测值的新文件选择轴。

## 6. 最小验证建议与停止线

S1/S2 已占用 08-01/08-02 的形状辨识窗口。若进度允许增加且不挤占锁臂：

1. 只考虑 A；先固定公式与全部门槛，再做至多三次 `c=+1` 独立抽。
2. 用单位-RMS恒等式反解 `g`；`|g|<0.6` 立即关闭，不改符号、不调窗口、不换 K。
3. B 只在 A 提供强正增益且仍有预先预算时考虑；不得延后 08-03 锁臂。

本文没有授权或实现 A/B，也没有为它们创建 Kaggle 对象。

## 7. 置信度与证伪条件

| 结论 | 置信度 | 什么证据能证明判断错了 |
|---|---:|---|
| public/private 为 `26%/74%` | `>0.999` | 官方页面比例改变 |
| 切分单位 `NOT ESTIMABLE` | `0.98` | 官方规则/staff 明确写出按行或按井 |
| A 是当前最有物理依据的新增低维形状 | `0.65` | 独立、未污染验证显示几何缺口与误差无关，或源码证明最终提交已严格满足同一约束 |
| B 有可测但较低先验的剩余信号 | `0.45` | 固定定义的 probe 得 `|g|<0.6`，或源码证明该一阶方向已被最终输出优化到数值零 |
| 当前无纯提交构成自由度 | `0.90` | 发现一个部署时已存在、合规且尚未实测的候选文件轴，其选择不改任何行预测值 |

