create function dealpilot_gateway.due_calendar_actions(tenant_code text)
returns table (action_id uuid, actor_id uuid) language sql stable security definer set search_path='' as $$
    select o.id,m.user_id from dealpilot.action_outbox o join dealpilot.businesses b on b.id=o.business_id
    cross join lateral (select user_id from dealpilot.business_memberships where business_id=b.id and role='owner' and active order by user_id limit 1) m
    where b.code=tenant_code and o.kind in ('calendar_sync','calendar_cancel')
    and o.state in ('pending','uncertain') and o.attempts<3 order by o.created_at limit 8
$$;
revoke all on function dealpilot_gateway.due_calendar_actions(text) from public;
grant execute on function dealpilot_gateway.due_calendar_actions(text) to dealpilot_intake;
