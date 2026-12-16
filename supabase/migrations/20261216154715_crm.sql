create schema leadflow;
revoke all on schema leadflow from public;
set local search_path = leadflow, pg_catalog;

-- BEGIN PORTABLE TABLES
create table leads (
    id uuid primary key not null,
    source text not null check (source in ('instagram','website')),
    source_history jsonb not null,
    source_ids jsonb not null,
    name text, email text, phone text, company text, location text,
    requirement text, budget numeric check (budget >= 0), currency text,
    timeline text, decision_maker boolean,
    score integer check (score between 0 and 100),
    classification text check (classification in ('Hot','Warm','Cold')),
    scoring_reason text, confidence double precision check (confidence between 0 and 1),
    signals jsonb, owner text,
    status text not null check (status in ('New','Qualifying','Scored','Follow-up Sent',
        'Handed Over','Parked','Closed','Opted-out')),
    opted_out boolean not null check (opted_out = (status = 'Opted-out')),
    created_at timestamptz not null, updated_at timestamptz not null
);

create table lead_identities (
    kind text not null check (kind in ('email','phone','instagram','website')),
    value text not null check (length(value)>0),
    lead_id uuid not null references leads,
    primary key (kind, value),
    unique (lead_id, kind)
);

create table webhook_events (
    source text not null check (source in ('instagram','website','internal')),
    event_id text not null check (length(event_id)>0),
    fingerprint text not null,
    lead_id uuid references leads,
    outcome text not null check (outcome in ('claimed','applied','conflict')),
    created_at timestamptz not null,
    primary key (source,event_id)
);
create index events_by_lead on webhook_events(lead_id);

create table activities (
    id uuid primary key not null, lead_id uuid not null references leads,
    kind text not null, status text not null, created_at timestamptz not null
);
create index activities_by_lead on activities(lead_id,created_at);

create table outbound_actions (
    idempotency_key text primary key not null check (length(idempotency_key)>0),
    lead_id uuid not null references leads,
    kind text not null, state text not null default 'pending'
        check (state in ('pending','sent','cancelled','failed')),
    created_at timestamptz not null
);
create index actions_by_lead on outbound_actions(lead_id,state);

create table meetings (
    id uuid primary key not null, lead_id uuid not null references leads,
    provider text not null, starts_at timestamptz, state text not null,
    created_at timestamptz not null
);
create index meetings_by_lead on meetings(lead_id);

create table human_reviews (
    id uuid primary key not null, lead_id uuid references leads,
    source text not null, event_id text not null, reason text not null,
    candidates jsonb not null, resolved_at timestamptz, created_at timestamptz not null,
    unique (source,event_id),
    foreign key (source,event_id) references webhook_events
);
create index reviews_by_lead on human_reviews(lead_id);

create table audit_logs (
    id uuid primary key not null, lead_id uuid references leads,
    source text not null, event_id text not null,
    masked_input jsonb, masked_output jsonb, decision text not null, action text,
    model_version text, prompt_version text, created_at timestamptz not null,
    foreign key (source,event_id) references webhook_events
);
create index audit_by_event on audit_logs(source,event_id);
create index audit_by_lead on audit_logs(lead_id);

create table error_queue (
    id uuid primary key not null, lead_id uuid references leads,
    operation_key text unique not null, error_code text not null,
    encrypted_payload bytea not null, attempts integer not null default 0 check (attempts>=0),
    next_attempt_at timestamptz, created_at timestamptz not null
);
create index errors_by_lead on error_queue(lead_id);
create index errors_due on error_queue(next_attempt_at);
-- END PORTABLE TABLES

alter table leads add constraint email_normalized check (email = lower(btrim(email))),
    add constraint phone_normalized check (phone ~ '^\+[1-9][0-9]{7,14}$'),
    add constraint currency_format check (currency ~ '^[A-Z]{3}$'),
    add constraint valid_sources check (jsonb_typeof(source_history)='array'
        and jsonb_typeof(source_ids)='object' and source_history ? source);
alter table lead_identities add constraint normalized_identity check (
    (kind <> 'email' or value = lower(btrim(value))) and
    (kind <> 'phone' or value ~ '^\+[1-9][0-9]{7,14}$'));

do $$
declare t text;
begin
    for t in select tablename from pg_tables where schemaname='leadflow' loop
        execute format('alter table leadflow.%I enable row level security', t);
    end loop;
end $$;
