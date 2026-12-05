create policy own_assignments on dealpilot.partner_access for select to dealpilot_intake using(
business_id=dealpilot.tenant_id() and user_id=nullif(current_setting('dealpilot.user_id',true),'')::uuid);
create function dealpilot.partner_for(b uuid,v uuid,provider uuid) returns boolean language sql stable set search_path='' as $$
select exists(select from dealpilot.partner_access a join dealpilot.business_memberships m using(business_id,user_id)
 where m.active and a.business_id=b and a.user_id=nullif(current_setting('dealpilot.user_id',true),'')::uuid and
 ((m.role='vendor' and a.vendor_id=provider) or (m.role='venue_manager' and a.venue_id=v))) $$;
create policy vendor_tasks on dealpilot.event_tasks to dealpilot_intake using(dealpilot.partner_for(business_id,null,vendor_id))
 with check(dealpilot.partner_for(business_id,null,vendor_id));
grant insert on dealpilot.venue_availability,dealpilot.venue_rates,dealpilot.vendor_rates to dealpilot_intake;
create policy manager_dates on dealpilot.venue_availability for insert to dealpilot_intake with check(dealpilot.partner_for(business_id,venue_id,null) and supplier_reference is not null);
create policy manager_rates on dealpilot.venue_rates for insert to dealpilot_intake with check(dealpilot.partner_for(business_id,venue_id,null) and supplier_reference is not null);
create policy vendor_prices on dealpilot.vendor_rates for insert to dealpilot_intake with check(dealpilot.partner_for(business_id,null,vendor_id) and supplier_reference is not null);
create index followup_due on dealpilot.followups(due_at) where state='scheduled';
create function dealpilot_gateway.sweep(tenant_code text) returns integer language plpgsql security definer set search_path='' as $$
declare b uuid; n integer;begin
select id into strict b from dealpilot.businesses where code=tenant_code;
with released as (update dealpilot.resource_reservations set released_at=now() where business_id=b
 and released_at is null and expires_at<=now() returning booking_id)
update dealpilot.bookings set status='expired',version=version+1 where business_id=b and id in(select booking_id from released) and status='awaiting_payment';
update dealpilot.action_requests set state='expired' where business_id=b and expires_at<=now() and state='pending';
update dealpilot.followups f set state='cancelled' where business_id=b and state='scheduled' and not exists
(select from dealpilot.consent_records c where c.business_id=b and c.customer_id=f.customer_id and c.purpose='follow_up' and c.allowed);
insert into dealpilot.scheduled_jobs(business_id,kind,action_key,payload,due_at)
 select b,'followup',f.id::text,jsonb_build_object('followup',f.id),f.due_at from dealpilot.followups f
 where f.business_id=b and f.state='scheduled' and f.due_at<=now() on conflict do nothing;
get diagnostics n=row_count;
insert into dealpilot.scheduled_jobs(business_id,kind,action_key,payload,due_at)
 values(b,'daily_review',((now() at time zone 'Asia/Kolkata')::date)::text,'{}',now()) on conflict do nothing;
return n;end $$;
create function dealpilot_gateway.claim_due(tenant_code text) returns table(job uuid,kind text,tenant uuid,actor uuid,attempt int)
 language sql security definer set search_path='' as $$
 with due as(select j.id,m.user_id from dealpilot.scheduled_jobs j join dealpilot.businesses b on b.id=j.business_id
 cross join lateral(select user_id from dealpilot.business_memberships where business_id=b.id and active and role='owner' order by user_id limit 1)m
 where b.code=tenant_code and j.kind in ('daily_review','followup') and j.due_at<=now() and j.state in ('pending','processing')
 and (j.lease_until is null or j.lease_until<=now()) and j.attempts<4 order by j.due_at limit 8 for update of j skip locked)
 update dealpilot.scheduled_jobs j set lease_until=now()+interval '90 seconds',attempts=attempts+1,state='processing'
 from due where due.id=j.id returning j.id,j.kind,j.business_id,due.user_id,j.attempts $$;
revoke all on function dealpilot_gateway.sweep(text),dealpilot_gateway.claim_due(text) from public;
grant execute on function dealpilot_gateway.sweep(text),dealpilot_gateway.claim_due(text) to dealpilot_intake;
