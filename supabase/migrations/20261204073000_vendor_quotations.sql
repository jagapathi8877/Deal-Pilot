create table dealpilot.vendor_quotations(
 id uuid primary key default gen_random_uuid(), business_id uuid not null, vendor_id uuid not null,
 scope_label text not null, event_date date not null, amount_paise bigint not null check(amount_paise>0),
 available boolean not null, reliability int not null check(reliability between 0 and 100),
 valid_until timestamptz not null, source_reference text not null,
 unique(business_id,vendor_id,source_reference),
 foreign key(business_id,vendor_id) references dealpilot.vendors(business_id,id));
alter table dealpilot.vendor_quotations enable row level security;
grant select,insert on dealpilot.vendor_quotations to dealpilot_intake;
create policy planner_quotes on dealpilot.vendor_quotations to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
create policy supplier_quotes on dealpilot.vendor_quotations to dealpilot_intake using(dealpilot.partner_for(business_id,null,vendor_id)) with check(dealpilot.partner_for(business_id,null,vendor_id));
