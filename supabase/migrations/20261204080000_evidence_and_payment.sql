alter table dealpilot.agent_runs add column private_result jsonb not null default '{}';
create table dealpilot.audit_logs (
 id uuid primary key default gen_random_uuid(), business_id uuid not null references dealpilot.businesses,
 entity text not null, entity_id uuid not null, operation text not null, actor_id uuid, at timestamptz not null default now()
);
alter table dealpilot.audit_logs enable row level security;
grant select on dealpilot.audit_logs to dealpilot_intake;
create policy staff_audit on dealpilot.audit_logs for select to dealpilot_intake using(dealpilot.active_staff(business_id));
create function dealpilot.audit_change() returns trigger language plpgsql security definer set search_path='' as $$
begin insert into dealpilot.audit_logs(business_id,entity,entity_id,operation,actor_id) values(new.business_id,tg_table_name,new.id,tg_op,nullif(current_setting('dealpilot.user_id',true),'')::uuid);return new;end $$;
revoke all on function dealpilot.audit_change() from public;
do $$ declare t text;begin foreach t in array array['quotations','bookings','resource_reservations','event_incidents','event_tasks','payments','action_requests','expense_records','followups','action_outbox'] loop
 execute format('create trigger audit after insert or update on dealpilot.%I for each row execute function dealpilot.audit_change()',t); end loop;end $$;
create table dealpilot.payment_intents(
 business_id uuid not null,booking_id uuid not null,quote_id uuid not null,customer_id uuid not null,quote_version int not null,
 expected_paise bigint not null check(expected_paise>0),currency text not null check(currency='INR'),
 order_ref text not null unique,test_mode boolean not null check(test_mode),primary key(business_id,booking_id,quote_version),
 foreign key(business_id,customer_id,booking_id) references dealpilot.bookings(business_id,customer_id,id),
 foreign key(business_id,customer_id,quote_id,quote_version) references dealpilot.quotations(business_id,customer_id,id,version)
);
alter table dealpilot.payment_intents enable row level security;
grant select,insert on dealpilot.payment_intents to dealpilot_intake;
create policy planner_payment on dealpilot.payment_intents to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
alter table dealpilot.approvals add column expense_reference text;
