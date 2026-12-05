-- Runtime uses a non-superuser login and transaction-local verified scope.
alter table dealpilot.business_policies add column permissions jsonb not null default
'{"enquiries":true,"qualify":true,"venues":true,"packages":true,"vendor_quotes":true,"visits":true,"followups":true,"holds":false,"discounts":false,"confirm_bookings":false,"vendor_expenses":false}';
alter table dealpilot.venue_rates add column supplier_reference text;
alter table dealpilot.vendor_rates add column supplier_reference text;
alter table dealpilot.venue_availability add column supplier_reference text;
alter table dealpilot.quotations add column agreed_terms jsonb;
create table dealpilot.package_terms (
 business_id uuid not null references dealpilot.businesses, version int not null,
 guests int4range not null, selling_paise bigint not null check(selling_paise>0),
 terms jsonb not null, primary key(business_id,version,guests)
);
create table dealpilot.action_requests (
 id uuid primary key default gen_random_uuid(), business_id uuid not null, customer_id uuid not null,
 quote_id uuid not null, quote_version int not null, policy_version int not null,
 kind text not null check(kind in ('discount','booking','vendor_expense')), amount_paise bigint not null check(amount_paise>0),
 state text not null default 'pending' check(state in ('pending','approved','rejected','expired','stale')),
 actor_id uuid, expires_at timestamptz not null, created_at timestamptz not null default now(),
 unique(business_id,id),unique(business_id,customer_id,quote_id,kind,amount_paise),
 foreign key(business_id,customer_id,quote_id,quote_version) references dealpilot.quotations(business_id,customer_id,id,version),
 foreign key(business_id,actor_id) references dealpilot.business_memberships,
 foreign key(business_id,policy_version) references dealpilot.business_policies
);
create table dealpilot.agent_runs (
 id uuid primary key default gen_random_uuid(), business_id uuid not null, customer_id uuid not null,
 event_ref text not null, agents text[] not null, utterance text not null, understood jsonb not null, reply text not null,
 created_at timestamptz not null default now(),
 foreign key(business_id,customer_id) references dealpilot.customers(business_id,id)
);
create table dealpilot.event_tasks (
 id uuid primary key default gen_random_uuid(), business_id uuid not null, booking_id uuid not null, vendor_id uuid not null,
 scope_label text not null, due_at timestamptz not null, state text not null default 'proposed'
 check(state in ('proposed','approved','accepted','declined','complete')), unique(business_id,booking_id,vendor_id),
 foreign key(business_id,booking_id) references dealpilot.bookings(business_id,id),
 foreign key(business_id,vendor_id) references dealpilot.vendors(business_id,id)
);
create table dealpilot.partner_access (
 business_id uuid not null, user_id uuid not null, venue_id uuid, vendor_id uuid,
 check(num_nonnulls(venue_id,vendor_id)=1), unique nulls not distinct(business_id,user_id,venue_id,vendor_id),
 foreign key(business_id,user_id) references dealpilot.business_memberships,
 foreign key(business_id,venue_id) references dealpilot.venues(business_id,id),
 foreign key(business_id,vendor_id) references dealpilot.vendors(business_id,id)
);
create table dealpilot.scheduled_jobs (
 id uuid primary key default gen_random_uuid(), business_id uuid not null references dealpilot.businesses,
 kind text not null, action_key text not null, payload jsonb not null, due_at timestamptz not null,
 lease_until timestamptz, attempts int not null default 0, state text not null default 'pending',
 unique(business_id,kind,action_key)
);
create table dealpilot.expense_records (
 id uuid primary key default gen_random_uuid(),business_id uuid not null, booking_id uuid not null,
 amount_paise bigint not null check(amount_paise>0), receipt_ref text not null,
 unique(business_id,booking_id,receipt_ref),foreign key(business_id,booking_id) references dealpilot.bookings(business_id,id)
);
create function dealpilot.tenant_id() returns uuid language sql stable as $$
select nullif(current_setting('dealpilot.business_id',true),'')::uuid $$;
create function dealpilot.customer_id() returns uuid language sql stable as $$
select nullif(current_setting('dealpilot.customer_id',true),'')::uuid $$;
create function dealpilot.owner_of(b uuid) returns boolean language sql stable as $$
select b=dealpilot.tenant_id() and exists(select from dealpilot.business_memberships where business_id=b and
user_id=nullif(current_setting('dealpilot.user_id',true),'')::uuid and active and role='owner') $$;
do $$ declare t text; begin
 foreach t in array array['package_terms','action_requests','agent_runs','event_tasks','partner_access','scheduled_jobs','expense_records'] loop
 execute format('alter table dealpilot.%I enable row level security',t);
 execute format('grant select,insert,update on dealpilot.%I to dealpilot_intake',t);
 execute format('create policy staff_access on dealpilot.%I to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id))',t);
 end loop;
 foreach t in array array['action_requests','agent_runs'] loop
 execute format('create policy customer_read on dealpilot.%I for select to dealpilot_intake using(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id())',t);
 end loop;
