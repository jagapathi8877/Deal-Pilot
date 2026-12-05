"""Manage local prerequisites without printing private Compose settings."""
import argparse,subprocess
from env_support import ROOT

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('action',choices=['up','stop','status','documents'])
action=ap.parse_args().action
base=['docker','compose','--env-file',str(ROOT/'.env.services'),'-f',str(ROOT/'compose.services.yaml')]
commands={'up':['--profile','monitoring','up','-d','--wait','redis','flower'],
          'stop':['--profile','monitoring','stop'],
          'status':['--profile','monitoring','ps'],
          'documents':['run','--rm','tools','python','/work/local_tool_smoke.py']}
raise SystemExit(subprocess.call(base+commands[action],cwd=ROOT))
