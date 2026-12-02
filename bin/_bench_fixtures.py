"""Synthetic OFFLINE fixtures only. Never use these attestations for real research."""
from pathlib import Path
from _common import atomic_write_json, read_jsonl, sha256_file
from research_contracts import input_hashes


def claims(root: Path):
    atomic_write_json(root / 'method/claims.json', {'claims': [{
        'id': 'C1', 'kind': 'hypothesis', 'status': 'unverified',
        'statement': 'Changing the toy loss may improve validation score.',
        'falsification': {'metric': 'val_map', 'comparison': 'paired baseline', 'failure_rule': 'mean gain <= 0'}
    }]})


def review(root: Path, target='method'):
    """Simulated reviewer output for deterministic test fixtures, with actual input hashes."""
    destination = 'literature' if target == 'gap' else 'method' if target == 'method' else 'paper'
    record = {'review': {'scores': {f'D{i}': 4 for i in range(1, 7)}, 'issues': [], 'recommendation': 'GO'},
              'verdict': 'GO', 'input_hashes': input_hashes(root, target), 'reviewer_backend': 'synthetic-offline-fixture'}
    atomic_write_json(root / destination / 'critic_review.json', record)


def protocol(root: Path, name, baseline_run_id=None):
    if not (root / 'method/claims.json').is_file():
        claims(root)
    path = root / 'method' / f'{name}_protocol.json'
    record = {'purpose': 'confirmatory', 'hypothesis_id': 'C1', 'metric_key': 'val_map',
              'direction': 'maximize', 'seeds': [0, 1, 2], 'dataset': 'synthetic-toy', 'split': 'validation-v1'}
    if baseline_run_id:
        record['baseline_run_id'] = baseline_run_id
    atomic_write_json(path, record)
    return path


def paper_sources(root: Path, base_id, candidate_id):
    runs = {r['run_id']: r for r in read_jsonl(root / 'experiments/trajectory.jsonl')}
    rows = {}
    for ident, label, run_id in [('baseline', 'Baseline', base_id), ('ours', 'Ours', candidate_id)]:
        rows[ident] = {'label': label, 'experiment': runs[run_id]['experiment'],
                       'dataset': 'synthetic-toy', 'split': 'validation-v1',
                       'cells': [{'column': 1, 'values': [{'run_id': run_id, 'metric_key': 'val_map', 'scale': 1, 'decimals': 1}]}]}
    atomic_write_json(root / 'paper/table_sources.json', {'rows': rows})
    path = root / 'paper/main.tex'
    tex = path.read_text(encoding='utf-8')
    tex = tex.replace('\nBaseline &', '\n% labrow:baseline\nBaseline &').replace('\nOurs &', '\n% labrow:ours\nOurs &')
    path.write_text(tex, encoding='utf-8')
    figures = [{'artifact': f.relative_to(root).as_posix(), 'sha256': sha256_file(f),
                'reviewer': 'synthetic-offline-fixture', 'status': 'pass', 'issues': []}
               for f in (root / 'paper/figures').glob('*') if f.suffix in ('.png', '.pdf', '.jpg')]
    atomic_write_json(root / 'paper/figure_review.json', {'figures': figures})
    review(root, 'paper')
