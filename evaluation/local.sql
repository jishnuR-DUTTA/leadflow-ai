-- Local disposable database only. Apply after the five CRM migrations.
create schema evaluation;
create table evaluation.checkpoints (
    run_id text, variant text, case_id text, fingerprint text not null,
    result jsonb not null, primary key(run_id,variant,case_id)
);
grant usage on schema evaluation to leadflow_backend;
grant select,insert on evaluation.checkpoints to leadflow_backend;
