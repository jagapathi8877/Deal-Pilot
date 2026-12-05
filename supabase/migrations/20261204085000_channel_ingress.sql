create table dealpilot.message_inbox (
 id uuid primary key default gen_random_uuid(),business_id uuid not null,customer_id uuid not null,identity_id uuid not null,
 provider text not null,account_ref text not null,event_ref text not null,body text not null check(length(body)<=8000),
 state text not null default 'pending' check(state in ('pending','processed','failed')),attempts int not null default 0,
 error_code text,received_at timestamptz not null default now(),unique(business_id,provider,account_ref,event_ref),
 foreign key(business_id,customer_id) references dealpilot.customers(business_id,id),
 foreign key(business_id,identity_id) references dealpilot.channel_identities(business_id,id));
alter table dealpilot.message_inbox enable row level security;
grant select,insert,update on dealpilot.message_inbox to dealpilot_intake;
create policy customer_messages on dealpilot.message_inbox to dealpilot_intake using(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id()) with check(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id());
create policy planner_messages on dealpilot.message_inbox for select to dealpilot_intake using(dealpilot.active_staff(business_id));
create function dealpilot_gateway.message_context(mid uuid,tenant_code text) returns table(provider text,account_ref text,sender_ref text,chat_ref text,event_ref text) language sql security definer set search_path='' as $$
 select i.provider,i.account_ref,i.sender_ref,i.chat_ref,m.event_ref from dealpilot.message_inbox m join dealpilot.channel_identities i on (i.business_id,i.id)=(m.business_id,m.identity_id)
 join dealpilot.businesses b on b.id=m.business_id where m.id=mid and b.code=tenant_code and i.active $$;
create function dealpilot_gateway.overdue_messages(tenant_code text) returns table(id uuid) language sql security definer set search_path='' as $$
 select m.id from dealpilot.message_inbox m join dealpilot.businesses b on b.id=m.business_id where b.code=tenant_code and m.state='pending' and m.attempts<3 and m.received_at<now()-interval '2 minutes' order by m.received_at limit 8 $$;
revoke all on function dealpilot_gateway.message_context(uuid,text),dealpilot_gateway.overdue_messages(text) from public;
grant execute on function dealpilot_gateway.message_context(uuid,text),dealpilot_gateway.overdue_messages(text) to dealpilot_intake;
