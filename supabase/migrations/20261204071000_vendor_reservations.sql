create table dealpilot.vendor_reservations(
 business_id uuid not null,booking_id uuid not null,vendor_id uuid not null,slot tstzrange not null,released_at timestamptz,
 primary key(business_id,booking_id,vendor_id),
 foreign key(business_id,booking_id) references dealpilot.bookings(business_id,id),
 foreign key(business_id,vendor_id) references dealpilot.vendors(business_id,id),
 exclude using gist(vendor_id with =,slot with &&) where(released_at is null)
);
alter table dealpilot.vendor_reservations enable row level security;
grant select,insert,update on dealpilot.vendor_reservations to dealpilot_intake;
create policy staff on dealpilot.vendor_reservations to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
create function dealpilot.release_vendor_holds() returns trigger language plpgsql security definer set search_path='' as $$
begin update dealpilot.vendor_reservations set released_at=new.released_at where business_id=new.business_id and booking_id=new.booking_id and released_at is null;return new;end $$;
create trigger vendor_release after update of released_at on dealpilot.resource_reservations for each row when(new.released_at is not null) execute function dealpilot.release_vendor_holds();
revoke all on function dealpilot.release_vendor_holds() from public;
