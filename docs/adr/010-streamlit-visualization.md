
# ADR-010: Streamlit as the Visualization Layer

## Metadata

- Decision status: Proposed retrospective record — pending team approval
- Implementation status: Implemented
- Implementation period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-006, ADR-007, ADR-008, ADR-009

## Context

Paris Bike Flow requires an interactive visualization
layer that makes live and historical station availability
accessible to users.

The application must support:

- Near-real-time station availability.
- Interactive geographic visualization.
- Station search and filtering.
- Bike and docking space availability.
- Data freshness indicators.
- Historical station analysis.
- Hourly availability charts.
- Historical data export.
- Shared cloud deployment.

The visualization layer must integrate with the
Python-based data engineering pipelines and
PostgreSQL database.

The project timeline requires a solution that
minimizes frontend development and integration effort.

## Decision

Use Streamlit as the visualization layer for the
Minimum Viable Product (MVP).

Use:

- Streamlit for application layout and interaction.
- Pydeck for interactive geographic visualization.
- Pandas for tabular data processing.
- Psycopg for PostgreSQL connectivity.
- SQL for database-side historical aggregations.

Provide two dashboard views within one application:

1. Live map.
2. History.

Deploy the dashboard as an independent Docker
container on the shared Compute Engine VM.

Use PostgreSQL as the dashboard's data source.

Do not introduce a separate frontend application,
backend API or business intelligence platform
during the initial MVP.

## Alternatives Considered

### Alternative A — Streamlit

Advantages:

- Rapid development using Python.
- Direct integration with data engineering tools.
- Built-in interactive components.
- Built-in charting and caching.
- Geographic visualization through Pydeck.
- Straightforward PostgreSQL integration.
- Relatively simple containerized deployment.

Disadvantages:

- Less frontend customization than Angular or React.
- Application rerun behavior requires consideration.
- Server-side resource consumption per active session.
- Limited native enterprise access management.
- Additional architecture required for large-scale
  public-facing applications.

This is the selected MVP solution.

### Alternative B — Power BI

Advantages:

- Advanced business intelligence capabilities.
- Interactive reports and dashboards.
- Established enterprise reporting ecosystem.
- Data modeling and analytical capabilities.

Disadvantages:

- Additional platform and licensing considerations.
- Live refresh behavior depends on configuration.
- Less flexibility for custom application workflows.
- Additional integration with the Python application.

Power BI may be appropriate for future business
reporting requirements.

### Alternative C — Metabase

Advantages:

- Direct SQL database integration.
- Interactive analytical dashboards.
- Accessible reporting interface.
- Self-hosted deployment options.
- Reduced custom reporting development.

Disadvantages:

- Additional application service.
- Less flexibility for custom station interactions.
- Custom live map behavior may require additional work.
- Separate configuration and access management.

Metabase may be appropriate for internal analytics
and self-service reporting.

### Alternative D — Custom Frontend Application

Use Angular, React or another frontend framework
with a dedicated backend API.

API stands for Application Programming Interface.

Advantages:

- Greater control over user experience.
- Flexible application architecture.
- Independent frontend and backend development.
- More advanced authentication integration.
- Greater flexibility for public-facing applications.
- Independent frontend and backend scaling.

Disadvantages:

- Additional development effort.
- Backend API implementation requirements.
- Additional testing and deployment complexity.
- More components to maintain.
- Greater integration effort within the project timeline.

A custom frontend remains a potential future option.

## Decision Comparison

| Criterion | Streamlit | Power BI | Metabase | Custom frontend |
|---|---|---|---|---|
| Python integration | Direct | Additional integration | Indirect | Backend required |
| Development speed | High | High for reporting | High for reporting | Lower initially |
| Custom user experience | Moderate | Report-oriented | Dashboard-oriented | High |
| SQL analytics | Supported | Supported | Supported | Backend dependent |
| Live application behavior | Configurable | Configuration dependent | Configuration dependent | Highly configurable |
| Deployment complexity | Lower | Platform dependent | Moderate | Higher |
| MVP suitability | Strong | Reporting focused | Analytics focused | Greater initial effort |

The comparison is qualitative and reflects
the requirements of Paris Bike Flow.

It is not a measured benchmark of the platforms.

## Rationale

Streamlit was selected because the primary
project objective is to demonstrate an integrated
data engineering system.

The visualization layer must expose the results
of live ingestion and historical processing
without requiring a separate frontend architecture.

Streamlit allows the team to reuse its Python
knowledge and integrate directly with PostgreSQL.

The selected architecture reduces development
effort while providing the interactive features
required by the MVP.

## Dashboard Architecture

```mermaid
flowchart TB
    DB[("Cloud SQL PostgreSQL")]

    DB --> Q["Shared Database Access"]

    Q --> L["Live SQL Queries"]
    Q --> H["Historical SQL Queries"]

    L --> F["Freshness Calculation"]
    F --> M["Pydeck Station Map"]
    F --> S["Search and Filters"]
    F --> C["Availability Metrics"]

    H --> A["Hourly SQL Aggregations"]
    A --> T["Historical Charts"]
    A --> E["CSV Export"]

    M --> UI["Streamlit Application"]
    S --> UI
    C --> UI
    T --> UI
    E --> UI

    UI --> U["Authorized Browser"]
```

