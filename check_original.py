"""Optional exact check using the published MIT-licensed OrcaLoca scorer."""
import csv
import json
import gzip
import subprocess
import sys
from fetch import DATA, get
from locate import ancestors

base = DATA/'published'
rev = 'cbaf265f87c3b046c658727ca1c6601a985f8443'
url = f'https://raw.githubusercontent.com/fishmingyu/OrcaLoca/{rev}/artifact/'
get(url+'parse_output.py', base/'parse_output.py',
    'ca9682d18478b0f9a41f6b4c266c3a0861385c899b581b3f88b81708bcd27729')
get(url+'parse_output_json.py', base/'parse_output_json.py',
    'bf4dd64b05813b44020d401c7532a48644671a58cfd57ca1056dda965334dde1')
gold = base/'assets'/'lite_golden_stats.csv'
get('https://drive.google.com/uc?export=download&id=1D9LWg78K66kHnex5RopBbTu_rwz1fhaS', gold,
    '0caf420aec487636bdadcb7b34761fdd3121fa20e70a467d2e9eda9ea445dc7b')
tasks = json.loads(gzip.decompress((DATA/'cases.json.gz').read_bytes()))
with gold.open(encoding='utf-8') as fp:
    refs = {row['instance_id']:row for row in csv.DictReader(fp)}
count = 0
for t in tasks:
    ref = refs[t['id']]
    assert t['rev'] == ref['base_commit'] and t['repo'] == ref['repo']
    expected = json.loads(ref['parsed_patch'])['diff_locs']
    found = []
    for span in t['gold']['orca']:
        path = ancestors(t['tree'],span)
        nodes = [dict(lineno=a,end_lineno=b,node_name=n,
                      node_type='ClassDef' if kind=='C' else 'FunctionDef') for a,b,n,kind,_ in path]
        found.append(dict(file=t['file'],lineno=span[0],end_lineno=span[1],diff_nodes=nodes))
    assert expected == found, t['id']
    count += len(found)
print(count, 'identical annotated regions')
subprocess.run([sys.executable, str(base/'parse_output_json.py'),'-a',str(base),
                '-l',str(DATA/'search.json')],check=True)
raw = json.loads((base/'assets'/'orcar_parsed_output.json').read_text())
with (DATA/'rebuilt'/'search.csv').open() as stream:
    ours = list(csv.DictReader(stream))
assert len(raw) == len(ours) == 300
for r in ours:
    for k,metric in [('file','file'),('func','function')]:
        matched = raw[r['id']][k][k+'_status'] == 'Matched'
        assert int(r[metric]) == matched, (r['id'],metric)
print('300 file and 300 function indicators agree with the original scorer.')
