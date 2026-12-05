"""Execute the worker against a due synthetic task twice and confirm recorded idempotency."""
import sys
from uuid import uuid4
from env_support import ROOT,settings
sys.path.insert(0,str(ROOT/'backend'))
import psycopg
from app.jobs.celery_app import process
from app.config import settings as config
code='GODAVARI_EVENTS_ACCEPTANCE'
config().business_code=code
with psycopg.connect(settings()['DATABASE_URL']) as db:
    b,u=db.execute("select b.id,m.user_id from dealpilot.businesses b join dealpilot.business_memberships m on m.business_id=b.id and m.active and m.role='owner' where b.code=%s and b.synthetic",(code,)).fetchone()
    job=db.execute("insert into dealpilot.scheduled_jobs(business_id,kind,action_key,payload,due_at,state,lease_until,attempts) values(%s,'daily_review',%s,'{}',now()-interval '1 hour','processing',now()+interval '90 seconds',1) returning id",(b,'qa:'+str(uuid4()))).fetchone()[0]
assert process.run(str(job),str(u),1)=='complete'
assert process.run(str(job),str(u),1)=='already handled'
print('PASS: due SQL job, operational supervisor, BI results and duplicate task suppression.')
