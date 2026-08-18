# 交接 → Codex：构建 G3.2 提交 Notebook（邻井特征 GBM）

> G3.2 已被 Claude 独立复现（ALL 8.5582 / B-heldout 7.5788，CI 不跨零，无泄漏）。**决定提交**，预期线上 ~7.6。
> 目的：让 Claude 提交确认。分工不变：Codex 建 notebook，Claude 审+提交。

## 关键：推理时的邻井库必须按折匹配训练
- CV 里 fold k 模型是用 **fold k 的训练井库(~618井)** 算的邻井特征训练的。
- 提交时对每个 fold 模型 k：用 `metadata['fold_library_wells'][k]` 里那 ~618 口**训练井**（从 `/kaggle/input/competitions/.../train/` 读 X,Y,Z,TVT）建邻井库 → 对测试井算 6 个 nb 特征 → fold k 模型预测残差。**5 个 fold 各用各的库，得 5 份预测再平均**（不能用一个全 773 井库混用，要与训练一致）。
- 测试井永不在任何库中（天然无泄漏）。

## 步骤
1. **上传模型 dataset**：`models/gate3_neighbors_full_fold*.txt` + `gate3_neighbors_full_metadata.json` 传成私有 Kaggle dataset（如 `jinzhouli/rogii-gate3-neighbors-models`）。
2. **build_notebook.py 加 `METHOD="gate3"` 分支**，内联 `particle_filter.py` + `residual_gbm.py` + `neighbors.py`：
   - 定位并加载 5 模型 + metadata（校验 feature_columns=82、每个 booster 的 feature_name/顺序一致）。
   - 对每口测试井：PF(reference_core,8seeds)→`build_well_features`(76)；对 k=0..4：`build_neighbor_index(fold_library_wells[k] 的训练井路径)` → `add_neighbor_features` →`predict` with 模型k；5 份残差平均 → `residual_to_tvt(tau=85)` → 写评测行。
   - 复用 gate2 notebook 的全部防御：评测行覆盖硬校验、与 sample_submission 逐 id 硬比对、单井 try/except 兜底 carry、无 NaN、无重复 id。
3. **本地用 3 样例测试井跑通**（邻井库用本地 `data/raw/train/` 的 fold 训练井）；确认 0 兜底、id 校验 OK。
4. 只产出 `submit_gate3.ipynb` + 说明挂了哪个 dataset，**交 Claude 审核后提交，别自己提交**。

## 验收
- 本地端到端跑通；行数/ID 与 sample 完全一致；0 兜底井；无 NaN。
- 邻井库只用训练井、测试井不入库；82 特征无泄漏（assert_no_leakage 放行 6 个 nb_）。
- 运行时间预估：读 773 训练井建 5 库(~几分钟) + 200 测试井 PF(~5-8min)，≤9h 充裕。

## 后续（提交确认后，非本任务）
- G3.3 GBM 增强（U 投影入特征 / CatBoost 平均 / 轻调参）。
- 邻井范围/dip 喂 PF（`neighbors` 钩子）看是否再增量。
