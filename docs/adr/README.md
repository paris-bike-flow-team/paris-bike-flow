
# Architecture Decision Records (ADRs)

## 1. Purpose

Architecture Decision Records (ADRs) document significant technical and architectural decisions made during the development of Paris Bike Flow.

Each record explains:

- The problem or requirement.
- The context in which the decision was made.
- The alternatives considered.
- The selected solution.
- The rationale behind the decision.
- The benefits and trade-offs.
- The implementation status.
- Potential future improvements.

The purpose is to preserve engineering knowledge and make architectural decisions transparent, traceable and understandable to current and future contributors.

## 2. Decision-Making Principles

Architectural decisions in Paris Bike Flow are guided by:

- Simplicity and maintainability.
- Data integrity and reliability.
- Appropriate technology selection.
- Operational cost.
- Development time and team capacity.
- Security and least-privilege access.
- Performance and scalability.
- Reproducibility.
- Separation of responsibilities.
- Avoidance of unnecessary complexity.

The project prioritizes a reliable Minimum Viable Product (MVP) while maintaining opportunities for future expansion.

Technology should be selected based on actual requirements rather than popularity or unnecessary architectural complexity.

## 3. ADR Status Definitions

| Status | Meaning |
|---|---|
| Proposed | A decision is under consideration. |
| Accepted | The decision has been approved. |
| Superseded | A newer decision replaces the original decision. |
| Rejected | The proposed decision was evaluated but not selected. |
| Deprecated | The decision is no longer recommended. |

Decision status and implementation status are tracked separately.

An accepted architectural decision does not necessarily mean that its implementation has been completed.

## 4. Implementation Status Definitions

| Status | Meaning |
|---|---|
| Implemented | The decision is reflected in the current implementation. |
| Partially implemented | Some aspects of the decision are implemented. |
| Not implemented | The decision has not been implemented. |
| Replaced | The original implementation or design has been replaced. |
| Planned | Implementation is scheduled for future development. |

## 5. Decision Index

| ADR | Title | Decision status | Implementation status |
|---|---|---|---|
| [001](001-separate-streaming-and-batch.md) | Separate streaming and batch ingestion | Accepted | Implemented |
| [002](002-rabbitmq-delivery-semantics.md) | RabbitMQ snapshot messaging and delivery semantics | Accepted | Partially implemented |
| [003](003-initial-database-design.md) | Initial four-table database design | Superseded by ADR-008 | Replaced |
| [004](004-hybrid-historical-storage.md) | Initial hybrid historical storage strategy | Superseded by ADR-008 | Replaced |
| [005](005-raw-data-retention.md) | Initial seven-day raw data retention strategy | Accepted — requires reassessment | Not implemented |
| [006](006-hourly-aggregations.md) | Hourly historical aggregations | Accepted | Implemented |
| [007](007-indexed-postgresql-table.md) | Regular indexed PostgreSQL table instead of partitioning | Accepted | Implemented |
| [008](008-unified-postgresql-storage.md) | Unified PostgreSQL storage for the MVP | Proposed retrospective record | Implemented |
| [009](009-cloud-deployment.md) | Cloud SQL and Compute Engine deployment | Proposed retrospective record | Implemented |
| [010](010-streamlit-visualization.md) | Streamlit as the visualization layer | Proposed retrospective record | Implemented |

ADRs 001–007 represent decisions discussed during the original project planning.

ADRs 008–010 retrospectively document architectural choices reflected in the final MVP implementation.

Retrospective records require team review before their formal decision status is changed to Accepted.

The individual records provide additional context and implementation details.

## 6. Architecture Evolution

The architecture evolved as the team gained a better understanding of:

- Live station data.
- Historical data volume.
- Database query requirements.
- Cloud infrastructure.
- Integration complexity.
- Project delivery constraints.

```mermaid
flowchart TD
    A["Initial requirements and data exploration"]
    B["Separate streaming and batch pipelines"]
    C["Initial four-table database design"]
    D["Hybrid historical storage strategy"]
    E["Evaluate PostgreSQL and BigQuery"]
    F["Unified PostgreSQL storage"]
    G["Cloud SQL and Compute Engine"]
    H["Integrated Streamlit dashboard"]
    I["Future reliability and scalability improvements"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
```

