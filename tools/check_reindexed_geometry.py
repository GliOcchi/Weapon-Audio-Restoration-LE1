"""Measure unordered geometry similarity for recooked/reindexed AWM meshes.

Uses the existing bundled NumPy runtime; no dependency installation.
"""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def shape(row):
    v = np.asarray(row['vertices'], dtype=np.float32)
    low, high = v.min(axis=0), v.max(axis=0)
    return (v - (low + high) / 2) / np.linalg.norm(high - low)


def nearest(a, b):
    result = []
    for i in range(0, len(a), 128):
        d = a[i:i+128, None, :] - b[None, :, :]
        result.extend(np.sqrt((d*d).sum(axis=2).min(axis=1)).tolist())
    return np.asarray(result)


def main():
    full = {r['path']: r for r in json.loads((ROOT / 'work/reports/awm-full-mesh-geometry.json').read_text())}
    sources = json.loads((ROOT / 'work/reports/le3-mesh-geometry.json').read_text())
    jobs = json.loads((ROOT / 'work/player-full/rendered.json').read_text())
    rows = []
    for job in jobs:
        if 'identifier-only' not in job['identityEvidence']:
            continue
        a = shape(full[job['mesh']])
        source = next(r for r in sources if r['path'] == job['sourceMesh'] and r['file'] == job['sourcePackage'])
        b = shape(source)
        forward, backward = nearest(a, b), nearest(b, a)
        rows.append({'mesh': job['mesh'], 'sourceMesh': job['sourceMesh'], 'sourcePackage': job['sourcePackage'],
                     'targetVertices': len(a), 'sourceVertices': len(b),
                     'symmetricP99Distance': float(max(np.quantile(forward, .99), np.quantile(backward, .99))),
                     'targetFractionWithin1e4': float((forward < 1e-4).mean()),
                     'sourceFractionWithin1e4': float((backward < 1e-4).mean()),
                     'exactNormalizedPointSets': bool(forward.max() < 1e-4 and backward.max() < 1e-4)})
    report = {'method': 'Symmetric unordered nearest normalized vertex distances; invariant to vertex reindexing and duplicates. Not a topology identity claim.', 'models': rows}
    (ROOT / 'work/reports/player-reindexed-geometry.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
