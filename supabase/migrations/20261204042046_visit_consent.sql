alter table dealpilot.inbound_events
    add constraint inbound_events_customer_receipt_key unique (business_id, customer_id, id);

alter table dealpilot.bookings
    add column visit_proposal_receipt_id uuid,
    add column accepted_quote_id uuid generated always as (
        case when purpose = 'wedding' or visit_proposal_receipt_id is null then quote_id end
    ) stored,
    add constraint bookings_visit_receipt_purpose check (visit_proposal_receipt_id is null or purpose = 'visit'),
    add constraint bookings_visit_receipt_once unique (visit_proposal_receipt_id),
    add constraint bookings_visit_receipt_fkey foreign key (business_id, customer_id, visit_proposal_receipt_id)
        references dealpilot.inbound_events (business_id, customer_id, id),
    add constraint bookings_accepted_quote_fkey foreign key (business_id, customer_id, accepted_quote_id)
        references dealpilot.quote_acceptances (business_id, customer_id, quote_id),
    drop constraint bookings_business_id_customer_id_quote_id_fkey;
