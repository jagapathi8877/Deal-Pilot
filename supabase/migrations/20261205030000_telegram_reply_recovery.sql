-- Telegram replies use inbox receipts. Legacy processed updates are never automatically resent.
alter table dealpilot.message_inbox
    add column delivery_attempts integer not null default 0 check (delivery_attempts >= 0),
    add column delivery_due_at timestamptz not null default now(),
    add column delivery_started_at timestamptz,
    add column delivery_error text;
alter table dealpilot.message_inbox drop constraint message_inbox_delivery_state_check;
alter table dealpilot.message_inbox add constraint message_inbox_delivery_state_check
    check (delivery_state in ('pending','sending','sent','uncertain','failed'));
update dealpilot.message_inbox m
set delivery_state = case when exists (
    select from dealpilot.inbound_events e where (e.business_id,e.provider,e.account_ref,e.event_ref)
    = (m.business_id,m.provider,m.account_ref,m.event_ref) and e.transport_state='sent'
) then 'sent' else 'uncertain' end
where m.provider='telegram' and m.state='processed' and m.delivery_state='pending';

create index telegram_pending_replies on dealpilot.message_inbox(business_id, delivery_due_at)
    where provider='telegram' and delivery_state='pending';

create or replace function dealpilot_gateway.overdue_messages(tenant_code text)
returns table(id uuid) language sql security definer set search_path='' as $$
    update dealpilot.message_inbox m set delivery_state='uncertain', delivery_error='claim_expired'
    from dealpilot.businesses b where m.business_id=b.id and b.code=tenant_code
    and m.provider='telegram' and m.delivery_state='sending' and m.delivery_started_at<now()-interval '2 minutes';
    select m.id from dealpilot.message_inbox m join dealpilot.businesses b on b.id=m.business_id
    where b.code=tenant_code and (
        (m.state='pending' and m.attempts<3 and m.received_at<now()-interval '2 minutes')
        or (m.provider='telegram' and m.state='processed' and m.delivery_state='pending' and m.delivery_due_at<=now())
    ) order by m.received_at limit 8;
$$;
