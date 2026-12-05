create schema if not exists extensions;
create extension if not exists vector with schema extensions;
grant usage on schema extensions to dealpilot_intake;

create table dealpilot.resources (
    id uuid primary key default gen_random_uuid(),
    canonical_code text not null unique
);

create table dealpilot.venues (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null references dealpilot.businesses (id),
    resource_id uuid not null references dealpilot.resources (id),
    code text not null,
    name text not null,
    city text not null,
    area text not null,
    venue_type text not null check (venue_type in ('ac_hall', 'hall', 'outdoor')),
    capacity integer not null check (capacity > 0),
    facility_score integer not null check (facility_score between 0 and 100),
    reliability_score integer not null check (reliability_score between 0 and 100),
    approved boolean not null default false,
    synthetic boolean not null default false,
    unique (business_id, id),
    unique (business_id, code),
    unique (business_id, id, resource_id)
);

create table dealpilot.venue_availability (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    venue_id uuid not null,
    event_date date not null,
    revision integer not null check (revision > 0),
    state text not null check (state in ('available', 'unavailable')),
    source_label text not null,
    checked_at timestamptz not null,
    valid_until timestamptz not null check (valid_until > checked_at),
    unique (business_id, venue_id, event_date, revision),
    unique (business_id, venue_id, id),
    foreign key (business_id, venue_id) references dealpilot.venues (business_id, id)
);

create table dealpilot.venue_rates (
    business_id uuid not null,
    venue_id uuid not null,
    version integer not null check (version > 0),
    cost_paise bigint not null check (cost_paise > 0),
    valid_dates daterange not null check (not isempty(valid_dates)),
    primary key (business_id, venue_id, version),
    foreign key (business_id, venue_id) references dealpilot.venues (business_id, id)
);

create table dealpilot.vendors (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null references dealpilot.businesses (id),
    code text not null,
    name text not null,
    service text not null check (service in ('catering', 'decoration', 'photography', 'planning')),
    approved boolean not null default false,
    synthetic boolean not null default false,
    unique (business_id, id),
    unique (business_id, code)
);

create table dealpilot.vendor_rates (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    vendor_id uuid not null,
    version integer not null check (version > 0),
    scope_label text not null,
    cost_paise bigint not null check (cost_paise > 0),
    per_guest boolean not null,
    guest_range int4range not null check (not isempty(guest_range)),
    available_dates daterange not null check (not isempty(available_dates)),
    simplified boolean not null default false,
    unique (business_id, id),
    foreign key (business_id, vendor_id) references dealpilot.vendors (business_id, id)
);

create table dealpilot.documents (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    venue_id uuid not null,
    code text not null,
    revision integer not null check (revision > 0),
    title text not null,
    audience text not null check (audience in ('customer', 'staff')),
    approved boolean not null default false,
    synthetic boolean not null default false,
    unique (business_id, id),
    unique (business_id, code, revision),
    foreign key (business_id, venue_id) references dealpilot.venues (business_id, id)
);

create table dealpilot.document_chunks (
    business_id uuid not null,
    document_id uuid not null,
    position integer not null check (position > 0),
    page integer not null check (page > 0),
    language text not null check (language in ('en', 'te')),
    body text not null check (length(body) between 1 and 2000),
    model_revision text,
    embedding extensions.vector(384),
    check ((model_revision is null) = (embedding is null)),
    primary key (business_id, document_id, position),
    foreign key (business_id, document_id) references dealpilot.documents (business_id, id)
);

alter table dealpilot.resources enable row level security;
grant select on dealpilot.venues, dealpilot.venue_availability, dealpilot.venue_rates, dealpilot.vendors,
    dealpilot.vendor_rates, dealpilot.documents, dealpilot.document_chunks to dealpilot_intake;

do $$
declare
    table_name text;
begin
    foreach table_name in array array['venues','venue_availability','venue_rates','vendors','vendor_rates','documents','document_chunks']
    loop
        execute format('alter table dealpilot.%I enable row level security', table_name);
        execute format('create policy authorized_catalogue on dealpilot.%I for select to dealpilot_intake using (
            business_id = nullif(current_setting(''dealpilot.business_id'', true), '''')::uuid and
            (nullif(current_setting(''dealpilot.customer_id'', true), '''') is not null or
             nullif(current_setting(''dealpilot.user_id'', true), '''') is not null))', table_name);
    end loop;
end
$$;

-- Restrictive document policies apply even to direct runtime reads. The query further narrows candidates and revisions.
create policy approved_document_audience on dealpilot.documents as restrictive for select to dealpilot_intake using (
    approved and (audience = 'customer' or exists (
        select from dealpilot.business_memberships m where m.business_id = documents.business_id
            and m.user_id = nullif(current_setting('dealpilot.user_id', true), '')::uuid and m.active and m.role in ('owner','staff')
    ))
);
create policy visible_chunk_parent on dealpilot.document_chunks as restrictive for select to dealpilot_intake using (
    exists (select from dealpilot.documents d where d.business_id = document_chunks.business_id and d.id = document_chunks.document_id)
);
