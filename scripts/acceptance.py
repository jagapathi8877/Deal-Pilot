"""Run measured local checks and the opted-in SQL/provider checks. Keeps failures visible in a single report."""
import argparse,json,os,subprocess,sys,time
from datetime import datetime,timezone
from env_support import ROOT
from pathlib import Path

def run(live=False):
    py=sys.executable
    results=[]
    def check(name,args,cwd=ROOT):
        start=time.monotonic()
        try:
            cp=subprocess.run(args,cwd=cwd,capture_output=True,encoding='utf8',errors='replace',timeout=420)
            code=cp.returncode
            if code:
                import re
                errors=re.findall(r'^([\w.]+(?:Error|Violation|Timeout|Exception))\s*:',cp.stderr,re.M)
                failure=errors[-1] if errors else 'command failed'
            else:
                failure=None
        except (subprocess.TimeoutExpired,OSError) as exc:
            code=1
            failure=type(exc).__name__
        # Do not persist provider exception bodies, connection strings or process environments.
        record={'check':name,'exit_code':code,'seconds':round(time.monotonic()-start,2)}
        if failure:
            record['error_type']=failure
        results.append(record)
        print(name,'PASS' if not code else 'FAIL',record['seconds'],failure or '',flush=True)
        return code
    check('Backend rules and adapter contracts',[py,'-m','pytest','-q'],ROOT/'backend')
    if live:
        for script in ('check_security','api_acceptance','check_advanced','policy_acceptance','authority_acceptance','ingress_acceptance','acceptance_db','job_acceptance','replay','telegram_remediation_acceptance'):
            check(script,[py,str(ROOT/'scripts'/f'{script}.py')])
    import shutil
    pnpm=shutil.which('pnpm.cmd' if os.name=='nt' else 'pnpm')
    if pnpm:
        for label,cmd in [('Frontend unit tests',['test']),('Frontend lint',['exec','eslint','.']),('Frontend build',['build']),('Browser interactions',['exec','playwright','test'])]:
            check(label,[pnpm,*cmd],ROOT/'frontend')
    else:
        results.append({'check':'Frontend toolchain','exit_code':1,'error_type':'pnpm unavailable'})
    report={'completed_utc':datetime.now(timezone.utc).isoformat(),'live_database_checks':live,'checks':results}
    (ROOT/'evals/acceptance.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return int(any(r['exit_code'] for r in results))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--live',action='store_true')
    sys.exit(run(p.parse_args().live))
