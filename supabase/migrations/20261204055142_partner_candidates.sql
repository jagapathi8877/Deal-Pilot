-- Public listing evidence is separate from the approved inventory used for pricing and booking.
create table dealpilot.partner_candidates (
    id uuid primary key default gen_random_uuid(),
    business_id uuid not null references dealpilot.businesses(id),
    kind text not null check (kind in ('venue', 'catering', 'decoration', 'photography', 'planning')),
    name text not null,
    city text not null,
    public_details text not null,
    source_url text not null check (source_url ~ '^https://[a-zA-Z0-9.-]+(/|$)'),
    checked_on date not null,
    unique (business_id,kind,name)
);

alter table dealpilot.partner_candidates enable row level security;
grant select on dealpilot.partner_candidates to dealpilot_intake;
create policy owner_reads_candidates on dealpilot.partner_candidates for select to dealpilot_intake
using (business_id = nullif(current_setting('dealpilot.business_id', true), '')::uuid and exists (
    select 1 from dealpilot.business_memberships m
    where m.business_id = partner_candidates.business_id
        and m.user_id = nullif(current_setting('dealpilot.user_id', true), '')::uuid
        and m.role = 'owner' and m.active
));

insert into dealpilot.partner_candidates (business_id,kind,name,city,public_details,source_url,checked_on)
select b.id,c.kind,c.name,c.city,c.details,c.url,date '2026-12-04'
from dealpilot.businesses b
cross join (values
    ('venue','Manjeera International Convention Centre · Grand Ball Room','Rajahmundry',
        'Combined ballroom on Arts College Road. Published capacity is 1,200 theatre style or 600 cluster style.',
        'https://www.sarovarhotels.com/manjeera-international-convention-centre/meetings-and-events/grand-ball-room.html'),
    ('venue','Manjeera Sarovar Premiere · Lawn','Rajahmundry',
        'Outdoor grounds with a published floating capacity of 500 to 600.',
        'https://www.sarovarhotels.com/manjeera-sarovar-premiere-rajahmundry/convention-centres.html'),
    ('venue','Hotel Shelton Rajamahendri','Rajahmundry',
        'APSRTC Complex Road. The hotel publishes a range of 25 to 1,100 guests across its event facilities. Confirm capacity for the chosen room and layout.',
        'https://sheltongroup.in/about/'),
    ('venue','River Bay Resorts · Aahwanam Function Hall','Rajahmundry',
        'Indoor function hall at the riverfront resort near Gautama Ghat.',
        'https://www.riverbay.co.in/banquets'),
    ('venue','Surabhi SJN Convention Hall','Near Korukonda',
        'Convention hall with guest rooms, rooftop garden and outdoor event space.',
        'https://www.surabhiconventions.com/'),
    ('catering','River Bay Resorts · Banquet catering','Rajahmundry',
        'In-house catering for the resort’s banquet venues.',
        'https://www.riverbay.co.in/banquets'),
    ('decoration','Ayyappa Tent House Lighting & Decorations','Rajahmundry',
        'Wedding stages, tents, lighting and floral decor. Lists a Rajahmundry branch.',
        'https://www.ayyappatenthouse.com/'),
    ('photography','JS Photography','Rajahmundry',
        'Wedding photography, pre-wedding shoots and cinematic films. Studios in Rajahmundry and Kovvur.',
        'https://www.jsphotographyevents.com/'),
    ('photography','Raj Photography','Rajahmundry',
        'Rajahmundry studio offering wedding, candid and pre-wedding photography.',
        'https://www.rajphotography.in/contact-us/')
) as c(kind,name,city,details,url)
where b.code='GODAVARI_EVENTS' and b.synthetic;
