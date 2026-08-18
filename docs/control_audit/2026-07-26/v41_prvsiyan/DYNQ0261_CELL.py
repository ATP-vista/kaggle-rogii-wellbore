# DYNQ0261: hidden-test-compatible dynamic PF branch extension.
import hashlib as _dyn_hashlib
import json as _dyn_json
from pathlib import Path as _DynPath

import numpy as _dyn_np
import pandas as _dyn_pd

_DYN_LABEL = 'DYNQ0261'
_DYN_EXTRA_MAGNITUDE_FT = 0.261
_DYN_WORK = _DynPath('/kaggle/working') if _DynPath('/kaggle/working').exists() else _DynPath('.')
_DYN_SUB = _DYN_WORK / 'submission.csv'
_DYN_BRANCH_REPORT = _DYN_WORK / 'pf_seed_branch_hedge_report.csv'


def _dyn_sha(path):
    h = _dyn_hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _dyn_prediction_sha(values):
    return _dyn_hashlib.sha256(
        _dyn_np.asarray(values, dtype='<f8').tobytes(order='C')
    ).hexdigest()


def _dyn_find_sample():
    candidates = []
    cfg = globals().get('CFG')
    if cfg is not None:
        for attr in ('DATA', 'dataset_path'):
            if hasattr(cfg, attr):
                candidates.append(_DynPath(getattr(cfg, attr)) / 'sample_submission.csv')
    candidates += [
        _DynPath('/kaggle/input/competitions/rogii-wellbore-geology-prediction/sample_submission.csv'),
        _DynPath('/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv'),
        _DYN_WORK / 'sample_submission.csv',
    ]
    for path in candidates:
        if path.exists():
            return path
    raise RuntimeError('Could not locate sample_submission.csv')


if not _DYN_SUB.exists():
    raise RuntimeError(f'{_DYN_LABEL}: source submission.csv is missing')
if not _DYN_BRANCH_REPORT.exists():
    raise RuntimeError(f'{_DYN_LABEL}: PF branch report is missing')

_dyn_sample = _dyn_pd.read_csv(_dyn_find_sample(), dtype={'id': 'string'})[['id']]
_dyn_base = _dyn_pd.read_csv(_DYN_SUB, dtype={'id': 'string'})
if list(_dyn_base.columns) != ['id', 'tvt']:
    raise RuntimeError(f'{_DYN_LABEL}: unexpected columns {list(_dyn_base.columns)}')
if len(_dyn_base) != len(_dyn_sample) or not _dyn_base['id'].equals(_dyn_sample['id']):
    raise RuntimeError(f'{_DYN_LABEL}: source submission does not match hidden-run sample order')
if not _dyn_base['id'].is_unique:
    raise RuntimeError(f'{_DYN_LABEL}: duplicate submission ids')
_dyn_base['tvt'] = _dyn_pd.to_numeric(_dyn_base['tvt'], errors='coerce')
_dyn_base_v = _dyn_base['tvt'].to_numpy(dtype=float)
if not _dyn_np.isfinite(_dyn_base_v).all():
    raise RuntimeError(f'{_DYN_LABEL}: source contains non-finite predictions')

_dyn_branch = _dyn_pd.read_csv(_DYN_BRANCH_REPORT)
_dyn_required = {'well', 'reason', 'shift', 'moved_rows'}
if not _dyn_required.issubset(_dyn_branch.columns):
    raise RuntimeError(
        f'{_DYN_LABEL}: branch report missing columns '
        f'{sorted(_dyn_required - set(_dyn_branch.columns))}'
    )
_dyn_applied = _dyn_branch[
    _dyn_branch['reason'].astype(str).str.lower().eq('applied')
].copy()
if _dyn_applied['well'].astype(str).duplicated().any():
    raise RuntimeError(f'{_DYN_LABEL}: duplicate applied wells in branch report')

