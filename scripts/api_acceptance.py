"""HTTP/API acceptance with an injected verified subject and live SQL. No login token is minted."""
import sys
from uuid import uuid4
from env_support import ROOT,settings
sys.path.insert(0,str(ROOT/'backend'))
from fastapi.testclient import TestClient
from app.main import app,identity
import psycopg

def run():
    env=settings()
    with psycopg.connect(env['DATABASE_URL']) as db:
        user=db.execute("select m.user_id from dealpilot.business_memberships m join dealpilot.businesses b on b.id=m.business_id where b.code='GODAVARI_EVENTS' and m.active and role='owner'").fetchone()[0]
    with TestClient(app) as api:
        assert api.get('/api/me').status_code==401
        assert api.get('/api/me',headers={'Authorization':'Bearer invalid-fixture'}).status_code==401
        app.dependency_overrides[identity]=lambda:uuid4()
        assert api.get('/api/desk/overview').status_code==403
        app.dependency_overrides[identity]=lambda:user
        try:
            assert api.get('/api/me').json()['role']=='owner'
            for key in ('overview','crm','venues','calendar','packages','vendors','sales','profitability','operations','payments','approvals','monitoring','settings'):
                result=api.get('/api/desk/'+key)
                assert result.status_code==200,(key,result.status_code)
            assert len(api.get('/api/desk/venues').json())==5
            assert sum(api.get('/api/desk/settings').json()['permissions'].values())==7
            choices=api.get('/api/vendor-quotes',params={'day':'2027-02-14','service':'decoration'}).json()
            assert len(choices)==2 and choices[0]['amount_paise']==3500000
            assert api.get('/api/partner').status_code==403
        finally:app.dependency_overrides.clear()
    print('PASS: 13 authenticated desk routes, invalid Supabase token, unknown member denial, planner/partner separation, real vendor comparison.')
if __name__=='__main__':run()
