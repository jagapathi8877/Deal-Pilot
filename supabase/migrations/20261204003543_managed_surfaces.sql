create schema dealpilot_gateway;
revoke all on schema dealpilot_gateway from public;
grant usage on schema dealpilot_gateway to authenticated;

create function dealpilot_gateway.staff_of(tenant text) returns boolean
language sql stable security definer set search_path='' as $$
    select case when tenant ~ '^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$' then exists (
        select from dealpilot.business_memberships m where m.business_id=tenant::uuid
            and m.user_id=auth.uid() and m.active and m.role in ('owner','staff')
    ) else false end;
$$;
revoke all on function dealpilot_gateway.staff_of(text) from public;
grant execute on function dealpilot_gateway.staff_of(text) to authenticated;

insert into storage.buckets (id,name,public,file_size_limit,allowed_mime_types) values
    ('dealpilot-venue-images','dealpilot-venue-images',false,10485760,array['image/jpeg','image/png','image/webp']),
    ('dealpilot-venue-brochures','dealpilot-venue-brochures',false,20971520,array['application/pdf']),
    ('dealpilot-vendor-documents','dealpilot-vendor-documents',false,20971520,array['application/pdf','image/jpeg','image/png']),
    ('dealpilot-customer-uploads','dealpilot-customer-uploads',false,10485760,array['application/pdf','image/jpeg','image/png']),
    ('dealpilot-audio','dealpilot-audio',false,2097152,array['audio/ogg','audio/wav']),
    ('dealpilot-wedding-quotations','dealpilot-wedding-quotations',false,10485760,array['application/pdf']),
    ('dealpilot-business-documents','dealpilot-business-documents',false,20971520,array['application/pdf'])
on conflict (id) do nothing;

create policy dealpilot_tenant_object_read on storage.objects for select to authenticated using (
    bucket_id in ('dealpilot-venue-images','dealpilot-venue-brochures','dealpilot-vendor-documents','dealpilot-customer-uploads',
        'dealpilot-audio','dealpilot-wedding-quotations','dealpilot-business-documents')
    and dealpilot_gateway.staff_of((storage.foldername(name))[1])
);
create policy dealpilot_tenant_quote_archive on storage.objects for insert to authenticated with check (
    bucket_id='dealpilot-wedding-quotations' and dealpilot_gateway.staff_of((storage.foldername(name))[1])
    and array_length(storage.foldername(name),1)=1 and name ~ '/[a-f0-9-]{36}\.pdf$'
);

create policy dealpilot_dashboard_refresh on realtime.messages for select to authenticated using (
    extension='broadcast' and (select realtime.topic()) like 'dealpilot:%'
    and dealpilot_gateway.staff_of(substring((select realtime.topic()) from 11))
);

create function dealpilot_gateway.signal_refresh() returns trigger
language plpgsql security definer set search_path='' as $$
begin
    perform realtime.send('{}'::jsonb, 'refresh', 'dealpilot:' || new.business_id::text, true);
    return new;
exception when others then
    raise warning 'DealPilot dashboard refresh signal could not be published';
    return new;
end;
$$;
revoke all on function dealpilot_gateway.signal_refresh() from public;

create trigger dealpilot_lead_refresh after insert or update on dealpilot.leads
    for each row execute function dealpilot_gateway.signal_refresh();
create trigger dealpilot_quote_refresh after insert on dealpilot.quotations
    for each row execute function dealpilot_gateway.signal_refresh();
create trigger dealpilot_booking_refresh after insert or update on dealpilot.bookings
    for each row execute function dealpilot_gateway.signal_refresh();
