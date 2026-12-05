create function dealpilot_gateway.reconcile_jobs(tenant_code text) returns void language plpgsql security definer set search_path='' as $$
declare target uuid;begin
select id into strict target from dealpilot.businesses where code=tenant_code;
update dealpilot.scheduled_jobs set state='failed',lease_until=null where business_id=target and state='processing' and attempts>=4 and lease_until<now();
update dealpilot.scheduled_jobs set state='uncertain' where business_id=target and state='sending' and lease_until<=now();
update dealpilot.followups f set state='uncertain' where f.business_id=target and f.state='sending' and exists(select from dealpilot.scheduled_jobs j where j.business_id=f.business_id and j.payload->>'followup'=f.id::text and j.state='uncertain');
delete from dealpilot.voice_receipts where business_id=target and expires_at<=now();
end $$;
revoke all on function dealpilot_gateway.reconcile_jobs(text) from public;
grant execute on function dealpilot_gateway.reconcile_jobs(text) to dealpilot_intake;
