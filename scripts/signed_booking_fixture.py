"""Section 17 signed test contract using a generated local secret; the payment row remains provider=fixture."""
import hashlib,hmac,json,secrets
from app.integrations.payments import captured,mock_payment
from app.integrations.calendar import sync
from googleapiclient.errors import HttpError

def pay(db,ctx,booking,event,amount):
    order='order_fixture_'+str(booking)
    body=json.dumps({'event':'payment.captured','payload':{'payment':{'entity':{'id':'pay_'+event,'status':'captured','order_id':order,'currency':'INR','amount':amount}}}}).encode()
    secret=secrets.token_hex(16)
    sig=hmac.new(secret.encode(),body,hashlib.sha256).hexdigest()
    payment_id=captured(body,sig,secret,order,amount)
    return mock_payment(db,ctx,booking,payment_id,amount)

def mirror_fixture(db,ctx,booking):
    current=db.execute("select id,status,starts_at,ends_at from bookings where business_id=%s and id=%s",(ctx.business,booking)).fetchone()
    class Service:
        def __init__(self): self.data={}
        def events(self):return self
        def insert(self,calendarId,body):
            if body['id'] in self.data:
                class Conflict(dict):
                    status=409
                    reason='already exists'
                raise HttpError(Conflict(),b'{}')
            self.data[body['id']]=body
            return self
        def update(self,calendarId,eventId,body):
            assert eventId in self.data
            self.data[eventId]=body
            return self
        def execute(self):return next(iter(self.data.values()))
    service=Service()
    assert sync(service,'offline',current)==sync(service,'offline',current)
    assert len(service.data)==1
