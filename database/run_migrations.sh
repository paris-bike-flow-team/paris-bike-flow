
#!/usr/bin/env bash
set -euo pipefail

# ==========================================
# Paris Bike Flow
# Database Migration Runner
# Member 4: Database Migration & Constraints
# ==========================================

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MIGRATIONS_DIR="$PROJECT_ROOT/database/migrations"

cd "$PROJECT_ROOT"

echo "======================================"
echo " Paris Bike Flow - Database Migrations"
echo "======================================"

# 1. Check PostgreSQL connection.
echo "Checking PostgreSQL connection..."

docker compose exec -T postgres sh -c \
  'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  >/dev/null

echo "PostgreSQL is ready."

# 2. Ensure the migration tracking table exists.
echo "Checking migration tracking table..."

docker compose exec -T postgres sh -c \
  'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < "$MIGRATIONS_DIR/001_migration_tracking.sql" \
  >/dev/null

# 3. Process SQL migration files in order.
for migration in "$MIGRATIONS_DIR"/*.sql; do

    [ -f "$migration" ] || continue

    filename="$(basename "$migration")"
    version="${filename%%_*}"
    description="${filename#*_}"
    description="${description%.sql}"

    # Validate migration filename.
    if [[ ! "$filename" =~ ^[0-9]+_[a-zA-Z0-9_-]+\.sql$ ]]; then
        echo "ERROR: Invalid migration filename: $filename"
        exit 1
    fi

    echo ""
    echo "Checking migration: $filename"

    # 4. Check whether migration is already registered.
    applied="$(
        printf "SELECT EXISTS (
            SELECT 1
            FROM schema_migrations
            WHERE version = '%s'
        );\n" "$version" |
        docker compose exec -T postgres sh -c \
          'psql -X -A -t -v ON_ERROR_STOP=1 \
          -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
    )"

    # Skip migrations that have already been applied.
    if [[ "$applied" == "t" ]]; then
        echo "Skipping already applied migration: $filename"
        continue
    fi

    # Stop if PostgreSQL returned an unexpected result.
    if [[ "$applied" != "f" ]]; then
        echo "ERROR: Unexpected migration status: $applied"
        exit 1
    fi

    # 5. Apply new migration inside a transaction.
    echo "Applying migration: $filename"

    {
        printf 'BEGIN;\n'

        # Execute SQL migration.
        cat "$migration"
        printf '\n'

        # Register successfully applied migration.
        printf "INSERT INTO schema_migrations (version, description) "
        printf "VALUES ('%s', '%s');\n" "$version" "$description"

        # Commit migration and tracking record together.
        printf 'COMMIT;\n'

    } | docker compose exec -T postgres sh -c \
        'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'

    echo "Migration applied successfully: $filename"

done

echo ""
echo "======================================"
echo " All migrations processed successfully"
echo "======================================"
