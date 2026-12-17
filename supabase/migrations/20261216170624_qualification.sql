-- No change to existing data, permissions or RLS policies.
set local search_path = leadflow, pg_catalog;
-- BEGIN PORTABLE QUALIFICATION
alter table leads add column qualification jsonb;
alter table webhook_events add column qualification_result jsonb;
alter table webhook_events add column qualification_claim uuid;
alter table webhook_events add column qualification_until timestamptz;
alter table audit_logs add column qualification_attempt jsonb;
-- END PORTABLE QUALIFICATION
alter table leads add constraint qualification_object check (jsonb_typeof(qualification)='object');
alter table webhook_events add constraint qualification_object check (jsonb_typeof(qualification_result)='object');
