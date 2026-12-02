"""Shared validation, SQLite setup, migration, and fictional sample data."""

import argparse
import re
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
        raise PharmacyError(f"{label} is required. Enter a value before continuing.")
    return value.strip()


def normalize_code(value: str, label: str = "Medicine code") -> str:
    """Use the same code representation in every service and lookup."""
    return require_text(value, label).upper()


def require_positive_integer(value: int, label: str) -> int:
    """Reject booleans, fractions, nonpositive quantities, and overflow."""
    if type(value) is not int or value < 1:
        raise PharmacyError(
            f"{label} must be a positive whole number. "
            "Enter a value of one or more."
        )
    if value > MAX_SQLITE_INTEGER:
        raise PharmacyError(f"{label} exceeds the supported limit. Enter a smaller value.")
    return value


def require_nonnegative_integer(value: int, label: str) -> int:
    """Validate counts such as a medicine's reorder level."""
    if type(value) is not int or value < 0:
        raise PharmacyError(
            f"{label} must be a nonnegative whole number. "
            "Enter zero or a larger whole number."
        )
    if value > MAX_SQLITE_INTEGER:
        raise PharmacyError(f"{label} exceeds the supported limit. Enter a smaller value.")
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
    connection.executemany(
        """INSERT INTO prescribers (code, name) VALUES (?, ?)
           ON CONFLICT (code) DO NOTHING""",
        [("DR001", "DR.CHEMO"),
         ("DR002", "DR.MUTAGAMBA"),
         ("DR003", "DR.KIRABO WAGAGAI")],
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


def _migrate_medicines(connection: sqlite3.Connection, schema: str) -> None:
    """Replace the earlier >= 0 price constraint without losing saved records.

    The initializer owns this transaction and temporarily disables foreign keys
    while replacing the parent table. Its final foreign-key check verifies that
    stock and prescription lines still reference the same medicine codes.
    """
    table_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'medicines'"
    ).fetchone()["sql"]
    if re.search(r"\bunit_price_minor\s*>\s*0\b", table_sql, flags=re.IGNORECASE):
        return

    invalid_count = connection.execute(
        """SELECT count(*) FROM medicines
           WHERE typeof(unit_price_minor) != 'integer' OR unit_price_minor <= 0"""
    ).fetchone()[0]
    if invalid_count:
        raise sqlite3.IntegrityError(
            f"Database upgrade stopped: {invalid_count} medicine record(s) have invalid unit prices. "
            "Review those prices and enter positive amounts before retrying setup. "
            "No records have been changed."
        )

    # Preserve explicit indexes and triggers as well as the project's six fields.
    dependent_sql = [row["sql"] for row in connection.execute(
        """SELECT sql FROM sqlite_master
           WHERE tbl_name = 'medicines' AND type IN ('index', 'trigger') AND sql IS NOT NULL"""
    )]
    table_start = schema.index("CREATE TABLE IF NOT EXISTS medicines")
    table_end = schema.index(";", table_start)
    replacement_schema = schema[table_start:table_end].replace(
        "IF NOT EXISTS medicines", "medicines_migrated", 1
    )
    connection.execute(replacement_schema)
    connection.execute(
        """INSERT INTO medicines_migrated
               (rowid, code, name, unit_price_minor, reorder_level, medicine_type)
           SELECT rowid, code, name, unit_price_minor, reorder_level, medicine_type
           FROM medicines"""
    )
    connection.execute("DROP TABLE medicines")
    connection.execute("ALTER TABLE medicines_migrated RENAME TO medicines")
    for statement in dependent_sql:
        connection.execute(statement)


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
                _migrate_medicines(connection, schema)
                _migrate_prescriptions(connection, schema)
                if seed:
                    _seed_database(connection)
                if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise sqlite3.IntegrityError(
                        "Some saved records reference missing items. "
                        "Review the project data, then retry setup."
                    )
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
        parser.exit(
            1,
            "Campus Pharmacy setup could not be completed. "
            f"Check the project files and try again.\n{error}\n",
        )
    print(f"Database ready at {args.db.resolve()}")


if __name__ == "__main__":
    main()
