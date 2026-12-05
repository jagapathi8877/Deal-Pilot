create table dealpilot.quotation_requests(
 id uuid primary key default gen_random_uuid(),business_id uuid not null,vendor_id uuid not null,
 event_date date not null,scope_label text not null,deadline timestamptz not null,created_by uuid not null,
 state text not null default 'requested' check(state in ('requested','answered','expired')),
 unique(business_id,id),unique(business_id,vendor_id,event_date,scope_label,deadline),
 foreign key(business_id,vendor_id) references dealpilot.vendors(business_id,id),
 foreign key(business_id,created_by) references dealpilot.business_memberships(business_id,user_id));
alter table dealpilot.quotation_requests enable row level security;
grant select,insert,update on dealpilot.quotation_requests to dealpilot_intake;
create policy planner_rfq on dealpilot.quotation_requests to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
create policy supplier_rfq on dealpilot.quotation_requests to dealpilot_intake using(dealpilot.partner_for(business_id,null,vendor_id)) with check(dealpilot.partner_for(business_id,null,vendor_id));
grant insert on dealpilot.documents,dealpilot.document_chunks to dealpilot_intake;
grant delete on dealpilot.document_chunks to dealpilot_intake;
create policy owner_upload on dealpilot.documents for insert to dealpilot_intake with check(dealpilot.owner_of(business_id));
create policy owner_chunks on dealpilot.document_chunks to dealpilot_intake using(dealpilot.owner_of(business_id)) with check(dealpilot.owner_of(business_id));
alter table dealpilot.documents add column object_key text;
