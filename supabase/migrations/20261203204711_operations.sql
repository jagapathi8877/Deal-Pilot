create table dealpilot.followups (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    quote_id uuid not null,
    quote_version integer not null,
    due_at timestamptz not null,
    state text not null default 'scheduled' check (state in ('scheduled','cancelled','sending','sent','uncertain')),
    consent_at timestamptz not null,
    created_at timestamptz not null default now(),
    unique (business_id,customer_id,quote_id,quote_version),
    foreign key (business_id,customer_id,quote_id,quote_version) references dealpilot.quotations (business_id,customer_id,id,version)
);

create table dealpilot.event_incidents (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null,
    customer_id uuid not null,
    booking_id uuid not null,
    kind text not null check (kind in ('vendor_cancellation','guest_count_increase','rain_risk','catering_delay')),
    booking_version integer not null check (booking_version > 0),
    reported_by uuid not null,
    state text not null default 'review' check (state in ('review','resolved')),
    recommendation text not null,
    created_at timestamptz not null default now(),
    unique (business_id,booking_id,booking_version,kind),
    foreign key (business_id,customer_id,booking_id) references dealpilot.bookings (business_id,customer_id,id),
    foreign key (business_id,reported_by) references dealpilot.business_memberships (business_id,user_id)
);

alter table dealpilot.followups enable row level security;
alter table dealpilot.event_incidents enable row level security;
grant select, insert on dealpilot.followups, dealpilot.event_incidents to dealpilot_intake;
grant update (state) on dealpilot.followups, dealpilot.event_incidents to dealpilot_intake;

create policy staff_followups on dealpilot.followups to dealpilot_intake using (dealpilot.active_staff(business_id))
    with check (dealpilot.active_staff(business_id));
create policy staff_incidents on dealpilot.event_incidents to dealpilot_intake using (dealpilot.active_staff(business_id))
    with check (dealpilot.active_staff(business_id));
create policy staff_consent on dealpilot.consent_records for select to dealpilot_intake using (dealpilot.active_staff(business_id));

create policy customer_followups on dealpilot.followups for select to dealpilot_intake using (
    business_id=nullif(current_setting('dealpilot.business_id',true),'')::uuid and
    customer_id=nullif(current_setting('dealpilot.customer_id',true),'')::uuid
);
create policy customer_cancel_followup on dealpilot.followups for update to dealpilot_intake using (
    business_id=nullif(current_setting('dealpilot.business_id',true),'')::uuid and
    customer_id=nullif(current_setting('dealpilot.customer_id',true),'')::uuid and state='scheduled'
) with check (business_id=nullif(current_setting('dealpilot.business_id',true),'')::uuid and
    customer_id=nullif(current_setting('dealpilot.customer_id',true),'')::uuid and state='cancelled');

create function dealpilot.resource_day_open(venue uuid, day date) returns boolean
language sql stable security definer set search_path='' as $$
    select coalesce((
        select not exists (
            select from dealpilot.resource_reservations r where r.resource_id=v.resource_id
                and r.released_at is null and (r.expires_at is null or r.expires_at>now())
                and r.slot && tstzrange(day::timestamp at time zone b.time_zone,(day+1)::timestamp at time zone b.time_zone,'[)')
        ) from dealpilot.venues v join dealpilot.businesses b on b.id=v.business_id
        where v.id=venue and v.approved and b.id=nullif(current_setting('dealpilot.business_id',true),'')::uuid
            and (nullif(current_setting('dealpilot.customer_id',true),'') is not null or dealpilot.active_staff(b.id))
    ), false);
$$;
revoke all on function dealpilot.resource_day_open(uuid,date) from public;
grant execute on function dealpilot.resource_day_open(uuid,date) to dealpilot_intake;

alter table dealpilot.action_outbox drop constraint action_outbox_kind_check;
alter table dealpilot.action_outbox add constraint action_outbox_kind_check check (kind in ('calendar_sync','calendar_cancel'));
