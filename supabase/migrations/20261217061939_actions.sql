-- Additive private state. Existing backend grants and RLS remain unchanged.
set local search_path = leadflow, pg_catalog;
-- BEGIN PORTABLE ACTIONS
alter table leads add column automation jsonb;
alter table outbound_actions add column source text;
alter table outbound_actions add column event_id text;
alter table outbound_actions add column conversation_id text;
alter table outbound_actions add column due_at timestamptz;
alter table outbound_actions add column completed_at timestamptz;
alter table outbound_actions add column attempts integer check(attempts>=0);
alter table outbound_actions add column max_attempts integer check(max_attempts>0);
alter table outbound_actions add column delivery_id uuid;
alter table outbound_actions add column template_version text;
alter table outbound_actions add column last_error text;
alter table outbound_actions add column details jsonb;
alter table meetings add column details jsonb;
alter table human_reviews add column details jsonb;
create unique index simulation_slot on meetings(starts_at)
    where provider='leadflow_demo' and state='booked';
create unique index simulation_lead on meetings(lead_id)
    where provider='leadflow_demo' and state='booked';
create unique index simulated_delivery on outbound_actions(delivery_id) where delivery_id is not null;
create index actions_due on outbound_actions(due_at, idempotency_key) where state='pending';
create index actions_sent on outbound_actions(lead_id,completed_at) where state='sent';
create index open_reviews on human_reviews(created_at) where resolved_at is null;
-- END PORTABLE ACTIONS
alter table outbound_actions add constraint action_event foreign key(source,event_id)
    references webhook_events(source,event_id);
create index action_event_ref on outbound_actions(source,event_id);
alter table outbound_actions add constraint action_envelope check (details is null or
    (jsonb_typeof(details)='object' and source is not null and event_id is not null
    and conversation_id is not null and due_at is not null and attempts is not null
    and max_attempts is not null and attempts <= max_attempts));
