"""Local WAHA management. Never print credentials or message contents."""
import argparse
import json
import secrets
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from env_support import ROOT, settings, parse
from set_credential import save_value

PRIVATE = ROOT / '.env.waha'

def request(method, path, body=None, image=False):
    env = settings()
    req = urllib.request.Request(
        'http://127.0.0.1:3001' + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'X-Api-Key': env['WAHA_API_KEY'],
                 'Content-Type': 'application/json',
                 'Accept': 'image/png' if image else 'application/json'},
        method=method)
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read() if image else json.load(response)

def compose(action):
    subprocess.run(['docker','compose','--env-file',str(PRIVATE),'-f',
                    str(ROOT/'compose.waha.yaml'),*action],check=True,cwd=ROOT)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['init','up','stop','status','pair','qr'])
    args=ap.parse_args()
    if args.action=='init':
        env=settings()
        for name in ['WAHA_API_KEY','WAHA_WEBHOOK_HMAC_SECRET']:
            if not env.get(name): save_value(name,secrets.token_hex(32))
        env=settings()
        old=parse(PRIVATE) if PRIVATE.exists() else {}
        image=subprocess.check_output(['docker','image','inspect',
            'devlikeapro/waha:latest','--format','{{index .RepoDigests 0}}'],text=True).strip()
        values={'WAHA_IMAGE':image,'WAHA_API_KEY':env['WAHA_API_KEY'],
            'WAHA_DASHBOARD_USERNAME':'dealpilot',
            'WAHA_DASHBOARD_PASSWORD':old.get('WAHA_DASHBOARD_PASSWORD') or secrets.token_hex(24),
            'WHATSAPP_SWAGGER_USERNAME':'dealpilot',
            'WHATSAPP_SWAGGER_PASSWORD':old.get('WHATSAPP_SWAGGER_PASSWORD') or secrets.token_hex(24),
            'WAHA_DASHBOARD_ENABLED':'true','WHATSAPP_SWAGGER_ENABLED':'true',
            'WHATSAPP_DEFAULT_ENGINE':'WEBJS','WAHA_PRINT_QR':'false',
            'WAHA_LOG_LEVEL':'warn','WAHA_LOG_FORMAT':'JSON',
            'WAHA_BASE_URL':'http://localhost:3001','WAHA_CLIENT_DEVICE_NAME':'DealPilot Development',
            'WHATSAPP_RESTART_ALL_SESSIONS':'true','TZ':'Asia/Kolkata'}
        PRIVATE.write_text(''.join(k+'='+json.dumps(v)+'\n' for k,v in values.items()),encoding='utf-8')
        save_value('WAHA_BASE_URL','http://localhost:3001')
        save_value('WAHA_SESSION','default')
        compose(['config','--quiet'])
        print(json.dumps({'configuration_valid':True,'image_pinned':image,'secrets_displayed':False}))
    elif args.action=='up': compose(['up','-d','--wait','--wait-timeout','180'])
    elif args.action=='stop': compose(['stop'])
    elif args.action=='status':
        rows=request('GET','/api/sessions?all=true')
        print(json.dumps({'sessions':[{'name':x['name'],'status':x['status']} for x in rows]}))
    elif args.action=='pair':
        rows=request('GET','/api/sessions?all=true')
        existing=next((x for x in rows if x['name']=='default'),None)
        if existing is None:
            value=request('POST','/api/sessions',{'name':'default','start':True,'config':{'webhooks':[]}})
        elif existing['status'] in ['STOPPED','FAILED']:
            value=request('POST','/api/sessions/default/start',{})
        else: value=existing
        print(json.dumps({'session':'default','status':value.get('status')}))
    elif args.action=='qr':
        image=request('GET','/api/default/auth/qr',image=True)
        folder=ROOT/'.waha';folder.mkdir(exist_ok=True)
        target=folder/'pairing-qr.png';target.write_bytes(image)
        print(json.dumps({'qr_file':str(target),'scan_in':'WhatsApp > Linked devices > Link a device'}))

if __name__=='__main__':
    try: main()
    except urllib.error.HTTPError as e:
        print(json.dumps({'ok':False,'http_status':e.code}));raise SystemExit(1)
    except Exception as e:
        print(json.dumps({'ok':False,'error_type':type(e).__name__}));raise SystemExit(1)
