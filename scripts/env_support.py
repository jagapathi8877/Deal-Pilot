"""Read the deliberately small env-file format used by this setup kit."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / '.env.example'
PRIVATE = ROOT / '.env.local'

def parse(path):
    result = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip() or line.lstrip().startswith('#') or '=' not in line:
            continue
        name, value = line.split('=', 1)
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
        result[name.strip()] = value
    return result

def settings():
    values = parse(TEMPLATE)
    values.update(parse(PRIVATE))
    for key in values:
        if key in os.environ:
            values[key] = os.environ[key]
    return values
