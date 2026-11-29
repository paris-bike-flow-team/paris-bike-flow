"""Calculate and classify data freshness for the live dashboard.

Pipeline age measures time since snapshot collection.
Source-reported age measures time since the station's reported update.

Freshness classification uses pipeline age rather than source age.
All timestamp calculations use UTC (Coordinated Universal Time).

Related architecture decisions:
    ADR-001: Separate streaming and batch ingestion.
    ADR-002: RabbitMQ delivery semantics.
    ADR-010: Streamlit visualization.
"""

import pandas as pd

# Freshness thresholds in seconds.
FRESH_THRESHOLD_SECONDS = 120
STALE_THRESHOLD_SECONDS = 300


def get_freshness_status(age_seconds: float) -> str:
    """Classify pipeline freshness based on collection age.

    Args:
        age_seconds: Elapsed seconds since snapshot collection.

    Returns:
        Unknown: Missing or negative age.
        Fresh: Between 0 and 120 seconds, inclusive.
        Delayed: More than 120 and up to 300 seconds.
        Stale: More than 300 seconds.
    """
    if pd.isna(age_seconds) or age_seconds < 0:
        return "Unknown"

    if age_seconds <= FRESH_THRESHOLD_SECONDS:
        return "Fresh"

    if age_seconds <= STALE_THRESHOLD_SECONDS:
        return "Delayed"

    return "Stale"


def calculate_freshness(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate pipeline freshness and source-reported age.

    Args:
        df: Station observations containing snapshot_at and
            last_reported_at timestamp columns.

    Returns:
        A DataFrame copy containing pipeline age, source age
        and freshness classification.

    Classification uses unrounded age in seconds.
    Minute-based values are rounded for display.
    """
    df = df.copy()

    now = pd.Timestamp.now(tz="UTC")

    df["snapshot_at"] = pd.to_datetime(df["snapshot_at"], utc=True)

    df["last_reported_at"] = pd.to_datetime(df["last_reported_at"], utc=True)

    df["pipeline_age_seconds"] = (now - df["snapshot_at"]).dt.total_seconds()

    df["pipeline_age_minutes"] = (df["pipeline_age_seconds"] / 60).round(2)

    df["source_age_minutes"] = ((now - df["last_reported_at"]).dt.total_seconds() / 60).round(2)

    df["freshness_status"] = df["pipeline_age_seconds"].apply(get_freshness_status)

    return df