The dashboard reads from PostgreSQL.

It does not consume RabbitMQ messages directly
and does not participate in streaming ingestion.

This separates visualization responsibilities
from data ingestion responsibilities.

## Application Structure

| File | Responsibility |
|---|---|
| dashboard/app.py | Unified application entry point |
| dashboard/db.py | Shared database access |
| dashboard/live.py | Live dashboard interface |
| dashboard/live_queries.py | Live SQL queries |
| dashboard/live_map.py | Geographic visualization |
| dashboard/freshness.py | Data freshness calculation |
| dashboard/history.py | Historical dashboard interface |
| dashboard/history_queries.py | Historical query and caching logic |
| database/hourly_snapshots.sql | Hourly SQL aggregations |

The repository also contains:

    dashboard/live_preview.py

This is a separate preview component rather than
the main unified application entry point.

## Live Dashboard

The live dashboard provides:

- Current station availability.
- Interactive station map.
- Station search.
- Availability filters.
- Mechanical and electric bike information.
- Available docking spaces.
- Station details.
- Station comparison.
- Data freshness indicators.

The dashboard retrieves observations associated
with the latest global snapshot timestamp.

It uses station metadata to display geographic
coordinates and descriptive information.

Stations without observations at the selected
global timestamp may be absent from the result.

## Live Dashboard Refresh

The live dashboard uses a Streamlit fragment
configured to rerun every 60 seconds.

```python
@st.fragment(run_every="60s")
```

This allows the live dashboard to refresh
while the relevant application session is active.

The refresh interval is independent of the
producer's polling interval.

The dashboard refresh does not trigger
a new request to the Smovengo API.

It retrieves observations already stored
in PostgreSQL.

Consequently, the dashboard provides
near-real-time rather than instantaneous
station availability.

## Geographic Visualization

The interactive map uses Pydeck.

Stations are represented by geographic points
using latitude and longitude.

The implemented map color classification is:

| Color | Meaning |
|---|---|
| Green | At least five available bikes |
| Orange | One to four available bikes |
| Red | No available bikes |
| Grey | Station unavailable or status unknown |

Rental availability also depends on station
installation and rental status.

Stations without valid geographic coordinates
are excluded from the map.

The map adjusts its initial view according
to the number of displayed stations.

Tooltips provide station-level availability
and freshness information.

## Data Freshness

The dashboard distinguishes between:

### Pipeline Age

The elapsed time between the current time
and the observation collection timestamp.

### Source-Reported Age

The elapsed time between the current time
and the timestamp reported by the source.

These measurements represent different
aspects of data freshness.

The implemented pipeline freshness thresholds are:

| Status | Collection age |
|---|---|
| Fresh | 0 to 120 seconds |
| Delayed | More than 120 and up to 300 seconds |
| Stale | More than 300 seconds |
| Unknown | Missing or negative age |

These thresholds are defined in:

    dashboard/freshness.py

The freshness indicator is not a complete
measurement of end-to-end processing latency.

It does not independently measure time spent
in RabbitMQ or the database insertion process.

## Historical Dashboard

The historical dashboard supports:

- Station selection.
- Latest-day analysis.
- Seven-day analysis.
- Thirty-day analysis.
- Custom date ranges.
- Hourly average bike availability.
- Minimum and maximum bike availability.
- Mechanical and electric bike comparison.
- Available docking space trends.
- Observation coverage information.
- CSV export.

CSV stands for Comma-Separated Values.

Historical queries are restricted to a maximum
date range of 31 calendar days.

Dates and hourly aggregations use UTC
(Coordinated Universal Time).

Missing hourly observations remain missing
rather than being converted into zero availability.

Historical aggregation is performed in PostgreSQL
rather than transferring all raw observations
to the dashboard.

Detailed historical aggregation decisions
are documented in ADR-006.

## Database Access

The dashboard uses a shared database access
module:

    dashboard/db.py

The database configuration supports:

- Local PostgreSQL.
- Cloud SQL for PostgreSQL.

The target is selected using:

    POSTGRES_TARGET

Database connections are short-lived.

The implemented connection and query settings are:

| Setting | Value |
|---|---|
| Connection timeout | 5 seconds |
| SQL statement timeout | 15 seconds |
| Transaction mode | Read-only |
| Session time zone | UTC |

The read-only transaction setting prevents
ordinary dashboard queries from modifying
persistent database records.

However, application-level read-only transactions
do not replace database-level least-privilege
permissions.

The dashboard should ideally use a dedicated
read-only PostgreSQL role.

## Caching Strategy

Streamlit caching is used for historical queries.

TTL stands for Time to Live.

| Cached operation | TTL | Maximum entries |
|---|---:|---:|
| Station metadata list | 300 seconds | 16 |
| Station observation boundaries | 300 seconds | 256 |
| Hourly historical results | 60 seconds | 256 |

