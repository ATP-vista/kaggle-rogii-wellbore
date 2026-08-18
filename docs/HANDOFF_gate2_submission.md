# Gate2 提交 Notebook 交接

## 产物

- Notebook：`notebooks/submit_gate2.ipynb`
- 构建命令：`.venv/bin/python notebooks/build_notebook.py gate2`
- 方案：A（预训练的 5 折 LightGBM booster，不在 Kaggle Notebook 内重训）
- 私有 Dataset：`jinzhouli/rogii-gate2-lgb-models`
- Dataset URL：<https://www.kaggle.com/datasets/jinzhouli/rogii-gate2-lgb-models>

Dataset 已创建为 private，包含且仅需以下推理文件：

- `gate2_lgb_full_fold0.txt`
- `gate2_lgb_full_fold1.txt`
- `gate2_lgb_full_fold2.txt`
- `gate2_lgb_full_fold3.txt`
- `gate2_lgb_full_fold4.txt`
- `gate2_lgb_full_metadata.json`

## Claude 审核 / 提交流程

1. 新建或更新 Kaggle Notebook，上传 `notebooks/submit_gate2.ipynb`。
2. Attach competition data。
3. Attach 私有 Dataset `jinzhouli/rogii-gate2-lgb-models`。
4. Internet 设为 Off，CPU 即可。
5. Run All；确认末尾输出：
   - `folds = 5`
   - `submission` 行数与隐藏 `sample_submission.csv` 一致
   - `兜底井数: 0`
   - `tvt NaN: False`
   - `sample ID/order check: OK`
6. Claude 审核通过后再提交比赛；Codex 未推送/运行 Kaggle Notebook，也未提交比赛。

Notebook 会递归定位 Dataset，因此 Kaggle 挂载目录的实际名称变化不影响加载；模型特征数量、名称和顺序都会在推理前硬校验。

## 本地 3 样例自检（2026-07-24）

- 3 口测试井全部跑通
- `submission.csv`：14,151 行，两列 `id,tvt`
- ID 与本地 `sample_submission.csv` 完整且顺序一致
- ID 唯一、TVT 全部有限、0 个兜底井
- TVT 范围：11,594.7826–12,239.7955
- notebook 端到端执行约 8 秒（本机；不代表隐藏测试耗时）
