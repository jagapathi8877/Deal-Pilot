create extension if not exists btree_gist with schema extensions;

create function dealpilot.active_staff(target uuid) returns boolean
language sql stable set search_path = '' as $$
    select target = nullif(current_setting('dealpilot.business_id', true), '')::uuid
        and exists (select from dealpilot.business_memberships m where m.business_id=target
            and m.user_id = nullif(current_setting('dealpilot.user_id', true), '')::uuid
            and m.active and m.role in ('owner','staff'));
$$;
revoke all on function dealpilot.active_staff(uuid) from public;
grant execute on function dealpilot.active_staff(uuid) to dealpilot_intake;

create policy staff_leads on dealpilot.leads for select to dealpilot_intake using (dealpilot.active_staff(business_id));
create policy staff_requirements on dealpilot.wedding_requirements for select to dealpilot_intake using (dealpilot.active_staff(business_id));
create policy staff_quotes on dealpilot.quotations for select to dealpilot_intake using (dealpilot.active_staff(business_id));
create policy staff_acceptances on dealpilot.quote_acceptances for select to dealpilot_intake using (dealpilot.active_staff(business_id));

create table dealpilot.bookings (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    quote_id uuid not null,
    quote_version integer not null,
    venue_id uuid not null,
    resource_id uuid not null,
    purpose text not null check (purpose in ('visit','wedding')),
    starts_at timestamptz not null,
    ends_at timestamptz not null check (ends_at > starts_at),
    slot tstzrange not null check (not isempty(slot) and lower_inc(slot) and not upper_inc(slot)),
    time_zone text not null,
    request_key text not null,
    request_digest bytea not null,
    version integer not null default 1 check (version > 0),
    status text not null default 'pending_approval' check (status in
        ('pending_approval','awaiting_payment','confirmed','expired','cancelled','rejected')),
    created_at timestamptz not null default now(),
    unique (business_id, id),
    unique (business_id, customer_id, id),
    unique (business_id, id, resource_id),
    unique (business_id, customer_id, request_key),
    foreign key (business_id, customer_id, quote_id, quote_version)
        references dealpilot.quotations (business_id, customer_id, id, version),
    foreign key (business_id, customer_id, quote_id) references dealpilot.quote_acceptances (business_id, customer_id, quote_id),
    foreign key (business_id, venue_id, resource_id) references dealpilot.venues (business_id, id, resource_id)
);

create table dealpilot.approvals (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    booking_version integer not null check (booking_version > 0),
    quote_id uuid not null,
    quote_version integer not null,
    policy_version integer not null,
    decision text not null check (decision in ('approved','rejected')),
    decided_by uuid not null,
    partner_reference text,
    decided_at timestamptz not null default now(),
    check ((decision = 'approved') = (partner_reference is not null)),
    unique (business_id, booking_id, booking_version),
    foreign key (business_id, customer_id, booking_id) references dealpilot.bookings (business_id, customer_id, id),
    foreign key (business_id, customer_id, quote_id, quote_version)
        references dealpilot.quotations (business_id, customer_id, id, version),
    foreign key (business_id, policy_version) references dealpilot.business_policies (business_id, version),
    foreign key (business_id, decided_by) references dealpilot.business_memberships (business_id, user_id)
);

create table dealpilot.resource_reservations (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    resource_id uuid not null,
    slot tstzrange not null check (not isempty(slot) and lower_inc(slot) and not upper_inc(slot)),
    expires_at timestamptz,
    released_at timestamptz,
    unique (business_id, booking_id),
    foreign key (business_id, customer_id, booking_id) references dealpilot.bookings (business_id, customer_id, id),
    foreign key (business_id, booking_id, resource_id) references dealpilot.bookings (business_id, id, resource_id),
    exclude using gist (resource_id with =, slot with &&) where (released_at is null)
);

create table dealpilot.payments (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    provider text not null check (provider in ('fixture', 'razorpay')),
    event_ref text not null,
    amount_paise bigint not null check (amount_paise > 0),
    currency text not null check (currency = 'INR'),
    state text not null check (state in ('verified','reconciliation')),
    synthetic boolean not null check (synthetic = (provider = 'fixture')),
    received_at timestamptz not null default now(),
    unique (business_id, provider, event_ref),
    foreign key (business_id, customer_id, booking_id) references dealpilot.bookings (business_id, customer_id, id)
);

create table dealpilot.action_outbox (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    kind text not null check (kind = 'calendar_sync'),
    state text not null default 'pending' check (state in ('pending','processing','sent','uncertain','failed','disabled')),
    created_at timestamptz not null default now(),
    unique (business_id, booking_id, kind),
    foreign key (business_id, customer_id, booking_id) references dealpilot.bookings (business_id, customer_id, id)
);

grant select on dealpilot.bookings, dealpilot.approvals, dealpilot.resource_reservations, dealpilot.payments,
    dealpilot.action_outbox to dealpilot_intake;
grant insert on dealpilot.bookings, dealpilot.approvals, dealpilot.resource_reservations, dealpilot.payments,
    dealpilot.action_outbox to dealpilot_intake;
grant update (status,version) on dealpilot.bookings to dealpilot_intake;
grant update (expires_at,released_at) on dealpilot.resource_reservations to dealpilot_intake;

do $$
declare
    table_name text;
    customer_scope constant text := $predicate$business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
        and customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid$predicate$;
begin
    foreach table_name in array array['bookings','approvals','resource_reservations','payments','action_outbox']
    loop
        execute format('alter table dealpilot.%I enable row level security', table_name);
        execute format('create policy owned_record on dealpilot.%I for select to dealpilot_intake using (%s or dealpilot.active_staff(business_id))',
            table_name, customer_scope);
        execute format('create policy staff_writes on dealpilot.%I to dealpilot_intake using (dealpilot.active_staff(business_id))
            with check (dealpilot.active_staff(business_id))', table_name);
    end loop;
    execute format('create policy customer_requests on dealpilot.bookings for insert to dealpilot_intake with check (%s and status = ''pending_approval'')',
        customer_scope);
end
$$;

create function dealpilot.expire_resource_holds(target uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
    if not exists (select from dealpilot.venues v where v.resource_id=target and v.approved
        and dealpilot.active_staff(v.business_id)) then
        raise exception 'resource authorization failed' using errcode='42501';
    end if;
    with released as (
        update dealpilot.resource_reservations set released_at=now() where resource_id=target
            and expires_at<=now() and released_at is null returning business_id,booking_id
    ) update dealpilot.bookings b set status='expired', version=b.version+1 from released r
      where (b.business_id,b.id)=(r.business_id,r.booking_id) and b.status='awaiting_payment';
end
$$;
revoke all on function dealpilot.expire_resource_holds(uuid) from public;
grant execute on function dealpilot.expire_resource_holds(uuid) to dealpilot_intake;
