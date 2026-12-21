"""Rerun static localization from the compact input or rebuilt full artifacts."""
from pathlib import Path
import argparse
import csv
import gzip
import json

from locate import filestring, positions, score, score_search, symbols

ROOT = Path(__file__).resolve().parent
METHODS = ('SWE-agent', 'Agentless', 'RepoGraph', 'OrcaLoca')
ALL = METHODS + ('A0',)


def dump(folder, name, rows):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/(name+'.csv')).open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def reference_count(value, size):
    # A printed percentage is only converted if it implies exactly one count.
    places = len(value.split('.')[1])
    valid = [n for n in range(size+1) if f'{100*n/size:.{places}f}' == value]
    if len(valid) != 1:
        raise ValueError((value, size))
    return valid[0]


def compare(patch, search):
    comparison = []
    with (ROOT/'reference.csv').open() as stream:
        for ref in csv.DictReader(stream):
            tag, group, stage = ref['model'], ref['group'], ref['stage']
            rows = search if stage == 'search' else patch[tag]
            if group != 'all':
                rows = [r for r in rows if r['resolved'] == (group == 'pass')]
            n = len(rows)
            assert n == int(ref['n'])
            for metric in ['file','function','line','resolved']:
                orig = ref[metric+('_n' if metric=='resolved' else '_pct')]
                if not orig:
                    continue
                key = 'ranges' if stage == 'parsed' and metric == 'file' else metric
                reported = int(orig) if metric == 'resolved' else reference_count(orig,n)
                actual = sum(r[key] for r in rows)
                comparison.append(dict(study=ref['study'], table=ref['table'], model=tag,
                                       stage=stage, group=group, metric=metric, n=n,
                                       published=orig, reported_count=reported, rerun_count=actual,
                                       rerun_pct=f'{100*actual/n:.2f}', delta_n=actual-reported,
                                       delta_pp=f'{100*(actual-reported)/n:.2f}'))
    return comparison


def main(tasks, outputs, dest):
    keys = {t['id'] for t in tasks}
    assert len(keys) == len(tasks) == 300 and keys == set(outputs)
    patch = {m: [score(t, m) for t in tasks] for m in ALL}
    search = [score_search(t, outputs[t['id']]['bug_locations']) for t in tasks]
    dump(dest, 'by_issue', [r for rows in patch.values() for r in rows])
    dump(dest, 'search', search)
    dump(dest, 'comparison', compare(patch, search))
    with (ROOT/'precision_reference.csv').open() as fp:
        ref = next(csv.DictReader(fp))
    value = 100 * sum(r['precision'] for r in search) / len(search)
    dump(dest,'precision',[dict(**ref, rerun_pct=f'{value:.6f}',empty=sum(not r['n_symbols'] for r in search),
                               rounded_agreement=f'{value:.2f}'==ref['reported_pct'])])
    totals, diagnostics, shifts, transitions = [], [], [], []
    for m in ALL:
        rows = patch[m]
        totals.append(dict(model=m, n=len(rows), **{k:sum(r[k] for r in rows)
                           for k in ['file','function','line','resolved','recorded','nonempty','ranges']}))
        for t, r in zip(tasks, rows):
            g, p = t['gold'], t['models'][m]
            old = positions(g['spans'])
            if g['mismatch']:
                aligned = symbols(t['tree'],g['aligned'])
                hit = r['file'] and aligned <= symbols(t['tree'],p['orca'],True)
                shifts.append(dict(model=m,id=t['id'],offsets='|'.join(map(str,g['offsets'])),
                                   original=r['gold_symbols'],aligned=filestring(aligned),
                                   pred=r['pred_symbols'],before=r['function'],after=int(hit),
                                   line_before=r['line'],line_after=int(positions(g['shifted']) <=
                                                                          positions(p['spans']))))
            diagnostics.append(dict(model=m,id=t['id'],pure_addition_present=int(any(
                a=='gap' for a,b in old)), matched_positions=r['covered_lines'],
                positions=r['gold_lines'],header_only=r['file']-r['ranges'],
                metadata_conflict=int(r['nonempty']==r['no_generation']),
                mismatched_source_lines=p['mismatch']))
        print(totals[-1])
    for key in ['file','function']:
        a, b = search, patch['OrcaLoca']
        transitions.append(dict(metric=key, **{name:sum((u[key],v[key])==pair for u,v in zip(a,b))
            for name,pair in [('both',(1,1)),('search_only',(1,0)),('patch_only',(0,1)),('neither',(0,0))]}))
    dump(dest,'totals',totals)
    dump(dest,'diagnostics',diagnostics)
    dump(dest,'offsets',shifts)
    dump(dest,'stages',transitions)
    for row in transitions:
        print(row)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--rebuilt', action='store_true', help='use regenerated local data')
    cli.add_argument('--out', type=Path, default=ROOT/'results')
    args = cli.parse_args()
    read = ROOT/'data' if args.rebuilt else ROOT
    tasks = json.loads(gzip.decompress((read/'cases.json.gz').read_bytes()))
    outputs = json.loads((read/'search.json').read_text(encoding='utf-8'))
    main(tasks, outputs, args.out)
