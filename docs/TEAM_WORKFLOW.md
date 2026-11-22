
# Paris Bike Flow — Team Collaboration Guide

> Proposed workflow for team discussion and approval on Monday.

## 1. Team Structure

We are a team of four developers working in two pairs.

### Pair A — Live Data Streaming
- Members: To be confirmed
- Focus: Vélib' API, RabbitMQ, Python ingestion worker
- Destination: Shared PostgreSQL database

### Pair B — Historical Data
- Members: To be confirmed
- Focus: Historical Parquet files, Polars, data transformations
- Destination: Shared PostgreSQL database

Both pairs contribute to:
- Database schema and integration
- Streamlit dashboard
- Automated tests
- Documentation and final presentation

Pair assignments and responsibilities can rotate.

## 2. Git Workflow

Git is our version control system.

We use:
- `main` — Shared, stable project branch
- Feature branches — Separate branches for individual tasks
- Pull Requests (PRs) — Requests to review changes before merging into `main`

### Workflow

1. Pull the latest changes from `main`.
2. Create a feature branch.
3. Implement a small task.
4. Test the changes locally.
5. Commit and push the feature branch.
6. Open a Pull Request.
7. Request a review from someone in the other pair.
8. Merge only after review and successful checks.
9. Update local `main` before starting the next task.

Avoid committing directly to `main` during team development.

## 3. Pair Programming

Each pair works together rather than dividing every task into isolated pieces.

- **Driver:** Writes the code.
- **Navigator:** Reviews the logic, asks questions, and helps identify problems.
- Switch roles approximately every 30–45 minutes.
- Both members should understand and be able to explain the implementation.

## 4. Avoiding Conflicts

- Agree on shared database tables and column names before implementing pipelines.
- Keep Pull Requests small.
- Avoid editing the same files simultaneously when possible.
- Communicate interface changes before merging.
- Integrate streaming and historical components early.
- Do not commit `.env`, passwords, API keys, or other secrets.

## 5. Daily Coordination

### Morning — 10 minutes
- What did we complete?
- What are we working on today?
- Are there any blockers?
- Are shared interfaces changing?

### During the Day
- Work in pairs.
- Share progress and blockers.
- Review Pull Requests across pairs.
- Test integration regularly.

### End of Day — 10 minutes
- Demonstrate working functionality.
- Confirm merged changes.
- Record unfinished tasks.
- Agree on priorities for the next day.

## 6. Shared Definition of Done

A task is complete when:

- The implementation works locally.
- Relevant tests pass.
- No secrets are committed.
- Documentation is updated where needed.
- Another team member has reviewed the Pull Request.
- Changes are merged into `main`.

## 7. Project Priorities

1. Working end-to-end data pipelines
2. Reliable PostgreSQL storage
3. Functional Streamlit dashboard
4. Integration tests and data quality checks
5. Clear documentation and final demonstration

Additional features should not delay the Minimum Viable Product (MVP) — the smallest working version that delivers the project's essential value.
