-- The verified intake operates only on a customer's accepted, current quotation.
create function dealpilot.authorized_hold(qid uuid) returns boolean language plpgsql security definer set search_path='' as $$
declare q dealpilot.quotations;bk dealpilot.bookings;p dealpilot.business_policies;v uuid;begin
 select * into strict q from dealpilot.quotations where id=qid and business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id() and valid_until>now();
 select * into strict p from dealpilot.business_policies where business_id=q.business_id order by version desc limit 1;
 if not (p.permissions->>'holds')::boolean or q.policy_version<>p.version then return false;end if;
 if exists(select from dealpilot.wedding_requirements w where w.business_id=q.business_id and w.lead_id=q.lead_id and w.version>q.requirement_version) then return false;end if;
 select * into strict bk from dealpilot.bookings where business_id=q.business_id and quote_id=q.id and customer_id=q.customer_id and purpose='wedding' and status='pending_approval' for update;
 perform pg_advisory_xact_lock(hashtextextended(bk.resource_id::text,0));
 if exists(select from dealpilot.resource_reservations where business_id=bk.business_id and booking_id=bk.id) then return false;end if;
 begin
 insert into dealpilot.resource_reservations(business_id,customer_id,booking_id,resource_id,slot,expires_at) values(bk.business_id,bk.customer_id,bk.id,bk.resource_id,bk.slot,now()+interval '30 minutes');
 for v in select distinct (item->>'vendor_id')::uuid from jsonb_array_elements(q.rate_evidence) item order by 1 loop
 insert into dealpilot.vendor_reservations(business_id,booking_id,vendor_id,slot) values(bk.business_id,bk.id,v,bk.slot);
 end loop;
 exception when exclusion_violation then return false;end;
 return true;end $$;
revoke all on function dealpilot.authorized_hold(uuid) from public;
grant execute on function dealpilot.authorized_hold(uuid) to dealpilot_intake;
