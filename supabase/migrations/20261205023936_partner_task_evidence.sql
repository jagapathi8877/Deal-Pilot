alter table dealpilot.event_tasks add column partner_reference text, add column partner_actor uuid, add column partner_updated_at timestamptz;
alter table dealpilot.event_tasks add foreign key (business_id,partner_actor) references dealpilot.business_memberships(business_id,user_id);
