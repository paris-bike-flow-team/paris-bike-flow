# Paris Bike Flow — Team Collaboration and Engineering Workflow

> Post-MVP engineering workflow. Existing project practices are retained, while additional engineering standards are proposed for team review.

## 1. Purpose

This document defines how the Paris Bike Flow team collaborates, maintains the existing implementation and develops future improvements.

Our objectives are to:

- Maintain a stable and reproducible application.
- Protect shared infrastructure and data.
- Improve software quality and reliability.
- Distribute responsibilities clearly.
- Encourage knowledge sharing.
- Maintain professional engineering documentation.
- Ensure that technical decisions are transparent and traceable.

## 2. Team Structure and Responsibilities

Paris Bike Flow is developed by four team members.

### Member 1 — Architecture and Platform Integration

Primary responsibilities:

- System architecture.
- Cloud application deployment.
- Streaming producer.
- Integration between application components.
- Live data freshness and map integration.
- Infrastructure configuration.
- Architecture Decision Records.
- Deployment and operational documentation.

### Member 2 — Streaming Reliability and Live Dashboard

Primary responsibilities:

- RabbitMQ consumer.
- Message acknowledgments and redelivery.
- Failure recovery.
- Duplicate handling.
- Streaming reliability tests.
- Live dashboard functionality.
- Station search, status cards and filters.
- Streaming performance documentation.

### Member 3 — Historical Ingestion and Data Quality

Primary responsibilities:

- Historical data ingestion.
- Parquet data processing.
- Database schema and constraints.
- Station metadata loading.
- Google Secret Manager integration.
- Secure database access.
- Data validation and quality documentation.

### Member 4 — Historical Analytics and Visualization

Primary responsibilities:

- Historical SQL queries.
- Hourly aggregations.
- Streamlit database connectivity.
- Historical dashboard.
- Historical charts and data export.
- Analytics tests.
- Dashboard documentation and visual examples.

### 2.1 Shared Ownership

Primary ownership does not imply exclusive ownership.

All team members contribute to:

- Architecture discussions.
- Technical decision-making.
- Integration testing.
- Pull request reviews.
- Documentation.
- Troubleshooting.
- Knowledge sharing.

Every team member should understand the complete data flow, even when their primary responsibility covers only one component.

## 3. Collaboration Model

The project originally proposed working in two pairs:

- Pair A: Live data streaming.
- Pair B: Historical data processing.

Pair programming remains useful for complex implementation tasks, debugging and architectural changes.

Independent development is appropriate when tasks have clearly defined responsibilities and do not introduce conflicting changes.

### 3.1 Pair Programming

- Driver: Implements the solution.
- Navigator: Reviews the logic, identifies risks and proposes improvements.
- Switch roles approximately every 30–45 minutes where practical.
- Both members should understand the resulting implementation.

### 3.2 Parallel Development

Before starting parallel work:

1. Agree on task ownership.
2. Identify shared files and dependencies.
3. Define expected interfaces.
4. Identify integration risks.
5. Agree on acceptance criteria.
6. Create separate branches.

Changes to shared interfaces must be communicated before implementation or merging.

## 4. Git Branching Strategy

The repository uses Git for version control and GitHub for collaboration.

The `main` branch represents the shared integration branch and should remain stable.

Development takes place on separate branches.

### 4.1 Branch Naming

Recommended conventions:

| Prefix | Purpose | Example |
|---|---|---|
| feature/ | New functionality | feature/station-forecasting |
| fix/ | Bug correction | fix/consumer-reconnection |
| docs/ | Documentation | docs/architecture-deployment |
| refactor/ | Internal code improvement | refactor/database-connection |
| test/ | Test implementation | test/message-redelivery |
| perf/ | Performance improvement | perf/history-queries |
| chore/ | Maintenance | chore/dependency-management |

### 4.2 Start a New Task

Check the current repository state:

```bash
git status -sb
```

Ensure existing work has been committed or safely preserved.

Update the local main branch:

```bash
git switch main
git pull --ff-only origin main
```

Create a dedicated branch:

```bash
git switch -c feature/your-task-name
```

Do not implement unrelated changes directly on `main`.

## 5. Development Workflow

The recommended development lifecycle is:

