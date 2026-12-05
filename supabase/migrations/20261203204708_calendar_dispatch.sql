alter table dealpilot.action_outbox
    add column lease_token uuid,
    add column lease_until timestamptz,
    add column attempts integer not null default 0 check (attempts >= 0),
    add column provider_event_ref text,
    add column error_code text,
    add constraint calendar_lease_shape check ((lease_token is null) = (lease_until is null));

grant update (state,lease_token,lease_until,attempts,provider_event_ref,error_code)
    on dealpilot.action_outbox to dealpilot_intake;

create index calendar_pending_idx on dealpilot.action_outbox (business_id, created_at)
    where kind='calendar_sync' and state in ('pending','processing');
