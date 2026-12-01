"""Shared validation, SQLite setup, migration, and fictional sample data."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path


DB_PATH = Path(__file__).resolve().with_name("pharmacy.db")
MAX_SQLITE_INTEGER = 2**63 - 1
SCHEMA_PATH = Path(__file__).resolve().with_name("schema.sql")


class PharmacyError(ValueError):
    """An input or business rule failure that the app can show to the user."""


def require_text(value: str, label: str) -> str:
    """Return required, trimmed text or raise a user-facing validation error."""
    if not isinstance(value, str) or not value.strip():
        raise PharmacyError(f"{label} is required.")
    return value.strip()


def normalize_code(value: str, label: str = "Medicine code") -> str:
    """Use the same code representation in every service and lookup."""
    return require_text(value, label).upper()


def require_positive_integer(value: int, label: str) -> int:
    """Reject booleans, fractions, nonpositive quantities, and overflow."""
    if type(value) is not int or not 1 <= value <= MAX_SQLITE_INTEGER:
        raise PharmacyError(f"{label} must be a positive whole number within the database limit.")
    return value


def require_nonnegative_integer(value: int, label: str) -> int:
    """Validate counts such as a medicine's reorder level."""
    if type(value) is not int or not 0 <= value <= MAX_SQLITE_INTEGER:
        raise PharmacyError(f"{label} must be a nonnegative whole number within the database limit.")
    return value


def connect(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Open a connection with foreign-key checking enabled."""
    connection = sqlite3.connect(db_path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _seed_database(connection: sqlite3.Connection) -> None:
    connection.executemany(
        """
        INSERT INTO medicines (code, name, unit_price_minor, reorder_level, medicine_type)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (code) DO NOTHING
        """,
        [
            ("MED001", "Demo Relief", 1250, 5, "Ordinary"),
            ("MED002", "Demo Control", 2500, 3, "Controlled"),
        ],
    )
    connection.executemany(
        "INSERT INTO branches (name) VALUES (?) ON CONFLICT (name) DO NOTHING",
        [("Cedar Campus",), ("Lake Campus",)],
    )
    connection.execute(
        """INSERT INTO prescribers (code, name) VALUES (?, ?)
           ON CONFLICT (code) DO NOTHING""",
        ("DR001", "Dr. Example"),
    )
    connection.executemany(
        """
        INSERT INTO stock (branch_id, medicine_code, quantity)
        SELECT id, ?, ? FROM branches WHERE name = ?
        ON CONFLICT (branch_id, medicine_code) DO NOTHING
        """,
        [
            ("MED001", 24, "Cedar Campus"),
            ("MED002", 12, "Cedar Campus"),
            ("MED001", 3, "Lake Campus"),
            ("MED002", 8, "Lake Campus"),
        ],
    )


def _migrate_prescriptions(connection: sqlite3.Connection, schema: str) -> None:
    """Upgrade legacy headers while preserving their IDs, lines, and patient data."""
    columns = {row["name"]: row for row in connection.execute("PRAGMA table_info(prescriptions)")}
    foreign_keys = connection.execute("PRAGMA foreign_key_list(prescriptions)").fetchall()
    table_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'prescriptions'"
    ).fetchone()["sql"]
    has_prescriber_foreign_key = any(row["from"] == "prescriber_code" for row in foreign_keys)
    if (
        "patient_id" in columns
        and columns["patient_id"]["notnull"]
        and "'Cancelled'" in table_sql
        and not has_prescriber_foreign_key
        and not columns["prescriber_code"]["notnull"]
    ):
        return

    table_start = schema.index("CREATE TABLE IF NOT EXISTS prescriptions")
    table_end = schema.index(";", table_start)
    replacement_schema = schema[table_start:table_end].replace(
        "IF NOT EXISTS prescriptions", "prescriptions_migrated", 1
    )
    connection.execute(replacement_schema)
    patient_expression = "'FICTIONAL-LEGACY-' || id"
    if "patient_id" in columns:
        patient_expression = (
            "CASE WHEN patient_id IS NOT NULL AND length(trim(patient_id)) > 0 "
            "THEN patient_id ELSE 'FICTIONAL-LEGACY-' || id END"
        )
    connection.execute(
        f"""INSERT INTO prescriptions_migrated
                (id, branch_id, prescriber_code, status, patient_id)
            SELECT id, branch_id,
                   CASE WHEN prescriber_code IS NULL OR length(trim(prescriber_code)) = 0
                        THEN NULL ELSE prescriber_code END,
                   status, {patient_expression}
            FROM prescriptions"""
    )
    connection.execute("DROP TABLE prescriptions")
    connection.execute("ALTER TABLE prescriptions_migrated RENAME TO prescriptions")


def initialize_database(db_path: str | Path = DB_PATH, *, seed: bool = False) -> None:
    """Create or upgrade tables and optionally insert missing sample records."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with closing(connect(db_path)) as connection:
        # Replacing a referenced table requires disabling foreign keys before BEGIN.
        connection.execute("PRAGMA foreign_keys = OFF")
        try:
            with connection:
                connection.executescript("BEGIN IMMEDIATE;\n" + schema)
                _migrate_prescriptions(connection, schema)
                if seed:
                    _seed_database(connection)
                if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise sqlite3.IntegrityError("Database initialization found invalid foreign keys.")
        finally:
            connection.execute("PRAGMA foreign_keys = ON")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the Campus Pharmacy database.")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="SQLite database path")
    parser.add_argument("--seed", action="store_true", help="insert fictional sample data")
    args = parser.parse_args()
    try:
        initialize_database(args.db, seed=args.seed)
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Database initialization failed. {error}\n")
    print(f"Database ready at {args.db.resolve()}")


if __name__ == "__main__":
    main()
