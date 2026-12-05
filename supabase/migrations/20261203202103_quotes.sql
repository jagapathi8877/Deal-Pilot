create table dealpilot.quotations (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    lead_id uuid not null,
    requirement_version integer not null,
    policy_version integer not null,
    version integer not null check (version > 0),
    request_key text not null,
    request_digest bytea not null,
    venue_id uuid not null,
    availability_id uuid not null,
    venue_rate_version integer not null,
    selling_paise bigint not null check (selling_paise > 0),
    cost_paise bigint not null check (cost_paise > 0 and cost_paise <= selling_paise),
    public_snapshot jsonb not null check (jsonb_typeof(public_snapshot) = 'object'),
    rate_evidence jsonb not null check (jsonb_typeof(rate_evidence) = 'array'),
    valid_until timestamptz not null,
    created_at timestamptz not null default now() check (valid_until > created_at),
    unique (business_id, customer_id, id),
    unique (business_id, customer_id, id, version),
    unique (business_id, lead_id, version),
    unique (business_id, customer_id, request_key),
    foreign key (business_id, customer_id, lead_id) references dealpilot.leads (business_id, customer_id, id),
    foreign key (business_id, lead_id, requirement_version) references dealpilot.wedding_requirements (business_id, lead_id, version),
    foreign key (business_id, venue_id, availability_id) references dealpilot.venue_availability (business_id, venue_id, id),
    foreign key (business_id, venue_id, venue_rate_version) references dealpilot.venue_rates (business_id, venue_id, version),
    foreign key (business_id, policy_version) references dealpilot.pricing_policies (business_id, version)
);

create table dealpilot.quote_acceptances (
    business_id uuid not null,
    customer_id uuid not null,
    quote_id uuid not null,
    quote_version integer not null,
    accepted_at timestamptz not null default now(),
    primary key (business_id, customer_id, quote_id),
    foreign key (business_id, customer_id, quote_id, quote_version) references dealpilot.quotations (business_id, customer_id, id, version)
);

alter table dealpilot.quotations enable row level security;
alter table dealpilot.quote_acceptances enable row level security;
grant select, insert on dealpilot.quotations, dealpilot.quote_acceptances to dealpilot_intake;
grant select on dealpilot.pricing_policies to dealpilot_intake;

create policy tenant_pricing on dealpilot.pricing_policies for select to dealpilot_intake using (
    business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and
    (nullif(current_setting('dealpilot.customer_id', true), '') is not null or nullif(current_setting('dealpilot.user_id', true), '') is not null)
);

create policy customer_quotes on dealpilot.quotations to dealpilot_intake using (
    business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and
    customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid
) with check (business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and
    customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid);

create policy customer_acceptances on dealpilot.quote_acceptances to dealpilot_intake using (
    business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and
    customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid
) with check (business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and
    customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid);
