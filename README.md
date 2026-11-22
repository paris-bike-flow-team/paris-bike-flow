# 🚲 Paris Bike Flow

**Near-real-time and historical Vélib' bike availability analytics**

Paris Bike Flow is a Data Engineering project that analyzes bike-sharing availability across Paris using live station data and historical observations.

Our goal is to help users explore bike and parking-space availability, understand historical usage patterns, and identify trends through an interactive dashboard.

## 🎯 Project Goals

- Display near-real-time bike and parking-space availability.
- Explore historical station availability trends.
- Compare stations and identify usage patterns.
- Present the results in an interactive dashboard.

## 📊 Data Sources

We use two data sources:

1. **Vélib' Métropole API (Application Programming Interface)** — Provides live station information and availability.
2. **Historical Vélib' Parquet dataset** — Provides historical station observations for trend analysis.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Data ingestion and processing |
| RabbitMQ | Message broker for streaming data |
| PostgreSQL | Central database for live and historical data |
| Polars | Efficient historical data processing |
| Streamlit | Interactive dashboard |
| Docker Compose | Run project services together |

## 🏗️ Project Structure

```text
paris-bike-flow/
├── streaming/       # Live data ingestion
├── historical/      # Historical data processing
├── database/        # PostgreSQL schema and queries
├── dashboard/       # Streamlit application
├── tests/           # Automated tests
├── docs/            # Architecture and documentation
├── README.md
└── .gitignore
```

## 👥 Team Collaboration

This project is developed by four Data Engineering bootcamp students.

We plan to work in two pairs, with shared responsibility for integration, testing, documentation, and the dashboard.

Changes will be developed on feature branches and reviewed through Pull Requests (PRs) before merging into `main`.

## 📌 Project Status

**Planning and initial repository setup.**

The detailed architecture, implementation responsibilities, and final feature scope will be confirmed by the team before development begins.