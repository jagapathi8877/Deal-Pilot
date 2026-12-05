create table dealpilot.events(
 id uuid primary key default gen_random_uuid(), business_id uuid not null,booking_id uuid not null,
 state text not null default 'coordinating' check(state in ('coordinating','in_progress','completed')),
 completed_at timestamptz,unique(business_id,booking_id),foreign key(business_id,booking_id) references dealpilot.bookings(business_id,id));
create table dealpilot.tool_executions(
 id uuid primary key default gen_random_uuid(),business_id uuid not null references dealpilot.businesses,
 workflow_key text not null,agent text not null,tool text not null,outcome text not null,elapsed_ms integer not null check(elapsed_ms>=0),at timestamptz not null default now());
alter table dealpilot.events enable row level security;
alter table dealpilot.tool_executions enable row level security;
grant select,insert,update on dealpilot.events to dealpilot_intake;
grant select,insert on dealpilot.tool_executions to dealpilot_intake;
create policy planner_events on dealpilot.events to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
create policy planner_tools on dealpilot.tool_executions to dealpilot_intake using(dealpilot.active_staff(business_id)) with check(dealpilot.active_staff(business_id));
create policy customer_tools on dealpilot.tool_executions for insert to dealpilot_intake with check(business_id=dealpilot.tenant_id() and workflow_key=business_id::text||':'||dealpilot.customer_id()::text);
create policy owner_expense on dealpilot.expense_records as restrictive for insert to dealpilot_intake with check(dealpilot.owner_of(business_id));
create or replace view dealpilot.event_profitability with(security_invoker=true) as
select e.business_id,e.id,e.booking_id,e.state,q.selling_paise,q.cost_paise estimated_cost_paise,
 q.selling_paise-q.cost_paise estimated_contribution_paise,
 coalesce(sum(x.amount_paise),0)::bigint recorded_expense_paise,
 case when e.state='completed' then q.selling_paise-coalesce(sum(x.amount_paise),0)::bigint end realized_contribution_paise
from dealpilot.events e join dealpilot.bookings b on (b.business_id,b.id)=(e.business_id,e.booking_id)
join dealpilot.quotations q on (q.business_id,q.id)=(b.business_id,b.quote_id)
left join dealpilot.expense_records x on (x.business_id,x.booking_id)=(e.business_id,e.booking_id)
group by e.id,q.id;
grant select on dealpilot.event_profitability to dealpilot_intake;
