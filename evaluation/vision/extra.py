"""Read-only supplemental audit. Run `python evaluation/vision/extra.py DIR`.

Only NumPy and the standard library. Complements vision/audit.py. Fixed exclusion
IDs come from the pixel review. No pixel re-hashing, retraining or PDF parsing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np


METHODS = 'CE W05 W RS FL LA05 LA LA15'.split()
LABEL_HASH = {10: '3edb456524d5918aefded81f5aef7c32efab2a788211df998a4eb0c8957baa1f',
              100: '75e380d51ae23ac7a9861b27461653bcfb0bc33b5ba3d2e289b76b025197c81f'}
MATCHES = [1100, 1357, 2615, 2996, 3499, 3932, 4716, 5564, 6526, 9524]
EXCLUDE = sorted(MATCHES + [6709, 7715])
STRICT = sorted(EXCLUDE + [3438, 4654])
CONTROL_HEADER = '数据集 骨干 比例 全量 近均衡 长尾_CE 长尾_RS 长尾_LA'
HEADERS = {
    'members': '数据集 比例 总数 基数 余数 共有 替换 重合率',
    'coverage': '数据集 骨干 种子 未报 获命中 未报组 其余组 合计',
    'matched': CONTROL_HEADER, 'cleancontrol': CONTROL_HEADER,
    'parts': '数据集 骨干 比例 全量减近均衡 减_CE 减_RS 减_LA',
    'strict': '骨干 策略 官方集 去重后 严格剔除',
    'pixels': '骨干 策略 原集合 去重后 差值 最大绝对差',
    'moves': '数据集 骨干 均正确 纠正 新增错误 均错误',
    'prior': '数据集 骨干 策略 均匀 混合 训练先验',
    'example': '秩 类别 样本数 CE_命中 误报 LA_命中 误报 LA15_命中 误报',
}


def require(ok, where):
    if not ok:
        raise ValueError(where)


def compare(actual, expected, path):
    if isinstance(expected, np.generic):
        expected = expected.item()
    require(type(actual) is type(expected), path + ' type')
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), path + ' keys')
        for key in expected:
            compare(actual[key], expected[key], path + '.' + key)
    elif isinstance(expected, list):
        require(len(actual) == len(expected), path + ' length')
        for i, item in enumerate(expected):
            compare(actual[i], item, f'{path}[{i}]')
    elif isinstance(expected, float):
        require(abs(actual - expected) < 1e-10, path)
    else:
        require(actual == expected, path)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON key')
    return result


def table_check(root, rows):
    with zipfile.ZipFile(root / 'latex-source.zip') as archive:
        for key, header in HEADERS.items():
            name = key + '.tex'
            require(archive.namelist().count(name) == 1, name + ' missing or duplicate')
            require(archive.getinfo(name).file_size < 100000, name + ' size')
            text = archive.read(name).decode('utf-8').splitlines()
            if (root / name).exists():
                require(text == (root / name).read_text('utf-8').splitlines(), name + ' local copy')
            columns = [word.replace('_', ' ') for word in header.split()]
            expected = [r'\begin{tabular}{l' + 'r' * (len(columns)-1) + '}', r'\toprule',
                        ' & '.join(columns) + r' \\', r'\midrule']
            expected.extend(' & '.join(map(str, row)) + r' \\' for row in rows[key])
            expected.extend([r'\bottomrule', r'\end{tabular}'])
            compare(text, expected, name)


def membership(c, a, control):
    """Recreate per-image within-class positions, then compare all mask bits."""
    ds = f'C{c}'
    labels, truth = a['labels'], a['truth']
    require(hashlib.sha256(labels.tobytes() + truth.tobytes()).hexdigest() == LABEL_HASH[c], ds+' labels')
    require(control.shape == (2, 5, 50000) and control.dtype == bool, ds+' control shape')
    require(a['train'].shape == (3, 5, 50000) and a['train'].dtype == bool, ds+' train shape')
    pos = np.empty((5, 50000), dtype=int)
    order = np.empty((5, c), dtype=int)
    by_label = np.argsort(labels, kind='stable').reshape(c, -1)
    for s in range(5):
        rng = np.random.default_rng(41+s)
        order[s] = rng.permutation(c)
        for ids in by_label:
            pos[s, rng.permutation(ids)] = np.arange(len(ids))
    require(np.array_equal(a['rank'], order), ds+' rank')
    ranks = order.argsort(1)
    rows = []
    for j, ratio in enumerate([1, 10, 100]):
        profile = np.floor((50000//c) * np.power(float(ratio), -np.arange(c)/(c-1)) + 1e-9).astype(int)
        counts = profile[ranks]
        require(np.array_equal(a['counts'][j], counts), ds+' counts')
        selected = pos < counts[:, labels]
        require(np.array_equal(a['train'][j], selected), ds+' train membership')
        if j == 0:
            continue
        n = int(profile.sum())
        base, rem = divmod(n, c)
        uniform = base + (ranks < rem)
        mask = pos < uniform[:, labels]
        require(np.array_equal(mask, control[j-1]), ds+' control membership')
        shared = int(np.minimum(profile, base + (np.arange(c) < rem)).sum())
        require(np.all((mask & selected).sum(1) == shared), ds+' shared members')
        rows.append([ds, ratio, n, base, rem, shared, n-shared, f'{100*shared/n:.2f}'])
    return rows


def scores(y, p, c, drop=()):
    """All configurations at once. Count (configuration, true, predicted) triples."""
    keep = np.ones(y.size, bool)
    keep[list(drop)] = False
    index = p.reshape(-1, y.size)[:, keep] + c * y[keep].astype(np.int64)
    index += (c*c*np.arange(len(index)))[:, None]
    cm = np.bincount(index.ravel(), minlength=len(index)*c*c).reshape(*p.shape[:-1], c, c)
    tp = cm.diagonal(axis1=-2, axis2=-1)
    out = cm.sum(-2)
    return 200*tp/(out+cm.sum(-1)), tp, out


def spread(v):
    return rf'${v.mean():.2f}\pm {v.std(ddof=1):.2f}$'


def audit(root):
    tabs = {name: [] for name in HEADERS}
    extra = dict(coverage=[], members=tabs['members'], macro=[], filtered=[])
    detail = dict(excluded={}, moves=[], per_decile=[], train_prior_acc=[], clean_macro=[],
                  strict_macro=[], case=[])
    with np.load(root/'control.npz', allow_pickle=False) as data:
        require(sorted(data.files) == sorted(f'C{c}_{k}' for c in [10,100] for k in ['train','pred']),
                'control keys')
        controls = dict(data)
    for c in (10, 100):
        ds = f'C{c}'
        with np.load(root/(ds+'.npz'), allow_pickle=False) as data:
            a = dict(data)
        tabs['members'].extend(membership(c, a, controls[ds+'_train']))
        y, p, u = a['truth'], a['pred'], controls[ds+'_pred']
        for arr, shape in [(p, (2,3,5,8,10000)), (u, (2,2,5,10000))]:
            require(arr.shape == shape and arr.dtype == np.uint8 and arr.max() < c, ds+' predictions')
        drop, strict = (EXCLUDE, STRICT) if c == 100 else ([], [])
        detail['excluded'][ds] = dict(exclude=drop, strict=strict, matched=MATCHES if drop else [],
                                     repeated_train=14 if drop else 0, repeated_test=[6709,7715] if drop else [])
        f, hits, out = scores(y, p[:,2], c)
        clean = scores(y, p[:,2], c, drop)[0].mean(-1)
        filtered = scores(y, p[:,2], c, strict)[0].mean(-1)
        detail['clean_macro'].append(clean.tolist())
        detail['strict_macro'].append(filtered.tolist())
        recall = hits / np.bincount(y)
        ranked = np.take_along_axis(recall, a['rank'][None,:,None,:], -1)
        detail['per_decile'].append((100*ranked.reshape(2,5,8,10,-1).mean(-1)).tolist())
        prior = 100*(recall*a['counts'][2,:,None,:]).sum(-1)/a['counts'][2].sum(-1)[:,None]
        detail['train_prior_acc'].append(prior.tolist())
        paired = 2*(p[:,2,:,0] != y).astype(int) + (p[:,2,:,6] != y)
        moves = [np.bincount(row.ravel(), minlength=4)[[0,2,1,3]].tolist() for row in paired]
        detail['moves'].append(moves)
        joint = np.stack([np.broadcast_to(p[:,0:1,:,0], u.shape), u,
                          p[:,1:,:,0], p[:,1:,:,3], p[:,1:,:,6]], axis=3)
        values = scores(y, joint, c)[0].mean(-1)
        trimmed = scores(y, joint, c, strict)[0].mean(-1)
        extra['macro'].append(values.tolist())
        for b, model in enumerate(['R18','MV2']):
            tabs['moves'].append([ds,model,*moves[b]])
            for j, ratio in enumerate([10,100]):
                key = [ds, model, ratio]
                tabs['matched'].append(key + [f'{v:.2f}' for v in values[b,j].mean(0)])
                row = key + [f'{v:.2f}' for v in trimmed[b,j].mean(0)]
                extra['filtered'].append(row)
                if drop:
                    tabs['cleancontrol'].append(row)
                diff = values[b,j][:,[0,1,1,1]] - values[b,j][:,1:]
                tabs['parts'].append(key + [spread(v) for v in diff.T])
            for s in range(5):
                missing = out[b,s,6] == 0
                recovered = missing & (hits[b,s,3] > 0)
                gain = f[b,s,3] - f[b,s,6]
                components = (gain[missing].sum()/c, gain[~missing].sum()/c, gain.mean())
                row = [ds,model,41+s,int(missing.sum()),int(recovered.sum()),
                       *(f'{x:.4f}' for x in components)]
                extra['coverage'].append(row)
                if drop:
                    tabs['coverage'].append(row)
            for m, method in enumerate(METHODS):
                raw = (f[b,:,m]/100).mean(-1)*100
                if drop:
                    alt = clean[b,:,m]
                    delta = alt - raw
                    tabs['pixels'].append([model, method, f'{raw.mean():.2f}', f'{alt.mean():.2f}',
                                           f'{delta.mean():+.4f}', f'{abs(delta).max():.4f}'])
                    if m in [0,3,6]:
                        tabs['strict'].append([model, method, *(f'{x.mean():.4f}' for x in
                                                             [raw, alt, filtered[b,:,m]])])
                if m in [0,2,3,6,7]:
                    x = (100*(p[b,2,:,m] == y).mean(-1)).mean()
                    z = prior[b,:,m].mean()
                    tabs['prior'].append([ds, model, method, f'{x:.2f}', f'{(x+z)/2:.2f}', f'{z:.2f}'])
                if c == 10 and b == 0 and m in [0,6,7]:
                    for rank, k in enumerate(a['rank'][0]):
                        info = [rank+1,k,a['counts'][2,0,k]]
                        pair = [hits[0,0,m,k], out[0,0,m,k]-hits[0,0,m,k]]
                        detail['case'].append([method,*info,*pair,f[0,0,m,k]])
                        if m == 0:
                            tabs['example'].append(info)
                        tabs['example'][rank].extend(pair)
    for name, target in [('detail.json',detail), ('extension.json',extra)]:
        compare(json.loads((root/name).read_text('utf-8'), object_pairs_hook=unique), target, name)
    table_check(root,tabs)
    print(f'OK 20 control masks, 40 control runs, 2 JSON records, {len(tabs)} tables, '
          f'{sum(map(len,tabs.values()))} rows')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    try:
        audit(parser.parse_args().directory)
    except (ValueError, KeyError, OSError, IndexError, EOFError, zipfile.BadZipFile) as exc:
        parser.exit(2, f'REJECT {exc}\n')
