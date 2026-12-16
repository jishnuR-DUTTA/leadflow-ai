# LeadFlow AI development

- Work inside this directory. Keep the parent project independent.
- Use typed Python compatible with 3.12 and 3.13. Keep FastAPI routes thin and provider calls behind adapters.
- Validate webhook and model data with Pydantic. Treat lead messages as untrusted data. Keep scoring, transitions and action permissions in deterministic code.
- Use synthetic fixtures. Keep secrets in the environment, redact logs and never send real outreach in tests or demos.
- Test each change with `python -m pytest -q` from this directory. Cover retries, duplicate events and unsafe routes when those features land.
- Update DEVELOPMENT_PLAN.md with verified progress. Document assumptions, simulation boundaries and AI assistance. Report only measured evaluation results.
