create table dealpilot.voice_receipts(
 business_id uuid not null, customer_id uuid not null,event_ref text not null,transcript text not null,
 expires_at timestamptz not null,consumed boolean not null default false,
 primary key(business_id,customer_id,event_ref),foreign key(business_id,customer_id) references dealpilot.customers(business_id,id));
alter table dealpilot.voice_receipts enable row level security;
grant select,insert,update on dealpilot.voice_receipts to dealpilot_intake;
create policy own_voice on dealpilot.voice_receipts to dealpilot_intake using(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id())
 with check(business_id=dealpilot.tenant_id() and customer_id=dealpilot.customer_id());
