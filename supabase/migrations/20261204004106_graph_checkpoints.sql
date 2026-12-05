create schema dealpilot_checkpoints;
revoke all on schema dealpilot_checkpoints from public;
grant usage on schema dealpilot_checkpoints to dealpilot_intake;

-- Final schema of langgraph-checkpoint-postgres 3.2.1, initialized by migration rather than by the app role.
create table dealpilot_checkpoints.checkpoint_migrations (v integer primary key);
insert into dealpilot_checkpoints.checkpoint_migrations select generate_series(0,9);

create table dealpilot_checkpoints.checkpoints (
    thread_id text not null, checkpoint_ns text not null default '', checkpoint_id text not null,
    parent_checkpoint_id text, type text, checkpoint jsonb not null, metadata jsonb not null default '{}',
    primary key (thread_id,checkpoint_ns,checkpoint_id)
);
create table dealpilot_checkpoints.checkpoint_blobs (
    thread_id text not null, checkpoint_ns text not null default '', channel text not null,
    version text not null, type text not null, blob bytea,
    primary key (thread_id,checkpoint_ns,channel,version)
);
create table dealpilot_checkpoints.checkpoint_writes (
    thread_id text not null, checkpoint_ns text not null default '', checkpoint_id text not null,
    task_id text not null, idx integer not null, channel text not null, type text, blob bytea not null,
    task_path text not null default '', primary key (thread_id,checkpoint_ns,checkpoint_id,task_id,idx)
);

do $$
declare
    name text;
    predicate constant text := $policy$split_part(thread_id, ':', 1)=current_setting('dealpilot.business_id',true)
        and dealpilot.active_staff(nullif(current_setting('dealpilot.business_id',true),'')::uuid)$policy$;
begin
    foreach name in array array['checkpoints','checkpoint_blobs','checkpoint_writes'] loop
        execute format('alter table dealpilot_checkpoints.%I enable row level security',name);
        execute format('grant select,insert,update on dealpilot_checkpoints.%I to dealpilot_intake',name);
        execute format('create policy staff_workflow on dealpilot_checkpoints.%I to dealpilot_intake using (%s) with check (%s)',name,predicate,predicate);
    end loop;
end
$$;
