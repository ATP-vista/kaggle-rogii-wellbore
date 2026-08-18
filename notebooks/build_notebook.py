"""生成自包含的 Kaggle 提交 Notebook（rogii-wellbore）。
用法: python notebooks/build_notebook.py gate3   # 或 gate2 / pf / align / carry
输出: notebooks/submit_<method>.ipynb
"""
import sys, os, nbformat as nbf

METHOD = sys.argv[1] if len(sys.argv) > 1 else "align"
assert METHOD in ("gate3", "gate2", "pf", "align", "carry")

# 内联算法源码（与 src 下实现保持一致）
src_dir = os.path.join(os.path.dirname(__file__), "..", "src")
if METHOD in ("gate2", "gate3"):
    pf_src = open(os.path.join(src_dir, "particle_filter.py")).read()
    residual_src = open(os.path.join(src_dir, "residual_gbm.py")).read()
    import_line = "from particle_filter import predict_well_pf\n"
    if import_line not in residual_src:
        raise RuntimeError("residual_gbm.py import contract changed")
    residual_src = residual_src.replace(import_line, "", 1)
    MODEL_CELLS = [pf_src, residual_src]
    if METHOD == "gate3":
        neighbors_src = open(os.path.join(src_dir, "neighbors.py")).read()
        MODEL_CELLS.append(neighbors_src)
else:
    source_name = "particle_filter.py" if METHOD == "pf" else "gr_align.py"
    MODEL_CELLS = [open(os.path.join(src_dir, source_name)).read()]

HEADER_MD = f"""# ROGII Wellbore Geology Prediction — 提交 Notebook（method = **{METHOD}**）

- 代码竞赛：读取隐藏测试集 → 预测评测区 TVT → 输出 `submission.csv`（关闭联网、≤9h）。
- 方法：
  - `carry`：评测区预测 = PS 点最后已知 TVT（稳健基线，用于校准 local↔LB）。
  - `align`：GR 曲线对齐（DP + 本井自参考模板 + 倾角先验），锚定 PS。
  - `pf`：追踪 U=TVT+Z 的粒子滤波，8 个固定 seed 按整井 log-likelihood 集成。
  - `gate2`：PF（reference_core，500 粒子 × 8 seeds）诊断特征 + 5 折 LightGBM
    残差平均；`tau=85` 从 PS 点平滑启用残差。
  - `gate3`：在 Gate2 的 76 个特征上增加 6 个偏置不变邻井特征；每个 fold
    严格使用 metadata 记录的该折训练井库计算特征，5 份残差预测再平均。
- 仅用测试集可得列：`MD, X, Y, Z, GR, TVT_input` + typewell `TVT, GR`。
{"- Gate2 方案 A：挂载私有 Kaggle Dataset `jinzhouli/rogii-gate2-lgb-models`，内含 5 个 `gate2_lgb_full_fold*.txt` 和 `gate2_lgb_full_metadata.json`。" if METHOD == "gate2" else ""}
{"- Gate3 G3.2：挂载私有 Kaggle Dataset `jinzhouli/rogii-gate3-neighbors-models`，内含 5 个 `gate3_neighbors_full_fold*.txt` 和 `gate3_neighbors_full_metadata.json`。" if METHOD == "gate3" else ""}
"""