end $$;
create policy requested on dealpilot.action_requests for insert to dealpilot_intake with check(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id() and state='pending' and actor_id is null);
create policy run_customer on dealpilot.agent_runs for insert to dealpilot_intake with check(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id());
create policy price_read on dealpilot.package_terms for select to dealpilot_intake using(business_id=dealpilot.tenant_id());
create policy agreed_followup on dealpilot.followups for insert to dealpilot_intake with check(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id() and state='scheduled');
create policy staff_receipts on dealpilot.inbound_events for select to dealpilot_intake using(dealpilot.active_staff(business_id));
create policy staff_customers on dealpilot.customers for select to dealpilot_intake using(dealpilot.active_staff(business_id));
grant select on dealpilot.customers to dealpilot_intake;
grant insert on dealpilot.business_policies,dealpilot.pricing_policies to dealpilot_intake;
create policy owner_policy on dealpilot.business_policies for insert to dealpilot_intake with check(dealpilot.owner_of(business_id));
create policy owner_prices on dealpilot.pricing_policies for insert to dealpilot_intake with check(dealpilot.owner_of(business_id));
do $$ declare t text; begin foreach t in array array['checkpoints','checkpoint_writes','checkpoint_blobs'] loop
 execute format('create policy customer_checkpoint on dealpilot_checkpoints.%I to dealpilot_intake using(thread_id=dealpilot.tenant_id()::text||'':''||dealpilot.customer_id()::text) with check(thread_id=dealpilot.tenant_id()::text||'':''||dealpilot.customer_id()::text)',t);
end loop;end $$;

-- Entry points use trusted server credentials and provider-verified identities only.
create function dealpilot_gateway.customer_session(bcode text,p text,a text,s text,h text)
returns table(b uuid,c uuid,identity_id uuid) language plpgsql security definer set search_path='' as $$
declare tenant uuid; cid uuid; iid uuid; begin
 select id into strict tenant from dealpilot.businesses where code=bcode;
 perform pg_advisory_xact_lock(hashtextextended(p||':'||a||':'||s||':'||h,0));
 select i.id,i.customer_id into iid,cid from dealpilot.channel_identities i where i.business_id=tenant and
 (i.provider,i.account_ref,i.sender_ref,i.chat_ref)=(p,a,s,h) and i.active;
 if iid is null then
 insert into dealpilot.customers(business_id,code) values(tenant,gen_random_uuid()::text) returning id into cid;
 insert into dealpilot.channel_identities(business_id,provider,account_ref,sender_ref,chat_ref,customer_id)
 values(tenant,p,a,s,h,cid) returning id into iid;
 end if;
 if cid is null then raise exception 'customer identity required';end if;
 return query select tenant,cid,iid; end $$;
create function dealpilot_gateway.membership(subject uuid,bcode text) returns table(b uuid,r text)
language sql stable security definer set search_path='' as $$
 select m.business_id,m.role from dealpilot.business_memberships m join dealpilot.businesses t on t.id=m.business_id
 where t.code=bcode and m.user_id=subject and m.active $$;
create function dealpilot_gateway.owner_subject(bcode text,s text,h text) returns uuid
language sql stable security definer set search_path='' as $$
 select i.user_id from dealpilot.channel_identities i join dealpilot.businesses t on t.id=i.business_id
 join dealpilot.business_memberships m on (m.business_id,m.user_id)=(i.business_id,i.user_id)
 where t.code=bcode and i.provider='telegram' and i.account_ref='owner' and i.sender_ref=s and i.chat_ref=h and i.active and m.active and m.role='owner' $$;
grant usage on schema dealpilot_gateway to dealpilot_intake;
revoke all on function dealpilot_gateway.customer_session(text,text,text,text,text),dealpilot_gateway.membership(uuid,text),dealpilot_gateway.owner_subject(text,text,text) from public;
grant execute on function dealpilot_gateway.customer_session(text,text,text,text,text),dealpilot_gateway.membership(uuid,text),dealpilot_gateway.owner_subject(text,text,text) to dealpilot_intake;
