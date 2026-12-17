# Phase 6 migration and rollback

The actions migration extends four private tables in one PostgreSQL transaction. It adds only nullable columns, checks applying to new fields, a composite reference to webhook_events and indexes. Two partial unique indexes constrain active leadflow_demo meetings by lead and by UTC start. A nullable unique delivery identifier protects receipts. No existing row needs backfill. Existing RLS, grants and constraints stay in force.

## Before applying

Check the configured database project against the Supabase project ID, check migration history and inspect private schema columns. Compare counts of affected tables and fingerprints of policies, table grants and existing constraints before and after. Check for duplicate active leadflow_demo meetings grouped separately by starts_at and lead_id. No prior action can have a value in a new nullable delivery_id column.

## Recovery

A statement failure must roll back the entire migration transaction. After commit, stop the worker and pause inbound traffic before rollback. Set LEADFLOW_ACTIONS_ENABLED=false and restart the compatible service. This retains the Phase 5 qualification path. Keep the new nullable columns and indexes in place. Review outstanding work before re-enabling the worker. Preserve all history and do not drop objects or alter permissions. An older binary that validates SELECT * strictly needs the compatible lead decoder. For a database-level reversal obtain separate approval, take a protected backup and test recovery on an isolated copy before any destructive operation.