```mermaid
flowchart TD
    A["Define task and acceptance criteria"] --> B["Update local main"]
    B --> C["Create dedicated branch"]
    C --> D["Implement changes"]
    D --> E["Run relevant tests"]
    E --> F["Review local changes"]
    F --> G["Commit and push"]
    G --> H["Open Pull Request"]
    H --> I["Team review"]
    I --> J{"Approved?"}
    J -->|No| D
    J -->|Yes| K["Merge into main"]
    K --> L["Synchronize local repositories"]
```

### 5.1 Keep Changes Focused

A branch should address one clearly defined objective.

Avoid combining unrelated changes such as:

- Documentation and new application features.
- Database migrations and dashboard redesign.
- Dependency upgrades and unrelated bug fixes.
- Infrastructure changes and formatting cleanup.

Smaller changes are easier to review, test and troubleshoot.

## 6. Commit Conventions

Commit messages should clearly describe the purpose of the change.

Recommended format:

```text
type(scope): short description
```

Examples:

```text
docs(architecture): document unified PostgreSQL storage
docs(deployment): explain local Cloud SQL proxy override
feat(streaming): add publisher confirmations
fix(consumer): handle database connection failures
test(streaming): verify duplicate message handling
perf(history): optimize hourly aggregation queries
refactor(database): separate reader and writer connections
```

These examples illustrate the naming convention and do not imply that the described features are already implemented.

### 6.1 Review Before Committing

```bash
git status -sb
git diff --stat
git diff
git diff --check
```

Stage only the intended files:

```bash
git add path/to/file
```

Review staged changes:

```bash
git diff --cached
```

Create the commit:

```bash
git commit -m "docs(scope): describe the change"
```

Push the branch:

```bash
git push -u origin HEAD
```

Avoid staging unrelated local files or sensitive configuration.

## 7. Pull Request Workflow

PR stands for Pull Request.

A Pull Request allows the team to review proposed changes before integrating them into `main`.

### 7.1 Pull Request Description

Each Pull Request should include:

- Summary of changes.
- Reason for the change.
- Components affected.
- Testing performed.
- Documentation updated.
- Known limitations.
- Potential risks.
- Deployment or migration requirements.

Recommended template:

```markdown
## Summary

Describe the changes.

## Motivation

Explain why the changes are needed.

## Changes

- Change 1
- Change 2

## Validation

- [ ] Relevant tests executed
- [ ] Configuration validated where applicable
- [ ] Documentation reviewed
- [ ] No credentials included

## Risks and Limitations

Describe remaining risks or incomplete work.

## Deployment Impact

Explain whether rebuilding, restarting or database
migration is required.
```

### 7.2 Code Review

At least one other team member should review each Pull Request before merging.

Where practical, request a reviewer outside the primary component ownership area to encourage knowledge sharing.

Reviewers should consider:

- Correctness.
- Readability.
- Maintainability.
- Security.
- Data integrity.
- Performance.
- Error handling.
- Test coverage.
- Compatibility with existing components.
- Documentation accuracy.

### 7.3 Review Outcomes

GitHub supports three common review outcomes:

| Outcome | Meaning |
|---|---|
| Comment | Feedback or questions without formal approval |
| Approve | Reviewer considers the changes acceptable |
| Request changes | Issues should be resolved before merging |

Significant correctness, security or data integrity concerns should be resolved before approval.

### 7.4 Merge Requirements

Before merging:

- Required reviews are completed.
- Relevant tests pass.
- Conflicts are resolved.
- The branch is compatible with the current main branch.
- Documentation reflects implementation changes.
- No secrets or unrelated files are included.

Merge commits may be used to preserve the history of significant feature integration.

The final merge strategy should remain consistent with team agreements.

## 8. Synchronizing and Avoiding Conflicts

Before starting a new task, synchronize the local main branch.

For an existing feature branch that needs updates from main:

```bash
git fetch origin
git merge origin/main
```

Review and resolve any conflicts carefully.

Run relevant tests again after resolving conflicts.

Avoid:

- Force-pushing shared branches without coordination.
- Overwriting another team member's changes.
- Editing shared schema files simultaneously without agreement.
- Merging incompatible interface changes.
- Leaving long-running branches unnecessarily disconnected from main.

## 9. Shared Interfaces and Data Contracts

The streaming pipeline, historical ingestion and dashboard depend on shared interfaces.

Important interfaces include:

