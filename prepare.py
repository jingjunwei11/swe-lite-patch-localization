"""Build the small offline input. Parse text and ASTs, never import target projects."""
import ast
from dataclasses import astuple
import gzip
import json
import tokenize
from unidiff import PatchSet

from fetch import DATA, ROOT, SUBMISSIONS, records
from vendor.orca_ranges import get_src_range_from_hunk


def scopes(node):
    # OrcaLoca descends exclusively through direct ClassDef/FunctionDef children.
    return [[child.lineno, child.end_lineno, child.name,
             'C' if isinstance(child, ast.ClassDef) else 'F', scopes(child)]
            for child in ast.iter_child_nodes(node)
            if isinstance(child, (ast.ClassDef, ast.FunctionDef))]


def edits(hunk):
    """Represent substitutions by the removed interval, pure insertions by a gap."""
    cursor = hunk.source_start if hunk.source_length else hunk.source_start + 1
    start = None
    for line in hunk:
        if line.is_context:
            if start is not None:
                yield [start, cursor-1]
                start = None
            cursor += 1
        elif line.is_removed or line.is_added:
            if start is None:
                start = cursor
            cursor += int(line.is_removed)
    if start is not None:
        yield [start, cursor-1]


def compress(text, target, src, gold=False):
    patch = PatchSet(text or '')
    files = [f for f in patch if f.path == target]
    change, orca = [], []
    mismatch, offsets, aligned, shifted = 0, [], [], []
    for f in files:
        for h in f:
            for line in h:
                i = line.source_line_no
                if i is not None and (i < 1 or i > len(src) or src[i-1] != line.value.rstrip('\r\n')):
                    mismatch += 1
            old = [l.value.rstrip('\r\n') for l in h if l.source_line_no is not None]
            a = h.source_start - 1
            off = 0
            if old and src[a:a+len(old)] != old:
                matches = [i-a for i in range(len(src)) if src[i:i+len(old)] == old]
                off = matches[0] if len(matches) == 1 else None
            offsets.append(off)
            change.extend(edits(h))
            shifted.extend([x+(off or 0), y+(off or 0)] for x,y in edits(h))
            orca.extend(astuple(r) for r in get_src_range_from_hunk(h))
            aligned.extend((x.lineno+(off or 0), x.end_lineno+(off or 0),
                            x.is_pure_addition, x.is_global_addition)
                           for x in get_src_range_from_hunk(h))
    if gold and (not change or len(files) != 1 or None in offsets):
        raise ValueError((target, mismatch))
    return dict(paths=sorted({f.path for f in patch}), spans=change, orca=orca, mismatch=mismatch, offsets=offsets, aligned=aligned, shifted=shifted)


def build():
    lookup = {}
    for tag in SUBMISSIONS:
        with (DATA/(tag+'.jsonl')).open(encoding='utf8') as fp:
            items = list(map(json.loads, fp))
        pred = {x['instance_id']: x['model_patch'] or '' for x in items}
        assert len(pred) == len(items)
        status = json.loads((DATA/(tag+'.json')).read_text())
        lookup[tag] = pred, set(status['resolved']), set(status['no_generation'])
    tasks = []
    for key, repo, rev, file, gold in records():
        with tokenize.open(str(DATA/'src'/(key+'.py'))) as fp:
            text = fp.read()
        lines = text.split('\n')
        task = dict(id=key, repo=repo, rev=rev, file=file,
                    tree=scopes(ast.parse(text)), gold=compress(gold, file, lines, True), models={})
        for tag, (pred, resolved, empty) in lookup.items():
            patch = pred.get(key, '')
            task['models'][tag] = dict(compress(patch, file, lines), recorded=key in pred,
                                       nonempty=bool(patch.strip()), resolved=key in resolved,
                                       no_generation=key in empty)
        tasks.append(task)
    keys = {x['id'] for x in tasks}
    for pred, resolved, empty in lookup.values():
        assert set(pred) | resolved | empty <= keys
    return tasks


if __name__ == '__main__':
    raw = json.dumps(build(), separators=(',', ':'), sort_keys=True).encode()
    dest = DATA/'cases.json.gz'
    dest.write_bytes(gzip.compress(raw, mtime=0))
    print(f'{dest.name}: {len(raw):,} uncompressed bytes')