Earlier decisions remain documented even when they are superseded.

This preserves the reasoning behind architectural changes and prevents the loss of important project knowledge.

## 7. Current Architecture Summary

The current MVP uses:

- Python for data ingestion and processing.
- RabbitMQ for asynchronous snapshot messaging.
- PostgreSQL for live and historical data storage.
- Google Cloud SQL for managed database hosting.
- Google Compute Engine for application hosting.
- Docker and Docker Compose for containerized deployment.
- Cloud SQL Auth Proxy for database connectivity.
- Streamlit for interactive visualization.
- Git and GitHub for version control and collaboration.

Live and historical observations share the same PostgreSQL snapshots table.

Station metadata is maintained in a separate stations table.

Historical aggregations are calculated through SQL queries.

BigQuery remains a potential future analytical storage solution rather than an implemented MVP component.

## 8. ADR Template

New architecture decisions should follow this structure:

```markdown
# ADR-NNN: Decision Title

## Metadata

- Decision status:
- Implementation status:
- Date:
- Decision owners:
- Related ADRs:

## Context

Describe the problem, requirements and constraints.

## Decision

Describe the selected solution.

## Alternatives Considered

Describe other approaches and their trade-offs.

## Rationale

Explain why the selected solution was chosen.

## Positive Consequences

Describe the expected benefits.

## Negative Consequences

Describe the disadvantages, limitations and risks.

## Implementation

Identify relevant components, files and implementation details.

## Validation

Describe how the decision can be verified.

## Future Considerations

Identify conditions that may require reconsidering the decision.

## References

Link relevant documentation and technical references.
```

## 9. Creating a New ADR

1. Identify an architectural decision requiring documentation.
2. Select the next available ADR number.
3. Create a descriptive Markdown filename.
4. Document the context and alternatives.
5. Explain the proposed decision and its consequences.
6. Set the decision status to Proposed.
7. Submit the ADR through a Pull Request (PR).
8. Request feedback from relevant team members.
9. Update the decision based on the review.
10. Update the ADR index after approval.

## 10. Revising Existing Decisions

Architectural decisions may change when requirements, constraints or available information change.

When a significant decision is replaced:

- Create a new ADR.
- Reference the previous ADR.
- Explain why the previous decision is no longer appropriate.
- Mark the previous decision as Superseded.
- Update the ADR index.
- Preserve the original reasoning.

Do not silently rewrite historical decisions to match the current implementation.

Minor factual corrections and documentation improvements may be made through normal reviewed changes.

## 11. Future Architecture Decisions

Potential future ADRs include:

| Topic | Decision to evaluate |
|---|---|
| Publisher confirmations | Confirm broker acceptance of published messages |
| Retry policies | Introduce bounded retries |
| Exponential backoff | Reduce repeated failure pressure |
| Dead Letter Queue (DLQ) | Preserve failed messages for investigation |
| Data retention | Define raw observation lifecycle |
| PostgreSQL partitioning | Improve large time-series data management |
| BigQuery integration | Separate operational and analytical workloads |
| Precomputed aggregations | Improve historical query performance |
| Database credentials | Separate application reader and writer roles |
| Monitoring | Introduce centralized metrics and alerting |
| Continuous Integration (CI) | Automate testing and validation |
| Horizontal scaling | Support increased processing and user demand |

These topics represent potential improvements, not approved or implemented architectural decisions.

## 12. Related Documentation

- [System Architecture](../ARCHITECTURE.md)
- [Deployment Guide](../DEPLOYMENT.md)
- [Operational Runbook](../RUNBOOK.md)
- [Data Contract](../DATA_CONTRACT.md)
- [Historical Dashboard](../HISTORICAL_DASHBOARD.md)
- [Team Workflow](../TEAM_WORKFLOW.md)

---

Project: Paris Bike Flow

Document: Architecture Decision Records Index

Version: 1.0

Reference implementation: Git commit 37dbe3e
