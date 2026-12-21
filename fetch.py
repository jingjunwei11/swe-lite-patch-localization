"""Fetch only the code needed to test reference-set inclusion. Never run a submitted patch."""
from pathlib import Path
import concurrent.futures as cf
import hashlib
import os
import re
import subprocess
import time
from urllib.parse import quote
import duckdb

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
HF = "b0dde1093fe417d83b7184254edf8199c1f0dff5"
LITE = (f"https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/resolve/{HF}/"
        "data/test-00000-of-00001.parquet")
GOLD_HASH = "438e281d80587aa7be470896ce410557002fde02d2ceee3e099331d308f62dd3"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(url, dest, check=None):
    if dest.is_file() and dest.stat().st_size and (not check or digest(dest) == check):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for i in range(5):
        cmd = ["curl", "--compressed", "-fsSL", "--connect-timeout", "12", "--max-time", "120",
               "--max-filesize", "128000000", "--proto", "=https", "-o", str(tmp), url]
        p = subprocess.run(cmd, stderr=subprocess.PIPE, text=True)
        if p.returncode == 0 and tmp.stat().st_size and (not check or digest(tmp) == check):
            tmp.replace(dest)
            return
        time.sleep(1 + 2*i)
    raise RuntimeError(f"{url} -> {dest.name}: {p.stderr.strip() or 'checksum mismatch'}")


def records():
    table = duckdb.read_parquet(str(DATA / "lite.parquet"))
    rows = table.project("instance_id,repo,base_commit,patch").order("instance_id").fetchall()
    if len(rows) != 300 or len({r[0] for r in rows}) != 300:
        raise ValueError("Expected the 300 distinct test IDs")
    for key, repo, rev, gold in rows:
        (file,) = re.findall(r"^--- a/(.+\.py)$", gold, re.M)
        if not re.fullmatch(r"[\w.\-]+", key) or not re.fullmatch("[a-f0-9]{40}", rev):
            raise ValueError(key)
        yield key, repo, rev, file, gold


def sources():
    get(LITE, DATA/"lite.parquet", GOLD_HASH)
    jobs = []
    for key, repo, rev, file, _ in records():
        url = f"https://raw.githubusercontent.com/{repo}/{rev}/{quote(file)}"
        jobs.append((url, DATA/"src"/(key+".py")))
    return jobs


def fetch(jobs, hashes=None):
    failures = []
    with cf.ThreadPoolExecutor(max_workers=int(os.getenv("JOBS", "6"))) as pool:
        futures = [pool.submit(get, url, dst, hashes[str(dst.relative_to(DATA))] if hashes else None)
                   for url, dst in jobs]
        for n, f in enumerate(cf.as_completed(futures), 1):
            try:
                f.result()
            except Exception as exc:
                failures.append(str(exc))
            if n % 50 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} checked", flush=True)
    if failures:
        raise RuntimeError("\n".join(failures))



ARCHIVE = "b11c10091aa5d285a0614604688d59293d813bc8"
ORCA = "dc0f38e7f7c237e98e278ec0368fc65e78c33a1f"
SUBMISSIONS = {
    "SWE-agent": "20240728_sweagent_gpt4o",
    "Agentless": "20241028_agentless-1.5_gpt4o",
    "RepoGraph": "20240808_RepoGraph_gpt4o",
    "A0": "20240630_agentless_gpt4o",
    "OrcaLoca": "20250113_OrcaLoca",
}


def inputs():
    jobs = []
    for tag, folder in SUBMISSIONS.items():
        rev = ORCA if tag == "OrcaLoca" else ARCHIVE
        url = f"https://raw.githubusercontent.com/SWE-bench/experiments/{rev}/evaluation/lite/{folder}/"
        jobs.append((url + "results/results.json", DATA / (tag+".json")))
        jobs.append((url + "all_preds.jsonl", DATA / (tag+".jsonl")))
    return jobs

TRAJ = "7be1717cf564fdab395f22671fd7e470d9cc9520"


def trajectories():
    prefix = (f"https://raw.githubusercontent.com/SWE-bench/experiments/{TRAJ}/"
              "evaluation/lite/20250113_OrcaLoca/trajs/")
    return [(prefix + k + ".traj", DATA/"trajs"/(k+".traj")) for k, *_ in records()]


def all_inputs():
    return sources() + inputs() + trajectories()


if __name__ == "__main__":
    import json
    checks = json.loads((ROOT / "sha256.json").read_text())
    fetch(all_inputs(), checks)
