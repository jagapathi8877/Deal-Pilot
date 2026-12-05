alter table dealpilot.inbound_events add column transport_state text not null default 'pending'
    check (transport_state in ('pending', 'sending', 'sent'));

grant update (transport_state) on dealpilot.inbound_events to dealpilot_intake;