RUNNER = f'''
import glob, json, os, numpy as np, pandas as pd

METHOD = "{METHOD}"   # "gate3" | "gate2" | "pf" | "align" | "carry"
ALIGN_PARAMS = dict(lam=10, half_span=60, band=6, use_self=True, kappa=1.0)
PF_PARAMS = dict(n_particles=500, n_seeds=8, likelihood_scale=5.0, hold_weight=0.0)
GATE2_TAU = 85.0

def locate_fold_models(method):
    if method == "gate3":
        metadata_name = "gate3_neighbors_full_metadata.json"
        expected_features = 82
    elif method == "gate2":
        metadata_name = "gate2_lgb_full_metadata.json"
        expected_features = 76
    else:
        raise ValueError(f"method has no fold models: {{method}}")
    metadata_candidates = glob.glob(
        f"/kaggle/input/**/{{metadata_name}}", recursive=True
    )
    metadata_candidates += [
        os.path.join("..", "models", metadata_name),
        os.path.join("models", metadata_name),
    ]
    checked = []
    for metadata_path in metadata_candidates:
        if not os.path.isfile(metadata_path):
            continue
        model_dir = os.path.dirname(metadata_path)
        with open(metadata_path) as fh:
            metadata = json.load(fh)
        model_files = metadata.get("model_files", [])
        paths = [os.path.join(model_dir, name) for name in model_files]
        checked.append((metadata_path, model_files))
        if len(paths) == 5 and all(os.path.isfile(path) for path in paths):
            feature_columns = list(metadata.get("feature_columns", []))
            if (
                len(feature_columns) != expected_features
                or len(set(feature_columns)) != expected_features
            ):
                checked.append((metadata_path, f"bad feature count: {{len(feature_columns)}}"))
                continue
            return metadata_path, metadata, paths
    raise FileNotFoundError(
        f"{{method}} model dataset incomplete; expected metadata + 5 folds. "
        f"Checked: {{checked}}"
    )

if METHOD in ("gate2", "gate3"):
    import lightgbm as lgb

    metadata_path, fold_metadata, model_paths = locate_fold_models(METHOD)
    FEATURE_COLUMNS = list(fold_metadata["feature_columns"])
    fold_models = [lgb.Booster(model_file=path) for path in model_paths]
    assert_no_leakage(FEATURE_COLUMNS)
    for path, model in zip(model_paths, fold_models):
        if model.num_feature() != len(FEATURE_COLUMNS):
            raise ValueError(f"feature count mismatch: {{path}}")
        if model.feature_name() != FEATURE_COLUMNS:
            raise ValueError(f"feature name/order mismatch: {{path}}")
    print(
        METHOD, "models =", os.path.dirname(metadata_path),
        "| folds =", len(fold_models),
        "| features =", len(FEATURE_COLUMNS),
        "| trees =", [model.num_trees() for model in fold_models],
    )

# 自动定位竞赛输入目录（递归，兼容任意嵌套层级）
cands = glob.glob("/kaggle/input/**/*__horizontal_well.csv", recursive=True)
cands = [c for c in cands if (os.sep + "test" + os.sep) in c]
if not cands:  # 本地回退
    cands = glob.glob(os.path.join("..", "data", "raw", "test", "*__horizontal_well.csv"))
if not cands:
    cands = glob.glob(os.path.join("data", "raw", "test", "*__horizontal_well.csv"))
if not cands:  # 仍找不到 → 打印目录树诊断
    print("!! 未找到 test 文件，/kaggle/input 结构如下：")
    for root, dirs, files in os.walk("/kaggle/input"):
        print(root, "->", files[:4])
    raise SystemExit("no test files found")
test_dir = os.path.dirname(sorted(cands)[0])
print("test_dir =", test_dir, "| 测试井数 =", len(cands))

if METHOD == "gate3":
    expected_neighbor_columns = list(NEIGHBOR_FEATURE_COLUMNS)
    if fold_metadata.get("neighbor_feature_columns") != expected_neighbor_columns:
        raise ValueError("Gate3 neighbor feature schema/order mismatch")
    if FEATURE_COLUMNS[-len(expected_neighbor_columns):] != expected_neighbor_columns:
        raise ValueError("Gate3 feature contract must end with the six neighbor columns")

    parameters = dict(fold_metadata.get("parameters", {{}}))
    required_parameters = {{
        "neighbor_stride",
        "neighbors",
        "local_points",
        "smoothing_ft",
        "dip_window",
        "tau",
    }}
    if not required_parameters.issubset(parameters):
        raise ValueError(
            f"Gate3 metadata missing parameters: "
            f"{{sorted(required_parameters - set(parameters))}}"
        )
    GATE3_TAU = float(parameters["tau"])
    NEIGHBOR_KWARGS = dict(
        n_neighbors=int(parameters["neighbors"]),
        local_points=int(parameters["local_points"]),
        smoothing_ft=float(parameters["smoothing_ft"]),
        dip_window=int(parameters["dip_window"]),
    )

    fold_library_wells = fold_metadata.get("fold_library_wells", [])
    if len(fold_library_wells) != len(fold_models):
        raise ValueError("Gate3 fold-library count does not match model count")
    if any(len(wells) != len(set(wells)) for wells in fold_library_wells):
        raise ValueError("Gate3 fold library contains duplicate well IDs")

    # The competition train directory is the sibling of the discovered hidden
    # test directory.  Never discover library wells from test or from an
    # arbitrary attached dataset.
    train_dir = os.path.join(os.path.dirname(test_dir), "train")
    train_paths = sorted(
        glob.glob(os.path.join(train_dir, "*__horizontal_well.csv"))
    )
    train_path_by_well = {{
        os.path.basename(path).replace("__horizontal_well.csv", ""): path
        for path in train_paths
    }}
    if len(train_path_by_well) != len(train_paths):
        raise ValueError("duplicate training-well filenames")

    fold_neighbor_indexes = []
    for fold, library_wells in enumerate(fold_library_wells):
        missing = [well for well in library_wells if well not in train_path_by_well]
        if missing:
            raise FileNotFoundError(
                f"fold {{fold}} missing {{len(missing)}} training wells; "
                f"examples={{missing[:3]}} | train_dir={{train_dir}}"
            )
        library_paths = [train_path_by_well[well] for well in library_wells]
        if any(os.path.dirname(path) != train_dir for path in library_paths):
            raise RuntimeError("neighbor library escaped the competition train directory")
        index = build_neighbor_index(
            library_paths,
            stride=int(parameters["neighbor_stride"]),
        )
        indexed_wells = {{entry.well for entry in index.wells}}
        if not indexed_wells.issubset(set(library_wells)):
            raise RuntimeError(f"fold {{fold}} index contains an unapproved well")
        fold_neighbor_indexes.append(index)
        print(
            f"neighbor fold {{fold}}: metadata={{len(library_wells)}} wells | "
            f"indexed={{len(index.wells)}} wells | points={{len(index.global_xy)}}"
        )

def carry_predict(hw):
    out = hw["TVT_input"].to_numpy(float).copy()
    kn = np.isfinite(out)
    if kn.any():
        out[~kn] = out[kn][-1]
    else:
        out[~kn] = 0.0
    return out

rows = []
n_fail = 0
failures = []
for f in sorted(glob.glob(os.path.join(test_dir, "*__horizontal_well.csv"))):
    w = os.path.basename(f).replace("__horizontal_well.csv", "")
    hw = pd.read_csv(f)
    twf = f.replace("__horizontal_well.csv", "__typewell.csv")
    need = ~np.isfinite(hw["TVT_input"].to_numpy(float))   # 评测区(输入序)
    try:
        if METHOD == "carry":
            pred = carry_predict(hw)
        else:
            tw = pd.read_csv(twf)
            model_input = hw[["MD","X","Y","Z","GR","TVT_input"]].copy()
            if METHOD in ("gate2", "gate3"):
                pf = predict_pf_with_diagnostics(
                    model_input, tw, **PF_PARAMS, reference_core=True
                )
                frame = build_well_features(
                    w, model_input, tw, pf=pf, include_target=False
                )
                eval_rows = frame["row_index"].to_numpy(dtype=int)
                expected_rows = np.flatnonzero(need)
                if (
                    len(eval_rows) != len(expected_rows)
                    or not np.array_equal(np.sort(eval_rows), expected_rows)
                ):
                    raise ValueError("feature rows do not cover all input hidden rows")
                if METHOD == "gate2":
                    residual = predict_model_ensemble(
                        fold_models, frame, FEATURE_COLUMNS
                    )
                    model_prediction = residual_to_tvt(
                        frame, residual, tau=GATE2_TAU
                    )
                else:
                    fold_residuals = []
                    for fold, (model, index) in enumerate(
                        zip(fold_models, fold_neighbor_indexes)
                    ):
                        augmented = add_neighbor_features(
                            frame, index, **NEIGHBOR_KWARGS
                        )
                        augmented_features = infer_feature_columns(augmented)
                        if augmented_features != FEATURE_COLUMNS:
                            raise ValueError(
                                f"fold {{fold}} feature order does not match metadata"
                            )
                        fold_residuals.append(
                            predict_model_ensemble(
                                [model], augmented, FEATURE_COLUMNS
                            )
                        )
                    residual = np.mean(np.stack(fold_residuals), axis=0)
                    model_prediction = residual_to_tvt(
                        frame, residual, tau=GATE3_TAU
                    )
                pred = carry_predict(hw)
                pred[eval_rows] = model_prediction
            elif METHOD == "pf":
                pred = predict_well_pf_ensemble(model_input, tw, **PF_PARAMS)
            else:
                pred = predict_well(model_input, tw, **ALIGN_PARAMS)
        if not np.isfinite(pred[need]).all():
            raise ValueError("non-finite pred")
    except Exception as e:
        n_fail += 1
        failures.append((w, repr(e)))
        pred = carry_predict(hw)   # 单井兜底
    for p in np.where(need)[0]:
        rows.append((f"{{w}}_{{p}}", float(pred[p])))

sub = pd.DataFrame(rows, columns=["id", "tvt"])
if sub.empty or sub["id"].duplicated().any():
    raise ValueError("submission IDs are empty or duplicated")
if not np.isfinite(sub["tvt"].to_numpy(dtype=float)).all():
    raise ValueError("submission contains non-finite tvt")

# 与官方 sample 的完整 ID/行序做硬校验。
sample_candidates = glob.glob("/kaggle/input/**/sample_submission.csv", recursive=True)
sample_candidates += [
    os.path.join("..", "data", "raw", "sample_submission.csv"),
    os.path.join("data", "raw", "sample_submission.csv"),
]
sample_matches = []
for sample_path in sample_candidates:
    if not os.path.isfile(sample_path):
        continue
    sample = pd.read_csv(sample_path)
    if sample.columns.tolist() == ["id", "tvt"] and sample["id"].tolist() == sub["id"].tolist():
        sample_matches.append(sample_path)
if not sample_matches:
    raise ValueError("submission IDs/order do not exactly match sample_submission.csv")

submission_path = os.environ.get("ROGII_SUBMISSION_PATH", "submission.csv")
sub.to_csv(submission_path, index=False)
print("submission:", sub.shape, "| path:", submission_path, "| 兜底井数:", n_fail)
print("tvt NaN:", sub["tvt"].isna().any(), "| 范围:", round(sub["tvt"].min(),1), round(sub["tvt"].max(),1))
print("sample ID/order check: OK |", sample_matches[0])
if failures:
    print("fallback details:", failures)
print(sub.head())
'''

nb = nbf.v4.new_notebook()
nb.cells = [
    nbf.v4.new_markdown_cell(HEADER_MD),
    *[nbf.v4.new_code_cell(source) for source in MODEL_CELLS],
    nbf.v4.new_code_cell(RUNNER),
]
nb.metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3"},
               "language_info": {"name": "python"}}
out = os.path.join(os.path.dirname(__file__), f"submit_{METHOD}.ipynb")
with open(out, "w") as fh:
    nbf.write(nb, fh)
print("written:", out)
