"""Supply a local runtime key to the official docs bridge without command-line secrets."""
import os
import subprocess
from env_support import settings

DG = r'C:\Users\jagap\Documents\Codex\2026-12-03\referenced-chatgpt-conversation-this-is-an\work\tools\bin\dg.exe'
environment = os.environ.copy()
key = settings().get('DEEPGRAM_API_KEY')
if key:
    environment['DEEPGRAM_API_KEY'] = key
raise SystemExit(subprocess.call([DG, '--profile', 'dealpilot', 'mcp'], env=environment))