- RabbitMQ message structure.
- Station identifiers.
- PostgreSQL table definitions.
- Timestamp representation.
- Observation uniqueness constraints.
- Environment variables.
- Database connection configuration.

The current implementation uses shared PostgreSQL tables:

- `public.stations`
- `public.snapshots`

Changes to these interfaces require coordination between affected component owners.

An interface change should document:

1. Current behavior.
2. Proposed behavior.
3. Reason for the change.
4. Affected components.
5. Compatibility implications.
6. Migration requirements.
7. Validation strategy.

See [DATA_CONTRACT.md](DATA_CONTRACT.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

## 10. Architecture Decision Records

ADR stands for Architecture Decision Record.

ADRs document important technical decisions, their context, alternatives and consequences.

Architecture decisions should be recorded when they significantly affect:

- Database technology.
- Data storage strategy.
- Message delivery guarantees.
- Cloud infrastructure.
- Security architecture.
- Data retention.
- Scalability.
- Reliability.
- Application integration.

Existing records are maintained in:

[Architecture Decision Records](adr/README.md)

### 10.1 Decision Lifecycle

Recommended decision statuses:

- Proposed.
- Accepted.
- Rejected.
- Superseded.

Decision approval and implementation status should be tracked separately.

An accepted decision is not necessarily implemented, and an implemented solution may still require retrospective documentation and formal team acceptance.

### 10.2 Changing an Existing Decision

Do not silently rewrite historical architectural decisions.

When an important decision changes:

1. Create a new ADR.
2. Explain the new context.
3. Evaluate alternatives.
4. Document the consequences.
5. Obtain team review.
6. Update the previous record's status where appropriate.
7. Link the related records.

## 11. Testing and Validation

Testing requirements depend on the type of change.

### 11.1 Application Changes

Application changes should include relevant:

- Unit tests.
- Integration tests.
- Error-handling tests.
- Regression tests.
- Manual functional verification.

Existing automated tests are maintained in the `tests/` directory.

### 11.2 Python Documentation Changes

For documentation-only changes inside Python files, verify syntax:

```bash
python3 -m py_compile path/to/module.py
```

Review the Git diff to confirm that application logic has not changed unintentionally.

Syntax validation does not replace functional testing.

### 11.3 Docker Configuration Changes

Validate local configuration:

```bash
docker compose --profile app config --quiet
```

Validate cloud configuration:

```bash
docker compose -f docker-compose.cloud.yml config --quiet
```

Configuration validation does not prove runtime connectivity or application correctness.

### 11.4 Database Changes

Database changes require additional review.

Consider:

- Existing data compatibility.
- Constraints and indexes.
- Query performance.
- Migration safety.
- Database permissions.
- Rollback requirements.
- Effects on live ingestion and historical analytics.

Do not test destructive database operations against the shared cloud database.

### 11.5 Performance Changes

Performance improvements should include measurable evidence where practical.

Record:

- Test environment.
- Dataset size.
- Query or operation tested.
- Baseline measurements.
- Measurements after the change.
- Test limitations.

Avoid claiming improvements without supporting measurements.

### 11.6 Documentation Changes

Verify:

- Technical accuracy against the implementation.
- Markdown formatting.
- Mermaid diagrams.
- Relative file links.
- Command syntax.
- Consistent terminology.
- Absence of sensitive information.

Documentation must distinguish current functionality from planned improvements.

## 12. Shared Cloud Infrastructure

The reference cloud deployment uses:

- Google Compute Engine.
- Google Cloud SQL for PostgreSQL.
- Cloud SQL Auth Proxy.
- Docker Compose.
- RabbitMQ.
- Streamlit.

Cloud infrastructure is shared by the team.

### 12.1 Coordination Requirements

Obtain team agreement before:

- Stopping the shared virtual machine.
- Restarting shared application services.
- Changing database credentials.
- Modifying Identity and Access Management (IAM) permissions.
- Applying database migrations.
- Starting large historical imports.
- Running resource-intensive performance tests.
- Deleting cloud resources.

### 12.2 Local Development Against Cloud SQL

Developers may use the local cloud Compose override described in the deployment guide.

Use an authorized read-only database account for dashboard development where available.

Do not start additional streaming pipelines against the shared database without coordination.

The current application configuration does not fully separate consumer and dashboard database credentials. This remains an identified security improvement.

### 12.3 Deployment Ownership

Before deploying application changes:

1. Confirm the approved Git commit.
2. Coordinate with the team.
3. Validate the configuration.
4. Determine whether rebuilding is necessary.
5. Review migration requirements.
6. Deploy the approved changes.
7. Verify application health.
8. Record the deployed version.

See [DEPLOYMENT.md](DEPLOYMENT.md) and [RUNBOOK.md](RUNBOOK.md).

## 13. Security and Credential Management

All team members are responsible for protecting project credentials.

Never commit:

- .env files containing actual credentials.
- Service account JSON keys.
- Database passwords.
- Application Programming Interface (API) keys.
- Access tokens.
- Private SSH keys.

Use .env.example for documented configuration placeholders.

Keep personal configuration overrides and credential files outside version control.

Follow the principle of least privilege when requesting cloud and database access.

If credentials are accidentally exposed, notify the team and arrange revocation or rotation. Removing a secret from the latest Git commit does not necessarily remove it from Git history.

## 14. Documentation Standards

Documentation is part of the engineering deliverable.

### 14.1 Repository Documentation

| Document | Purpose |
|---|---|
| README.md | Project introduction and navigation |
| docs/ARCHITECTURE.md | System architecture and data flow |
| docs/DEPLOYMENT.md | Configuration and deployment |
| docs/RUNBOOK.md | Operational procedures |
| docs/TEAM_WORKFLOW.md | Collaboration standards |
| docs/DATA_CONTRACT.md | Shared data interfaces |
| docs/HISTORICAL_DASHBOARD.md | Historical analytics |
| docs/adr/ | Architectural decisions |

Additional component documentation will be introduced during the documentation sprint.

### 14.2 Writing Standards

Documentation should:

- Use clear technical English.
- Explain abbreviations at first use.
- Include reproducible command examples.
- Explain important architectural trade-offs.
- Identify known limitations.
- Use diagrams where they improve understanding.
- Avoid undocumented assumptions.
- Distinguish measured results from estimates.
- Distinguish implemented features from proposed improvements.

### 14.3 Code Documentation

Use Python docstrings and comments to explain:

- Module responsibilities.
- Function purpose.
- Important parameters and return values.
- Non-obvious implementation decisions.
- Error-handling behavior.
- Data integrity considerations.
- Known limitations.

Comments should explain why a decision was made rather than simply repeat the code.

## 15. Documentation Sprint Responsibilities

The current documentation sprint is divided by component ownership.

### Member 1 — Architecture and Platform

- README.md
- docs/ARCHITECTURE.md
- docs/DEPLOYMENT.md
- docs/RUNBOOK.md
- docs/TEAM_WORKFLOW.md
- docs/adr/
- streaming/producer.py
- dashboard/app.py
- dashboard/freshness.py
- dashboard/live_map.py
- dashboard/live_queries.py
- dashboard/live_preview.py
- Dockerfile
- docker-compose.yml
- docker-compose.cloud.yml
- .env.example

The personal local cloud Compose override is documented but remains outside the shared repository.

### Member 2 — Streaming and Reliability

- docs/STREAMING.md
- docs/TESTING_AND_PERFORMANCE.md
- streaming/consumer.py
- dashboard/live.py
- tests/test_consumer.py

### Member 3 — Historical Ingestion and Data Quality

- docs/HISTORICAL_INGESTION.md
- docs/DATA_CONTRACT.md
- docs/DATA_QUALITY.md
- ingest.py
- database/load_stations.py
- database/schema.sql
- database/stations_schema.sql
- Relevant historical data preparation scripts.

The existing root-level guide.md should be reviewed and relocated to the historical ingestion documentation, with affected links updated.

### Member 4 — Historical Analytics

- docs/HISTORICAL_DASHBOARD.md
- Dashboard screenshots and supporting visuals.
- dashboard/db.py
- dashboard/history.py
- dashboard/history_queries.py
- database/hourly_snapshots.sql
- tests/test_history.py
- tests/test_hourly_snapshots.py

### 15.1 Documentation Sprint Integration Order

```mermaid
flowchart TD
    M1["Member 1: Architecture and foundation"]
    PR["Review and merge foundation PR"]
    MAIN["Updated main branch"]
    M2["Member 2: Streaming documentation"]
    M3["Member 3: Ingestion documentation"]
    M4["Member 4: Analytics documentation"]
    REVIEW["Review component Pull Requests"]
    FINAL["Final integrated documentation review"]

    M1 --> PR
    PR --> MAIN
    MAIN --> M2
    MAIN --> M3
    MAIN --> M4
    M2 --> REVIEW
    M3 --> REVIEW
    M4 --> REVIEW
    REVIEW --> FINAL
```

Members 2, 3 and 4 should synchronize with the updated main branch after the foundation Pull Request is merged.

They can then complete their assigned documentation tasks in parallel.

### 15.2 Sprint Scope

The documentation sprint does not include:

- New application features.
- Database schema changes.
- Dependency upgrades.
- Changes to message delivery behavior.
- Changes to production credentials.
- Infrastructure redesign.
- Unnecessary application redeployment.

Identified functional improvements should be recorded as separate engineering tasks.

## 16. Team Coordination

### 16.1 Before Starting Work

Agree on:

- Task objectives.
- Responsibilities.
- Expected deliverables.
- Shared dependencies.
- Acceptance criteria.

### 16.2 During Development

Communicate:

- Progress.
- Blockers.
- Interface changes.
- Unexpected implementation limitations.
- Requests for technical review.

### 16.3 Before Completing Work

Confirm:

- Relevant validation has been performed.
- Changes are ready for review.
- Documentation is accurate.
- Remaining limitations are recorded.
- Other team members understand the integration impact.

Short coordination meetings should be used when they provide value, rather than creating unnecessary overhead.

## 17. Definition of Done

DoD stands for Definition of Done.

A development task is complete when all applicable criteria have been satisfied.

### Implementation

- [ ] Acceptance criteria are satisfied.
- [ ] Changes remain within the agreed scope.
- [ ] Existing functionality is preserved where required.
- [ ] Error handling is appropriate.

### Validation

- [ ] Relevant tests pass.
- [ ] Configuration is validated where applicable.
- [ ] Integration impact is reviewed.
- [ ] Performance claims are supported by evidence.

### Documentation

- [ ] Relevant documentation is updated.
- [ ] Commands and file references are accurate.
- [ ] Known limitations are recorded.
- [ ] Architectural decisions are documented where required.

### Security

- [ ] No credentials are committed.
- [ ] Appropriate permissions are used.
- [ ] Shared data is protected.
- [ ] Infrastructure changes are coordinated.

### Collaboration

- [ ] Pull Request description is complete.
- [ ] Another team member has reviewed the changes.
- [ ] Review feedback is resolved.
- [ ] Changes are merged into main.

### Deployment, Where Applicable

- [ ] Deployment requirements are documented.
- [ ] Shared infrastructure changes are approved.
- [ ] Application health is verified.
- [ ] The deployed version is recorded.

## 18. Post-MVP Engineering Priorities

The Minimum Viable Product (MVP) established the project's essential functionality.

Future engineering work should prioritize reliability, maintainability and security before unnecessary feature expansion.

Proposed improvement areas include:

| Area | Improvement |
|---|---|
| Streaming reliability | RabbitMQ publisher confirmations |
| Failure recovery | Bounded retries and exponential backoff |
| Failed messages | Dead-Letter Queue (DLQ) |
| Database security | Separate reader and writer credentials |
| Cloud authentication | Keyless authentication |
| Data lifecycle | Retention and archival strategy |
| Performance | Index evaluation and query optimization |
| Historical deployment | Correct the outdated Compose loader entry point |
| Automated validation | Continuous Integration (CI) |
| Dependencies | Reproducible dependency versions |
| Observability | Structured logging, metrics and alerting |
| Scalability | Evaluate partitioning and analytical storage when justified |

These improvements are proposed engineering priorities, not claims of existing functionality.

Implementation should be planned through separate tasks, reviewed Pull Requests and architectural decisions where appropriate.

## 19. Guiding Principles

- Protect working functionality.
- Prefer small, reviewed changes.
- Measure before optimizing.
- Protect shared data and credentials.
- Document important decisions.
- Communicate changes early.
- Make limitations visible.
- Share knowledge across the team.
- Choose technologies based on actual requirements.

The objective is not simply to add more technologies, but to build a reliable, understandable and maintainable data engineering system.

---

Project: Paris Bike Flow

Document: Team Collaboration and Engineering Workflow

Version: 2.0

Status: Post-MVP workflow — proposed updates for team review