_dyn_well = _dyn_base['id'].astype(str).str.rsplit('_', n=1).str[0]
_dyn_final_v = _dyn_base_v.copy()
_dyn_rows = []
_dyn_seen = _dyn_np.zeros(len(_dyn_final_v), dtype=bool)
for _dyn_record in _dyn_applied.itertuples(index=False):
    _dyn_wid = str(_dyn_record.well)
    _dyn_source_shift = float(_dyn_record.shift)
    _dyn_expected_rows = int(_dyn_record.moved_rows)
    if not _dyn_np.isfinite(_dyn_source_shift) or abs(_dyn_source_shift) < 0.01:
        raise RuntimeError(
            f'{_DYN_LABEL}: invalid applied shift for {_dyn_wid}: '
            f'{_dyn_source_shift}'
        )
    _dyn_mask = _dyn_well.eq(_dyn_wid).to_numpy()
    _dyn_rows_found = int(_dyn_mask.sum())
    if _dyn_rows_found != _dyn_expected_rows or _dyn_rows_found <= 0:
        raise RuntimeError(
            f'{_DYN_LABEL}: branch/sample row mismatch for {_dyn_wid}: '
            f'report={_dyn_expected_rows} sample={_dyn_rows_found}'
        )
    if bool(_dyn_seen[_dyn_mask].any()):
        raise RuntimeError(f'{_DYN_LABEL}: overlapping applied branch masks')
    _dyn_seen[_dyn_mask] = True
    _dyn_direction = 1.0 if _dyn_source_shift > 0.0 else -1.0
    _dyn_increment = _dyn_direction * _DYN_EXTRA_MAGNITUDE_FT
    _dyn_final_v[_dyn_mask] += _dyn_increment
    _dyn_rows.append({
        'well': _dyn_wid,
        'source_shift_ft': _dyn_source_shift,
        'extension_direction': int(_dyn_direction),
        'additional_shift_ft': float(_dyn_increment),
        'moved_rows': _dyn_rows_found,
    })

if not _dyn_np.isfinite(_dyn_final_v).all():
    raise RuntimeError(f'{_DYN_LABEL}: final predictions are non-finite')
_dyn_delta = _dyn_final_v - _dyn_base_v
if bool((~_dyn_seen).any()) and float(_dyn_np.max(_dyn_np.abs(_dyn_delta[~_dyn_seen]))) != 0.0:
    raise RuntimeError(f'{_DYN_LABEL}: non-branch predictions changed')
if bool(_dyn_seen.any()):
    _dyn_expected_abs = _DYN_EXTRA_MAGNITUDE_FT
    if not _dyn_np.allclose(
        _dyn_np.abs(_dyn_delta[_dyn_seen]),
        _dyn_expected_abs,
        atol=1e-10,
        rtol=0.0,
    ):
        raise RuntimeError(f'{_DYN_LABEL}: branch extension magnitude audit failed')

_dyn_before = _dyn_base.copy()
_dyn_before.to_csv(_DYN_WORK / 'submission_before_dynamic_branch.csv', index=False)
_dyn_final = _dyn_base.copy()
_dyn_final['tvt'] = _dyn_final_v
_dyn_named = _DYN_WORK / 'submission_dynq0261_hidden_dynamic.csv'
_dyn_final.to_csv(_dyn_named, index=False)
_dyn_final.to_csv(_DYN_SUB, index=False)

_EXPERIMENT_SUMMARY = {
    'experiment': _DYN_LABEL,
    'hidden_test_compatible': True,
    'visible_shape_constants_used': False,
    'source_file_sha': _dyn_sha(_DYN_WORK / 'submission_before_dynamic_branch.csv'),
    'source_prediction_sha': _dyn_prediction_sha(_dyn_base_v),
    'applied_branch_count': int(len(_dyn_rows)),
    'applied_branches': _dyn_rows,
    'additional_shift_magnitude_ft': float(_DYN_EXTRA_MAGNITUDE_FT),
    'changed_rows': int(_dyn_np.count_nonzero(_dyn_delta)),
    'unchanged_rows': int(len(_dyn_delta) - _dyn_np.count_nonzero(_dyn_delta)),
    'non_branch_max_abs_move_ft': (
        float(_dyn_np.max(_dyn_np.abs(_dyn_delta[~_dyn_seen])))
        if bool((~_dyn_seen).any()) else 0.0
    ),
    'final_file_sha': _dyn_sha(_DYN_SUB),
    'final_prediction_sha': _dyn_prediction_sha(_dyn_final_v),
    'named_output': str(_dyn_named),
}
with open(_DYN_WORK / 'dynq0261_hidden_dynamic_summary.json', 'w', encoding='utf-8') as f:
    _dyn_json.dump(_EXPERIMENT_SUMMARY, f, indent=2, sort_keys=True)
print(
    _DYN_LABEL,
    'hidden-dynamic branch transaction:',
    _dyn_json.dumps(_EXPERIMENT_SUMMARY, indent=2, sort_keys=True),
    flush=True,
)
