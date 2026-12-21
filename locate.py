"""Project edit spans into the lexical scopes of the base revision.

The scope descent and special rules for insertions implement the semantics
of OrcaLoca/dataset/parse_golden_patch.py and artifact/parse_output_json.py
(MIT, see vendor/LICENSE.OrcaLoca). The line/gap representation is ours.
"""


def ancestors(tree, region):
    left, right, insertion, global_edit = region
    chain = []
    while tree:
        child = next((v for v in tree if v[0] <= left and v[1] >= right), None)
        if child is None:
            break
        chain.append(child)
        tree = child[4]
    if insertion:
        for i, item in enumerate(chain):
            if item[1] == left and item[3] == 'F':
                return chain[:1] if i == 0 and not global_edit else chain[:i]
    return chain


def symbols(tree, regions, candidate=False):
    found = set()
    for span in regions:
        chain = ancestors(tree, span)
        if not chain:
            continue
        name = chain[0][2]
        if len(chain) > 1 and chain[0][3] == 'C':
            if chain[1][3] != 'F':
                continue
            if candidate:
                found.add(name)
            name += '.' + chain[1][2]
        found.add(name)
    return found


def positions(spans):
    result = set()
    for x, y in spans:
        if y == x - 1:
            result.add(('gap', y))
        elif y >= x:
            result.update(('line', n) for n in range(x, y+1))
        else:
            raise ValueError((x, y))
    return result


def filestring(names):
    return '|'.join(sorted(names))


def score(task, tag):
    p, g, tree = task['models'][tag], task['gold'], task['tree']
    file_hit = task['file'] in p['paths']
    gold = symbols(tree, g['orca'])
    pred = symbols(tree, p['orca'], True)
    # Only the reference path can contribute a matching qualified name.
    func_hit = file_hit and gold <= pred
    lines, edited = positions(g['spans']), positions(p['spans'])
    line_hit = file_hit and bool(lines) and lines <= edited
    return dict(model=tag, id=task['id'], file=int(file_hit), function=int(func_hit),
                line=int(line_hit), resolved=int(p['resolved']), recorded=int(p['recorded']),
                nonempty=int(p['nonempty']), no_generation=int(p['no_generation']),
                ranges=int(bool(p['orca'])), gold_symbols=filestring(gold),
                pred_symbols=filestring(pred), gold_lines=len(lines),
                covered_lines=len(lines & edited), path=task['file'])


def score_search(task, locations):
    """Equivalent to the set tests in OrcaLoca artifact/parse_output_json.py."""
    file = task['file']
    targets = {file+':'+x for x in symbols(task['tree'], task['gold']['orca'])}
    paths, names = set(), set()
    for loc in locations:
        path, cls, fun = (loc[k] for k in ('file_path', 'class_name', 'method_name'))
        paths.add(path[1:] if path.startswith('/') else path)
        prefix = path + ':'
        if cls:
            names.add(prefix+cls)
        if fun:
            names.add(prefix+(cls+'.' if cls else '')+fun)
    return dict(id=task['id'],file=int(file in paths),function=int(targets <= names),
                resolved=int(task['models']['OrcaLoca']['resolved']),
                gold_symbols=filestring(targets),pred_symbols=filestring(names),
                paths=filestring(paths), n_symbols=len(names), correct=len(names & targets),
                precision=len(names & targets)/len(names) if names else 1.0)
