# Mission mode companion file
# Saves progress for future

from pathlib import Path
from thermolab import data_path
import json
import math
import os
import tempfile

FILE=data_path('.thermolab_missions.json')
DEFAULT={'unlocked':0,'current':0,'records':{},'answered':{},'completed':[]}

def load():
    try:
        obj=json.loads(FILE.read_text(encoding='utf-8'))
        if isinstance(obj,dict) and all(k in obj for k in DEFAULT):return obj
    except (OSError,ValueError): pass
    return dict(unlocked=0,current=0,records={},answered={},completed=[])

def _json_safe(value):
    """Preserve invalid/tripped runs without writing nonstandard JSON NaN/Inf."""
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def save(data):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    fd,path=tempfile.mkstemp(prefix='.mission_',dir=FILE.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(_json_safe(data),f,indent=2,allow_nan=False)
        os.replace(path,FILE)
    finally:
        if os.path.exists(path):os.unlink(path)


def restart_with_backup(data):
    """Preserve finished progress for later restore (single-user local app)."""
    backup=FILE.with_name('.thermolab_missions_backup.json')
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text(json.dumps(_json_safe(data),indent=2,allow_nan=False),encoding='utf-8')
    blank=load_default()
    save(blank)
    return blank

def backup_available():
    return FILE.with_name('.thermolab_missions_backup.json').exists()

def restore_backup():
    backup=FILE.with_name('.thermolab_missions_backup.json')
    data=json.loads(backup.read_text(encoding='utf-8'))
    save(data)
    return data

def load_default():
    return {'unlocked':0,'current':0,'records':{},'answered':{},'completed':[]}
