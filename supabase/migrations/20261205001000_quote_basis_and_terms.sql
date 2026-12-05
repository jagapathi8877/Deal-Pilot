alter table dealpilot.quotations add column discount_basis_paise bigint check(discount_basis_paise>0);
create policy owner_packages on dealpilot.package_terms for insert to dealpilot_intake with check(dealpilot.owner_of(business_id));
alter table dealpilot.quotations add column terms_version int not null default 1 check(terms_version>0);
