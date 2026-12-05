create schema dealpilot;
revoke all on schema dealpilot from public;

create table dealpilot.businesses (
    id uuid primary key default gen_random_uuid(),
    code text not null unique,
    name text not null,
    time_zone text not null,
    synthetic boolean not null default false
);

create table dealpilot.users (
    id uuid primary key references auth.users (id)
);

create table dealpilot.business_memberships (
    business_id uuid not null references dealpilot.businesses (id),
    user_id uuid not null references dealpilot.users (id),
    role text not null check (role in ('owner', 'staff', 'vendor', 'venue_manager')),
    active boolean not null default true,
    primary key (business_id, user_id)
);

create table dealpilot.customers (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null references dealpilot.businesses (id),
    code text not null,
    unique (business_id, id),
    unique (business_id, code)
);

create table dealpilot.channel_identities (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null references dealpilot.businesses (id),
    provider text not null,
    account_ref text not null,
    sender_ref text not null,
    chat_ref text not null,
    customer_id uuid,
    user_id uuid,
    active boolean not null default true,
    check ((customer_id is null) <> (user_id is null)),
    unique (provider, account_ref, sender_ref, chat_ref),
    unique (business_id, id),
    foreign key (business_id, customer_id) references dealpilot.customers (business_id, id),
    foreign key (business_id, user_id) references dealpilot.business_memberships (business_id, user_id)
);

create table dealpilot.business_policies (
    business_id uuid not null references dealpilot.businesses (id),
    version integer not null check (version > 0),
    intake_enabled boolean not null,
    approved_partner_venues_only boolean not null,
    approved_vendors_only boolean not null,
    booking_approval_required boolean not null,
    payment_verification_required boolean not null,
    customer_cost_visibility boolean not null check (not customer_cost_visibility),
    primary key (business_id, version)
);

create table dealpilot.pricing_policies (
    business_id uuid not null,
    version integer not null,
    minimum_margin_basis_points integer not null check (minimum_margin_basis_points between 0 and 9999),
    maximum_discount_basis_points integer not null check (maximum_discount_basis_points between 0 and 9999),
    primary key (business_id, version),
    foreign key (business_id, version) references dealpilot.business_policies (business_id, version)
);

create table dealpilot.conversations (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    provider text not null,
    account_ref text not null,
    chat_ref text not null,
    pending_field text check (pending_field in ('event_date', 'city', 'guest_count', 'budget_paise', 'services')),
    unique (business_id, customer_id, id),
    unique (business_id, customer_id, provider, account_ref, chat_ref),
    foreign key (business_id, customer_id) references dealpilot.customers (business_id, id)
);

create table dealpilot.leads (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    conversation_id uuid not null,
    status text not null check (status in ('collecting', 'qualified')),
    score integer not null check (score between 0 and 100),
    created_at timestamptz not null default now(),
    unique (business_id, customer_id, id),
    unique (business_id, customer_id, conversation_id),
    foreign key (business_id, customer_id, conversation_id)
        references dealpilot.conversations (business_id, customer_id, id)
);

create table dealpilot.wedding_requirements (
    business_id uuid not null,
    customer_id uuid not null,
    lead_id uuid not null,
    version integer not null check (version > 0),
    policy_version integer not null,
    schema_version integer not null default 1 check (schema_version > 0),
    details jsonb not null check (jsonb_typeof(details) = 'object'),
    created_at timestamptz not null default now(),
    primary key (business_id, lead_id, version),
    foreign key (business_id, customer_id, lead_id) references dealpilot.leads (business_id, customer_id, id),
    foreign key (business_id, policy_version) references dealpilot.business_policies (business_id, version)
);

create table dealpilot.consent_records (
    business_id uuid not null,
    customer_id uuid not null,
    purpose text not null check (purpose = 'follow_up'),
    allowed boolean not null default false,
    updated_at timestamptz not null default now(),
    primary key (business_id, customer_id, purpose),
    foreign key (business_id, customer_id) references dealpilot.customers (business_id, id)
);

create table dealpilot.inbound_events (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    identity_id uuid not null,
    provider text not null,
    account_ref text not null,
    event_ref text not null,
    received_at timestamptz not null,
    trace_id uuid not null,
    message_hash bytea not null,
    response jsonb not null check (jsonb_typeof(response) = 'object'),
    unique (business_id, provider, account_ref, event_ref),
    foreign key (business_id, customer_id) references dealpilot.customers (business_id, id),
    foreign key (business_id, identity_id) references dealpilot.channel_identities (business_id, id)
);

do $$
begin
    if not exists (select from pg_catalog.pg_roles where rolname = 'dealpilot_intake') then
        create role dealpilot_intake nologin;
    end if;
end
$$;

grant usage on schema dealpilot to dealpilot_intake;
grant select on dealpilot.businesses, dealpilot.channel_identities, dealpilot.business_memberships,
    dealpilot.business_policies, dealpilot.conversations, dealpilot.leads,
    dealpilot.wedding_requirements, dealpilot.consent_records, dealpilot.inbound_events to dealpilot_intake;
grant insert on dealpilot.conversations, dealpilot.leads, dealpilot.wedding_requirements,
    dealpilot.consent_records, dealpilot.inbound_events to dealpilot_intake;
grant update (pending_field) on dealpilot.conversations to dealpilot_intake;
grant update (status, score) on dealpilot.leads to dealpilot_intake;
grant update (allowed, updated_at) on dealpilot.consent_records to dealpilot_intake;

alter table dealpilot.channel_identities enable row level security;
create policy channel_lookup on dealpilot.channel_identities for select to dealpilot_intake using (
    active and provider = current_setting('dealpilot.provider', true)
    and account_ref = current_setting('dealpilot.account_ref', true)
    and sender_ref = current_setting('dealpilot.sender_ref', true)
    and chat_ref = current_setting('dealpilot.chat_ref', true)
);

alter table dealpilot.businesses enable row level security;
create policy tenant_business on dealpilot.businesses for select to dealpilot_intake using (
    id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
);

alter table dealpilot.business_memberships enable row level security;
create policy member_lookup on dealpilot.business_memberships for select to dealpilot_intake using (
    business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
    and user_id = nullif(current_setting('dealpilot.user_id', true), '')::uuid and active
);

alter table dealpilot.business_policies enable row level security;
create policy tenant_policy on dealpilot.business_policies for select to dealpilot_intake using (
    business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
);

alter table dealpilot.users enable row level security;
alter table dealpilot.customers enable row level security;
alter table dealpilot.pricing_policies enable row level security;

do $$
declare
    table_name text;
    scope constant text := $scope$business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
        and customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid$scope$;
begin
    foreach table_name in array array['conversations', 'leads', 'wedding_requirements', 'consent_records', 'inbound_events']
    loop
        execute format('alter table dealpilot.%I enable row level security', table_name);
        execute format('create policy customer_scope on dealpilot.%I to dealpilot_intake using (%s) with check (%s)',
            table_name, scope, scope);
    end loop;
end
$$;
