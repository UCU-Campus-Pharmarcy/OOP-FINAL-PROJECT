from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from db import (
    DB_PATH,
    PharmacyError,
    connect,
    normalize_code,
    require_positive_integer,
    require_text,
)
from medicines import medicine_from_row


LEGACY_PATIENT_ID = "FICTIONAL-LEGACY"


@dataclass(frozen=True)
class Prescriber:
    code: str
    name: str


@dataclass(frozen=True)
class Prescription:
    id: int
    branch_id: int
    prescriber_code: str | None
    status: str
    patient_id: str = LEGACY_PATIENT_ID


@dataclass(frozen=True)
class PrescriptionLine:
    medicine_code: str
    quantity: int


def create_prescription(
    branch_id: int,
    prescriber_code: str | None,
    lines: Iterable[tuple[str, int]],
    *,
    db_path: str | Path = DB_PATH,
    patient_id: str = LEGACY_PATIENT_ID,
) -> int:
    """Save a pending prescription with a fictional patient ID and return its ID.

    Older callers that omit patient_id use FICTIONAL-LEGACY. New forms should
    supply the fictional identifier entered by the user.
    """
    branch_id = require_positive_integer(branch_id, "Branch ID")
    patient_id = require_text(patient_id, "Fictional patient identifier")
    if prescriber_code is not None:
        if not isinstance(prescriber_code, str):
            raise PharmacyError("Prescriber code must be text or left blank.")
        prescriber_code = prescriber_code.strip().upper() or None

    try:
        iterator = iter(lines)
    except TypeError as error:
        raise PharmacyError("Add one or more medicine and quantity lines.") from error

    quantities: dict[str, int] = {}
    for line in iterator:
        try:
            medicine_code, quantity = line
        except (TypeError, ValueError) as error:
            raise PharmacyError("Each prescription line needs a medicine code and quantity.") from error
        medicine_code = normalize_code(medicine_code)
        quantity = require_positive_integer(quantity, "Line quantity")
        total_quantity = quantities.get(medicine_code, 0) + quantity
        quantities[medicine_code] = require_positive_integer(
            total_quantity, f"Total quantity for {medicine_code}"
        )
    if not quantities:
        raise PharmacyError("Add at least one medicine to the prescription.")

    with closing(connect(db_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM branches WHERE id = ?", (branch_id,)).fetchone() is None:
            raise PharmacyError("Select an existing branch.")
        for medicine_code in quantities:
            medicine = connection.execute(
                "SELECT 1 FROM medicines WHERE code = ?", (medicine_code,)
            ).fetchone()
            if medicine is None:
                raise PharmacyError(f"Medicine {medicine_code} is not registered.")

        cursor = connection.execute(
            "INSERT INTO prescriptions (branch_id, prescriber_code, patient_id) VALUES (?, ?, ?)",
            (branch_id, prescriber_code, patient_id),
        )
        prescription_id = cursor.lastrowid
        connection.executemany(
            "INSERT INTO prescription_lines (prescription_id, medicine_code, quantity) VALUES (?, ?, ?)",
            ((prescription_id, code, quantity) for code, quantity in quantities.items()),
        )
    return prescription_id


def dispense_prescription(prescription_id: int, *, db_path: str | Path = DB_PATH) -> None:
    """Deduct all prescription quantities and mark it dispensed in one transaction."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection, connection:
        # Reserve SQLite's writer before checking status or changing stock.
        connection.execute("BEGIN IMMEDIATE")
        prescription = connection.execute(
            "SELECT branch_id, prescriber_code, status FROM prescriptions WHERE id = ?",
            (prescription_id,),
        ).fetchone()
        if prescription is None:
            raise PharmacyError(f"Prescription {prescription_id} does not exist.")
        if prescription["status"] != "Pending":
            raise PharmacyError(
                f"Prescription {prescription_id} is {prescription['status'].lower()} "
                "and cannot be dispensed."
            )

        lines = connection.execute(
            """
            SELECT m.code, m.name, m.unit_price_minor, m.reorder_level,
                   m.medicine_type, p.quantity
            FROM prescription_lines AS p
            JOIN medicines AS m ON m.code = p.medicine_code
            WHERE p.prescription_id = ?
            ORDER BY p.medicine_code
            """,
            (prescription_id,),
        ).fetchall()
        if not lines:
            raise PharmacyError(f"Prescription {prescription_id} has no medicine lines.")

        medicines = [medicine_from_row(line) for line in lines]
        if any(medicine.requires_authorized_prescriber() for medicine in medicines):
            approved_prescriber = connection.execute(
                "SELECT 1 FROM prescribers WHERE code = ?", (prescription["prescriber_code"],)
            ).fetchone()
            if approved_prescriber is None:
                raise PharmacyError(
                    "Controlled medicines require a prescriber on the simulated allow-list."
                )

        branch_id = prescription["branch_id"]
        for line in lines:
            code = line["code"]
            quantity = line["quantity"]
            result = connection.execute(
                """
                UPDATE stock SET quantity = quantity - ?
                WHERE branch_id = ? AND medicine_code = ? AND quantity >= ?
                """,
                (quantity, branch_id, code, quantity),
            )
            if result.rowcount == 0:
                stock = connection.execute(
                    "SELECT quantity FROM stock WHERE branch_id = ? AND medicine_code = ?",
                    (branch_id, code),
                ).fetchone()
                available = stock["quantity"] if stock else 0
                # This exception rolls back earlier lines through the connection context manager.
                raise PharmacyError(
                    f"Insufficient stock for {code} at this branch. "
                    f"Need {quantity}, available {available}."
                )

        connection.execute(
            "UPDATE prescriptions SET status = 'Dispensed' WHERE id = ?", (prescription_id,)
        )


def cancel_prescription(prescription_id: int, *, db_path: str | Path = DB_PATH) -> None:
    """Cancel a pending prescription in the same writer reservation as its check."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        prescription = connection.execute(
            "SELECT status FROM prescriptions WHERE id = ?", (prescription_id,)
        ).fetchone()
        if prescription is None:
            raise PharmacyError(f"Prescription {prescription_id} does not exist.")
        if prescription["status"] != "Pending":
            raise PharmacyError("Only pending prescriptions can be cancelled.")
        connection.execute(
            "UPDATE prescriptions SET status = 'Cancelled' WHERE id = ?", (prescription_id,)
        )


def list_prescription_lines(
    prescription_id: int, *, db_path: str | Path = DB_PATH
) -> list[PrescriptionLine]:
    """List the normalized medicine quantities stored in one prescription."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection:
        if connection.execute(
            "SELECT 1 FROM prescriptions WHERE id = ?", (prescription_id,)
        ).fetchone() is None:
            raise PharmacyError(f"Prescription {prescription_id} does not exist.")
        rows = connection.execute(
            """SELECT medicine_code, quantity FROM prescription_lines
               WHERE prescription_id = ? ORDER BY medicine_code""",
            (prescription_id,),
        ).fetchall()
    return [PrescriptionLine(row["medicine_code"], row["quantity"]) for row in rows]


def list_prescribers(*, db_path: str | Path = DB_PATH) -> list[Prescriber]:
    with closing(connect(db_path)) as connection:
        rows = connection.execute(
            "SELECT code, name FROM prescribers ORDER BY name COLLATE NOCASE, code"
        )
        return [Prescriber(code=row["code"], name=row["name"]) for row in rows]


def list_prescriptions(*, db_path: str | Path = DB_PATH) -> list[Prescription]:
    with closing(connect(db_path)) as connection:
        rows = connection.execute(
            """SELECT id, branch_id, prescriber_code, status, patient_id
               FROM prescriptions ORDER BY id DESC"""
        )
        return [
            Prescription(
                id=row["id"],
                branch_id=row["branch_id"],
                prescriber_code=row["prescriber_code"],
                status=row["status"],
                patient_id=row["patient_id"],
            )
            for row in rows
        ]
