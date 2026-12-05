alter table dealpilot.message_inbox add column media jsonb,
    add column control_response jsonb,
    add column delivery_state text not null default 'pending' check(delivery_state in ('pending','sending','sent','uncertain'));
