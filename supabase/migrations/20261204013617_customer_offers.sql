create table dealpilot.customer_offers (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    quote_id uuid not null,
    quote_version integer not null,
    proposed_paise bigint not null check (proposed_paise between 1 and 100000000000),
    created_at timestamptz not null default now(),
    unique (business_id, customer_id, quote_id, quote_version, proposed_paise),
    foreign key (business_id, customer_id, quote_id, quote_version)
        references dealpilot.quotations (business_id, customer_id, id, version)
);

create index customer_offers_recent on dealpilot.customer_offers (business_id, created_at desc);

alter table dealpilot.customer_offers enable row level security;
grant select, insert on dealpilot.customer_offers to dealpilot_intake;

create policy own_customer_offers on dealpilot.customer_offers to dealpilot_intake
    using (business_id=nullif(current_setting('dealpilot.business_id',true),'')::uuid
        and customer_id=nullif(current_setting('dealpilot.customer_id',true),'')::uuid)
    with check (business_id=nullif(current_setting('dealpilot.business_id',true),'')::uuid
        and customer_id=nullif(current_setting('dealpilot.customer_id',true),'')::uuid);

create policy owner_reads_offers on dealpilot.customer_offers for select to dealpilot_intake
    using (dealpilot.active_staff(business_id) and exists (
        select from dealpilot.business_memberships m
        where m.business_id=customer_offers.business_id
            and m.user_id=nullif(current_setting('dealpilot.user_id',true),'')::uuid
            and m.role='owner' and m.active
    ));
