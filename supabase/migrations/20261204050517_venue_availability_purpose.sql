alter table dealpilot.venue_availability
    add column purpose text not null default 'wedding' check (purpose in ('wedding', 'visit'));

update dealpilot.venue_availability a set purpose = 'visit'
from dealpilot.venues v join dealpilot.businesses b on b.id=v.business_id
where (a.business_id,a.venue_id)=(v.business_id,v.id)
    and b.synthetic and b.code='GODAVARI_EVENTS' and v.synthetic
    and v.code in ('RJM_V001','RJM_V002') and a.event_date=date '2027-02-07'
    and a.source_label='Synthetic partner visit availability register';

alter table dealpilot.venue_availability
    drop constraint venue_availability_business_id_venue_id_event_date_revision_key,
    add constraint venue_availability_purpose_revision_key
        unique (business_id, venue_id, event_date, purpose, revision);
