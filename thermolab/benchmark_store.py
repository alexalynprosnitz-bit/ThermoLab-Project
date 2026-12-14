"""Persist best-feasible-found operating benchmarks by fixed physical scenario.

A benchmark is a searched candidate, NOT a certified global optimum. Stored
benchmarks are invalidated when the search version or frozen scenario changes.
"""
import json
import os
from pathlib import Path
from thermolab import data_path
import tempfile
from thermolab.feasible_benchmark import benchmark_key

FILE = data_path('.thermolab_benchmarks.json')
VERSION = 'bounded_multistart_v8_operational_48'


def get(config):
    try:
        cache=json.loads(FILE.read_text(encoding='utf8'))
        obj=cache.get(json.dumps([VERSION, benchmark_key(config)]))
        return obj if isinstance(obj,dict) and obj.get('best_energy_kWh') is not None else None
    except (OSError, ValueError, TypeError):
        return None


def put(config, result):
    try: cache=json.loads(FILE.read_text(encoding='utf8'))
    except (OSError, ValueError, TypeError): cache={}
    cache[json.dumps([VERSION, benchmark_key(config)])]=result
    FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=FILE.parent,prefix='.benchmark_',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(cache,f,allow_nan=False)
        os.replace(tmp,FILE)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
