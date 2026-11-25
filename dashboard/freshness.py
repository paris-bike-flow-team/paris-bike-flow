import pandas as pd

FRESH_THRESHOLD_SECONDS = 120
STALE_THRESHOLD_SECONDS = 300


def get_freshness_status(age_seconds: float) -> str:
    """Classify pipeline freshness based on collection age."""
    if pd.isna(age_seconds) or age_seconds < 0:
        return "Unknown"

    if age_seconds <= FRESH_THRESHOLD_SECONDS:
        return "Fresh"

    if age_seconds <= STALE_THRESHOLD_SECONDS:
        return "Delayed"

    return "Stale"


def calculate_freshness(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate pipeline freshness and source-reported age."""
    df = df.copy()

    now = pd.Timestamp.now(tz="UTC")

    df["snapshot_at"] = pd.to_datetime(df["snapshot_at"], utc=True)

    df["last_reported_at"] = pd.to_datetime(df["last_reported_at"], utc=True)

    df["pipeline_age_seconds"] = (now - df["snapshot_at"]).dt.total_seconds()

    df["pipeline_age_minutes"] = (df["pipeline_age_seconds"] / 60).round(2)

    df["source_age_minutes"] = ((now - df["last_reported_at"]).dt.total_seconds() / 60).round(2)

    df["freshness_status"] = df["pipeline_age_seconds"].apply(get_freshness_status)

    return df
