create table dealpilot.booking_reschedules (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    previous_version integer not null check (previous_version>0),
    old_slot tstzrange not null,
    new_slot tstzrange not null,
    partner_reference text not null,
    customer_reference text not null,
    actor_id uuid not null,
    created_at timestamptz not null default now(),
    unique (business_id,booking_id,previous_version),
    foreign key (business_id,customer_id,booking_id) references dealpilot.bookings (business_id,customer_id,id),
    foreign key (business_id,actor_id) references dealpilot.business_memberships (business_id,user_id)
);

alter table dealpilot.booking_reschedules enable row level security;
grant select,insert on dealpilot.booking_reschedules to dealpilot_intake;
grant update (slot,starts_at,ends_at) on dealpilot.bookings to dealpilot_intake;
grant update (slot) on dealpilot.resource_reservations to dealpilot_intake;
create policy staff_reschedules on dealpilot.booking_reschedules to dealpilot_intake
    using (dealpilot.active_staff(business_id)) with check (dealpilot.active_staff(business_id));
