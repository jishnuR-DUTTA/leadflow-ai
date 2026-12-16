-- An administrator sets a password separately. No inherited browser privileges.
create role leadflow_backend login noinherit nobypassrls;
grant usage on schema leadflow to leadflow_backend;
grant select, insert on all tables in schema leadflow to leadflow_backend;
grant update on leadflow.leads, leadflow.webhook_events, leadflow.outbound_actions,
    leadflow.meetings, leadflow.human_reviews, leadflow.error_queue to leadflow_backend;

do $$
declare t text;
        r text;
begin
    foreach r in array array['anon','authenticated','service_role'] loop
        if exists (select from pg_roles where rolname=r) then
            execute format('revoke all on schema leadflow from %I',r);
            execute format('revoke all on all tables in schema leadflow from %I',r);
        end if;
    end loop;
    for t in select tablename from pg_tables where schemaname='leadflow' loop
        execute format('create policy backend on leadflow.%I for all to leadflow_backend
                        using (true) with check (true)',t);
    end loop;
end $$;
