alter table dealpilot.payment_intents add column created_by uuid;
alter table dealpilot.payment_intents add foreign key(business_id,created_by) references dealpilot.business_memberships(business_id,user_id);
create table dealpilot.payment_webhook_receipts (
 business_id uuid not null, event_ref text not null, order_ref text not null references dealpilot.payment_intents(order_ref),
 body_digest bytea not null, outcome text not null, primary key(business_id,event_ref));
alter table dealpilot.payment_webhook_receipts enable row level security;
grant select,insert on dealpilot.payment_webhook_receipts to dealpilot_intake;
create policy payment_receiver on dealpilot.payment_webhook_receipts to dealpilot_intake using (dealpilot.owner_of(business_id)) with check(dealpilot.owner_of(business_id));
create function dealpilot_gateway.test_order_actor(tenant_code text, order_id text) returns uuid language sql stable security definer set search_path='' as $$
 select i.created_by from dealpilot.payment_intents i join dealpilot.businesses b on b.id=i.business_id
 join dealpilot.business_memberships m on m.business_id=i.business_id and m.user_id=i.created_by and m.active and m.role='owner'
 where b.code=tenant_code and i.order_ref=order_id and i.test_mode $$;
revoke all on function dealpilot_gateway.test_order_actor(text,text) from public;
grant execute on function dealpilot_gateway.test_order_actor(text,text) to dealpilot_intake;
