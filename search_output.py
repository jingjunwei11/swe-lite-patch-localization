"""Read the terminal search result only. Never evaluate a log expression as code."""
import ast
import json
from pathlib import Path
import re

FIELDS = ('file_path', 'class_name', 'method_name')


def terminal(text):
    # Same fields as Orcar.types.BugLocations. No prompts or response text retained.
    before_editor = text.split('LOG_FILE: agentless/', 1)[0]
    found = re.findall(r'\bbug_locations=(\[(?:BugLocations\(.*?\))?\])\s*$', before_editor, re.M)
    if not found:
        raise ValueError("No terminal search record")
    expr = ast.parse(found[-1], mode='eval').body
    if not isinstance(expr, ast.List):
        raise ValueError('Unexpected list')
    out = []
    for value in expr.elts:
        if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                and value.func.id == 'BugLocations' and not value.args):
            raise ValueError("Unexpected location format")
        loc = {k.arg: k.value.value for k in value.keywords if isinstance(k.value, ast.Constant)}
        if set(loc) != set(FIELDS) or not all(isinstance(v, str) for v in loc.values()):
            raise ValueError('Unexpected fields')
        out.append(loc)
    return out


if __name__ == '__main__':
    root = Path(__file__).resolve().parent/'data'
    data = {}
    for f in sorted((root/'trajs').glob('*.traj')):
        try:
            data[f.stem] = dict(bug_locations=terminal(f.read_text(encoding='utf-8')))
        except Exception as exc:
            print(f.stem, exc)
    print('Parsed search results:', len(data))
    if len(data) != 300:
        raise ValueError("Expected 300 terminal results")
    (root/'search.json').write_text(json.dumps(data, sort_keys=True))
