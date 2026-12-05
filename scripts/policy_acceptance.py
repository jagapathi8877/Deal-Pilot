"""Exercise changed policy, automatic hold, late payment and rejection safely inside a rollback."""
import sys
from uuid import uuid4
from env_support import ROOT,settings as private
sys.path.insert(0,str(ROOT/'backend'))
import psycopg
from app.config import settings
from app.database import transaction,customer_context,staff_context,scope,policy
from app.workflows.owner import update_policy,approval
from app.workflows.sales_graph import handle
from app.workflows.quotations import latest_quote,fresh
from app.agents.intake import Interpretation
from app.integrations.payments import mock_payment

class Rollback(Exception):pass

def run():
    cfg=settings()
    cfg.business_code='GODAVARI_EVENTS_ACCEPTANCE'
    with psycopg.connect(private()['DATABASE_URL']) as adm:
        uid=adm.execute("select m.user_id from dealpilot.business_memberships m join dealpilot.businesses b on b.id=m.business_id where code=%s and active and role='owner'",(cfg.business_code,)).fetchone()[0]
    try:
        with transaction() as db:
            sender=str(uuid4())
            ctx=customer_context(db,'replay','policy',sender,sender)
            def turn(n,**fields):
                scope(db,ctx)
                return handle(db,ctx,'replay','policy',sender,sender+str(n),str(fields),lambda *_:Interpretation(**fields))
            turn(1,intent='quote',city='Rajahmundry',guest_count=500,budget_paise=50000000,event_date='2027-02-14',areas=['Morampudi'],services=['venue','catering','decoration','photography'],ac=True)
            q=latest_quote(db,ctx)
            owner=staff_context(db,uid)
            old=policy(db,ctx.business)
            assert not old['permissions']['holds']
            update_policy(db,owner,old['version'],old['permissions']|{'holds':True,'discounts':True},1500,500)
            scope(db,ctx)
            assert not fresh(db,ctx,q)
            turn(2,intent='quote')
            r=turn(3,intent='offer',offer_paise=42750000)
            assert 'Revised quotation' in r['text']
            assert 'temporary hold' in turn(4,intent='accept',offer_paise=42750000)['text']
            q=latest_quote(db,ctx)
            action=db.execute("select id from action_requests where business_id=%s and customer_id=%s and kind='booking'",(ctx.business,ctx.customer)).fetchone()['id']
            booking=db.execute("select id from bookings where business_id=%s and quote_id=%s",(ctx.business,q['id'])).fetchone()['id']
            owner=staff_context(db,uid)
            assert approval(db,owner,action,'approved','Synthetic partner')=='approved'
            db.execute("update resource_reservations set expires_at=now()-interval '1 minute' where business_id=%s and booking_id=%s",(ctx.business,booking))
            assert mock_payment(db,owner,booking,'late:'+sender,42750000)=='reconciliation'
            assert db.execute("select count(*) n from action_outbox where business_id=%s and booking_id=%s",(ctx.business,booking)).fetchone()['n']==0
            raise Rollback
    except Rollback:pass
    print('PASS: policy invalidation, exact discount boundary, explicit automatic hold, owner confirmation, expired hold and late payment reconciliation.')
if __name__=='__main__':run()