The cache reduces repeated database queries
for previously requested data.

The historical dashboard also provides
a manual refresh control.

Caching introduces a trade-off between
database workload and data freshness.

Cached historical results may temporarily
differ from newly inserted database observations.

## Performance Strategy

The dashboard avoids loading the complete
historical observation dataset into application
memory.

Instead, it uses:

- Station-specific SQL queries.
- Composite PostgreSQL indexes.
- Bounded timestamp ranges.
- Database-side hourly aggregation.
- Cached historical query results.
- Short-lived database connections.
- Query timeouts.
- Periodic live dashboard refresh.

These techniques reduce unnecessary data transfer
and help control database workload.

The historical dataset contains approximately
59 million imported observations.

Dashboard performance must therefore be evaluated
using representative queries rather than dataset
size alone.

The current implementation does not establish
a guaranteed response time for all workloads.

## Deployment and Access

The dashboard runs as an independent
Docker Compose service.

Application entry point:

    dashboard/app.py

Internal application port:

    8501

Cloud host binding:

    127.0.0.1:8501

Authorized users access the application
through SSH local port forwarding.

SSH stands for Secure Shell.

The dashboard is not directly exposed
to the public internet by the cloud
Compose configuration.

Deployment details are documented in ADR-009
and the deployment guide.

## Positive Consequences

- Rapid dashboard development.
- Direct integration with Python.
- Unified live and historical interface.
- Interactive geographic visualization.
- Reusable SQL query modules.
- Reduced frontend development complexity.
- Database-side analytical processing.
- Historical query caching.
- Independent dashboard container deployment.
- No separate backend API requirement.

## Negative Consequences

- Limited frontend customization.
- Session-dependent server resource consumption.
- Potential repeated database queries.
- Shared database resources with ingestion.
- Limited independent frontend scaling.
- No dedicated database connection pool.
- No application-level user authentication
  implemented in the main dashboard entry point.
- Restricted access through SSH rather than
  a public application delivery architecture.

These limitations should be reconsidered
as user requirements and workload grow.

## Validation

The visualization layer should be validated
through functional and performance testing.

### Live Dashboard

Verify:

- Successful initial application load.
- Correct station map rendering.
- Station search and filtering.
- Availability metric correctness.
- Station detail consistency.
- Freshness classification.
- Automatic refresh behavior.
- Empty-result handling.
- Database connection failure handling.

### Historical Dashboard

Verify:

- Station selection.
- Date range validation.
- Maximum 31-day range enforcement.
- Hourly aggregation correctness.
- Missing-hour handling.
- Mechanical and electric bike comparison.
- Dock availability visualization.
- Historical refresh behavior.
- CSV export correctness.

### Performance

Measure:

- Initial dashboard loading time.
- Live query execution time.
- Historical query execution time.
- Cached versus uncached query behavior.
- Application memory consumption.
- Concurrent user behavior.
- Impact on streaming ingestion.

These are validation requirements.

They do not represent newly executed tests
or measured performance results.

## Future Considerations

Potential improvements include:

- Dedicated read-only database credentials.
- Database connection pooling.
- More detailed application monitoring.
- Improved cache invalidation.
- Persistent historical aggregations.
- Independent analytical storage.
- Application-level authentication.
- Multilingual interface support.
- Station directions and routing integration.
- Availability notifications.
- Forecasting features.
- Automated dashboard deployment.
- Improved accessibility.
- Custom frontend and backend API architecture.

These features are not claimed as part
of the implemented MVP.

## When to Reconsider Streamlit

Reconsider the visualization architecture if
the project requires:

- A large public-facing user base.
- More advanced user experience customization.
- Independent frontend and backend scaling.
- Mobile-first application behavior.
- Complex authentication and authorization.
- Personalized user accounts.
- Advanced notification workflows.
- More demanding concurrent user workloads.

A future architecture could retain Streamlit
for internal analytics while introducing
a custom public-facing application.

## Architectural Principle

The visualization layer should match the
current application requirements and project
delivery constraints.

Avoid unnecessary frontend and infrastructure
complexity during the initial MVP.

Reconsider the architecture when measured
performance, user experience or scalability
requirements justify additional components.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Deployment Guide](../DEPLOYMENT.md)
- [Operational Runbook](../RUNBOOK.md)
- [Historical Dashboard](../HISTORICAL_DASHBOARD.md)
- [ADR-006: Hourly Aggregations](006-hourly-aggregations.md)
- [ADR-007: Indexed PostgreSQL Table](007-indexed-postgresql-table.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)
- [ADR-009: Cloud Deployment](009-cloud-deployment.md)
- Streamlit documentation: https://docs.streamlit.io/
- Pydeck documentation: https://deckgl.readthedocs.io/
- Psycopg documentation: https://www.psycopg.org/psycopg3/docs/

---

Reference implementation: Git commit 37dbe3e

Documentation note: This ADR retrospectively records
the implemented Streamlit visualization architecture.

Formal ADR approval remains subject to team review.

Alternative comparisons and future recommendations
are retrospective engineering explanations.

No functional application changes are included
in this documentation update.
