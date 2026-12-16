-- Nullable for historical commands and internal CRM operations.
set local search_path = leadflow, pg_catalog;
-- BEGIN PORTABLE CAPTURE
alter table webhook_events add column normalized_event jsonb;
alter table webhook_events add column activity_id uuid references activities(id);
create unique index events_activity on webhook_events(activity_id);
create index leads_recent on leads(updated_at desc, id);
-- END PORTABLE CAPTURE
alter table webhook_events add constraint capture_envelope check (
    normalized_event is null or (
        jsonb_typeof(normalized_event) = 'object'
        and normalized_event->>'source' = source
        and normalized_event->>'event_id' = event_id
        and (outcome = 'conflict' or activity_id is not null)
    )
);
