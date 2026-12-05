create table dealpilot.visit_slots(
 id uuid primary key default gen_random_uuid(),business_id uuid not null,venue_id uuid not null,
 starts_at timestamptz not null,ends_at timestamptz not null check(ends_at>starts_at),
 available boolean not null,valid_until timestamptz not null,supplier_reference text not null,
 unique(business_id,venue_id,starts_at),foreign key(business_id,venue_id) references dealpilot.venues(business_id,id));
alter table dealpilot.visit_slots enable row level security;
grant select,insert,update on dealpilot.visit_slots to dealpilot_intake;
create policy read_slots on dealpilot.visit_slots for select to dealpilot_intake using(business_id=dealpilot.tenant_id());
create policy manager_slots on dealpilot.visit_slots to dealpilot_intake using(dealpilot.partner_for(business_id,venue_id,null)) with check(dealpilot.partner_for(business_id,venue_id,null));
insert into dealpilot.visit_slots(business_id,venue_id,starts_at,ends_at,available,valid_until,supplier_reference)
select v.business_id,v.id,'2027-02-07 11:00+05:30','2027-02-07 11:30+05:30',true,'2027-02-07 11:00+05:30','Synthetic demonstration appointment'
from dealpilot.venues v join dealpilot.businesses b on b.id=v.business_id where b.synthetic and v.synthetic and v.code in ('RJM_V001','RJM_V002') and b.code in ('GODAVARI_EVENTS','GODAVARI_EVENTS_ACCEPTANCE') on conflict do nothing;

create function dealpilot.confirm_visit(receipt uuid) returns uuid language plpgsql security definer set search_path='' as $$
declare inbound dealpilot.inbound_events; q dealpilot.quotations; slot dealpilot.visit_slots; v dealpilot.venues;
 booking uuid; pol dealpilot.business_policies; begin
 select * into strict inbound from dealpilot.inbound_events i where i.id=receipt and i.business_id=dealpilot.tenant_id() and i.customer_id=dealpilot.customer_id();
 select id into booking from dealpilot.bookings where visit_proposal_receipt_id=receipt;
 if booking is not null then return booking;end if;
 select * into strict q from dealpilot.quotations where id=(inbound.response->'visit'->>'quote')::uuid and business_id=inbound.business_id and customer_id=inbound.customer_id and valid_until>now();
 select * into strict pol from dealpilot.business_policies where business_id=q.business_id order by version desc limit 1;
 if not (pol.permissions->>'visits')::boolean or pol.version<>q.policy_version then raise exception 'visit authorization changed';end if;
 select * into strict v from dealpilot.venues where business_id=q.business_id and id=q.venue_id and approved;
 select * into strict slot from dealpilot.visit_slots where business_id=q.business_id and venue_id=v.id and id=(inbound.response->'visit'->>'slot')::uuid and available and valid_until>now() and starts_at>now() for update;
 insert into dealpilot.bookings(business_id,customer_id,quote_id,quote_version,venue_id,resource_id,purpose,starts_at,ends_at,slot,time_zone,request_key,request_digest,status,visit_proposal_receipt_id)
 values(q.business_id,q.customer_id,q.id,q.version,v.id,v.resource_id,'visit',slot.starts_at,slot.ends_at,tstzrange(slot.starts_at,slot.ends_at,'[)'),'Asia/Kolkata','visit:'||receipt,inbound.message_hash,'confirmed',receipt) returning id into booking;
 insert into dealpilot.resource_reservations(business_id,customer_id,booking_id,resource_id,slot) values(q.business_id,q.customer_id,booking,v.resource_id,tstzrange(slot.starts_at,slot.ends_at,'[)'));
 insert into dealpilot.action_outbox(business_id,customer_id,booking_id,kind,state) values(q.business_id,q.customer_id,booking,'calendar_sync','disabled');
 return booking;end $$;
revoke all on function dealpilot.confirm_visit(uuid) from public;
grant execute on function dealpilot.confirm_visit(uuid) to dealpilot_intake;
create policy sender_staff on dealpilot.channel_identities for select to dealpilot_intake using(dealpilot.active_staff(business_id));
