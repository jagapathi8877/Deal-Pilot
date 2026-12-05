create table dealpilot.customer_contacts (
    business_id uuid not null,
    customer_id uuid not null,
    display_name text check (char_length(display_name) between 2 and 80),
    email text check (char_length(email) between 5 and 254),
    mobile text check (mobile ~ '^\+[1-9][0-9]{7,14}$'),
    prompted_at timestamptz,
    skipped_at timestamptz,
    updated_at timestamptz not null default now(),
    primary key (business_id, customer_id),
    foreign key (business_id, customer_id) references dealpilot.customers (business_id, id)
);

alter table dealpilot.customer_contacts enable row level security;
grant select, insert, update on dealpilot.customer_contacts to dealpilot_intake;

create policy customer_edits_own_contact on dealpilot.customer_contacts to dealpilot_intake
    using (
        business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
        and customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid
    ) with check (
        business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid
        and customer_id = nullif(current_setting('dealpilot.customer_id', true), '')::uuid
    );

create policy owner_reads_contact on dealpilot.customer_contacts for select to dealpilot_intake
    using (business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and exists (
        select from dealpilot.business_memberships m
        where m.business_id = customer_contacts.business_id
          and m.user_id = nullif(current_setting('dealpilot.user_id', true), '')::uuid
          and m.active and m.role = 'owner'
    ));
