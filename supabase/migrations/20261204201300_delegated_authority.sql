alter table dealpilot.approvals add column authorization_basis text not null default 'owner'
    check (authorization_basis in ('owner','standing_policy'));
alter table dealpilot.expense_records add column recorded_by uuid default nullif(current_setting('dealpilot.user_id',true),'')::uuid;
alter table dealpilot.expense_records add foreign key (business_id,recorded_by)
    references dealpilot.business_memberships(business_id,user_id);
create policy verified_decision on dealpilot.approvals as restrictive for insert to dealpilot_intake with check (
    decided_by=nullif(current_setting('dealpilot.user_id',true),'')::uuid and (
        (authorization_basis='owner' and dealpilot.owner_of(business_id)) or
        (authorization_basis='standing_policy' and dealpilot.active_staff(business_id) and
         policy_version=(select max(p.version) from dealpilot.business_policies p where p.business_id=approvals.business_id) and
         exists(select from dealpilot.business_policies p where p.business_id=approvals.business_id and
            p.version=approvals.policy_version and (p.permissions->>'confirm_bookings')::boolean))));
alter policy owner_expense on dealpilot.expense_records with check (
    recorded_by=nullif(current_setting('dealpilot.user_id',true),'')::uuid and
    (dealpilot.owner_of(business_id) or (dealpilot.active_staff(business_id) and coalesce((
        select (p.permissions->>'vendor_expenses')::boolean from dealpilot.business_policies p
        where p.business_id=expense_records.business_id order by p.version desc limit 1),false))));
