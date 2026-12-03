from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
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


class PrescriberAuthorizationError(PharmacyError):
    """A controlled prescription lacks a currently approved prescriber code."""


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
            raise PharmacyError("Enter a valid prescriber code, or leave the field blank for ordinary medicines.")
        prescriber_code = prescriber_code.strip().upper() or None

    try:
        iterator = iter(lines)
    except TypeError as error:
        raise PharmacyError("Add at least one medicine and its required quantity before saving the prescription.") from error

    quantities: dict[str, int] = {}
    for line in iterator:
        try:
            medicine_code, quantity = line
        except (TypeError, ValueError) as error:
            raise PharmacyError("Each prescription line must contain a registered medicine code and a quantity.") from error
        medicine_code = normalize_code(medicine_code)
        quantity = require_positive_integer(quantity, "Line quantity")
        total_quantity = quantities.get(medicine_code, 0) + quantity
        quantities[medicine_code] = require_positive_integer(
            total_quantity, f"Total quantity for {medicine_code}"
        )
    if not quantities:
        raise PharmacyError("Add at least one medicine to the prescription before saving.")

    with closing(connect(db_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM branches WHERE id = ?", (branch_id,)).fetchone() is None:
            raise PharmacyError("The selected branch is no longer available. Refresh the branch list and select an existing branch.")
        for medicine_code in quantities:
            medicine = connection.execute(
                "SELECT 1 FROM medicines WHERE code = ?", (medicine_code,)
            ).fetchone()
            if medicine is None:
                raise PharmacyError(f"Medicine {medicine_code} is not registered. Refresh the catalogue and select a registered medicine.")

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


def dispense_prescription(
    prescription_id: int, *, prescriber_code: str | None = None,
    db_path: str | Path = DB_PATH,
) -> None:
    """Commit all stock deductions and Pending -> Dispensed together, or roll back.

    This function owns the transaction. The GUI reports success only after it
    returns, so no medicine line is committed separately from the final status.
    """
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection:
        try:
            # 1. Reserve SQLite's writer before reading status or stock. Another
            #    writer must wait, then recheck the status in its own transaction.
            connection.execute("BEGIN IMMEDIATE")
            prescription = connection.execute(
                "SELECT branch_id, prescriber_code, status FROM prescriptions WHERE id = ?",
                (prescription_id,),
            ).fetchone()
            if prescription is None:
                raise PharmacyError(
                    f"Prescription {prescription_id} does not exist. Refresh the prescription list and select an existing record."
                )
            if prescription["status"] != "Pending":
                raise PharmacyError(
                    f"Prescription {prescription_id} is already {prescription['status'].lower()} "
                    "and cannot be dispensed. Only pending prescriptions can be dispensed."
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
                raise PharmacyError(
                    f"Prescription {prescription_id} has no medicine lines. Review the prescription before dispensing."
                )

            # 2. Validate the controlled-medicine policy before deducting stock.
            medicines = [medicine_from_row(line) for line in lines]
            needs_approval = any(medicine.requires_authorized_prescriber() for medicine in medicines)
            if needs_approval:
                if prescriber_code is not None:
                    if not isinstance(prescriber_code, str):
                        raise PrescriberAuthorizationError(
                            "Enter an approved prescriber code to dispense controlled medicines. "
                            "No stock or prescription status was changed."
                        )
                    approved_code = prescriber_code.strip().upper()
                else:
                    approved_code = prescription["prescriber_code"]
                approved_prescriber = connection.execute(
                    "SELECT 1 FROM prescribers WHERE code = ?", (approved_code,)
                ).fetchone()
                if approved_prescriber is None:
                    raise PrescriberAuthorizationError(
                        "An authorised prescriber is required for controlled medicines. "
                        "The entered code was not recognised on the approved list. "
                        "Check the code and try again. No stock or prescription status was changed."
                    )

            # 3. Deduct each line on THIS connection. The quantity condition
            #    prevents negative stock. These updates are not committed yet.
            branch_id = prescription["branch_id"]
            for line in lines:
                code, quantity = line["code"], line["quantity"]
                result = connection.execute(
                    """UPDATE stock SET quantity = quantity - ?
                       WHERE branch_id = ? AND medicine_code = ? AND quantity >= ?""",
                    (quantity, branch_id, code, quantity),
                )
                if result.rowcount == 0:
                    stock = connection.execute(
                        "SELECT quantity FROM stock WHERE branch_id = ? AND medicine_code = ?",
                        (branch_id, code),
                    ).fetchone()
                    available = stock["quantity"] if stock else 0
                    raise PharmacyError(
                        f"Insufficient stock for {code} at the selected branch. "
                        f"Requested: {quantity}; available: {available}. "
                        "No dispensing changes were saved. Receive additional stock or review the prescription."
                    )

            # 4. Save the status on the SAME connection, within the same transaction.
            if needs_approval:
                result = connection.execute(
                    """UPDATE prescriptions SET status = 'Dispensed', prescriber_code = ?
                       WHERE id = ? AND status = 'Pending'""",
                    (approved_code, prescription_id),
                )
            else:
                result = connection.execute(
                    "UPDATE prescriptions SET status = 'Dispensed' WHERE id = ? AND status = 'Pending'",
                    (prescription_id,),
                )
            if result.rowcount != 1:
                raise PharmacyError(
                    f"Prescription {prescription_id} could not be marked as dispensed. "
                    "No dispensing changes were saved. Refresh the prescription list and try again."
                )
            # 5. COMMIT only after every line and the final status update succeed.
            #    Keep commit inside try so a commit failure also reaches rollback.
            connection.commit()
        except BaseException:
            # 6. ROLLBACK every tentative update, then let the GUI report the error.
            #    Re-raising also preserves interruptions rather than swallowing them.
            connection.rollback()
            raise


def cancel_prescription(prescription_id: int, *, db_path: str | Path = DB_PATH) -> None:
    """Commit Pending -> Cancelled without deducting any stock."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection:
        try:
            connection.execute("BEGIN IMMEDIATE")
            prescription = connection.execute(
                "SELECT status FROM prescriptions WHERE id = ?", (prescription_id,),
            ).fetchone()
            if prescription is None:
                raise PharmacyError(
                    f"Prescription {prescription_id} does not exist. Refresh the prescription list and select an existing record."
                )
            if prescription["status"] != "Pending":
                raise PharmacyError(
                    f"Only pending prescriptions can be cancelled. Prescription {prescription_id} "
                    f"is already {prescription['status'].lower()}."
                )
            result = connection.execute(
                "UPDATE prescriptions SET status = 'Cancelled' WHERE id = ? AND status = 'Pending'",
                (prescription_id,),
            )
            if result.rowcount != 1:
                raise PharmacyError("The prescription could not be cancelled. Refresh the prescription list and try again.")
            connection.commit()
        except BaseException:
            connection.rollback()
            raise


def list_prescription_lines(
    prescription_id: int, *, db_path: str | Path = DB_PATH
) -> list[PrescriptionLine]:
    """List the normalized medicine quantities stored in one prescription."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection:
        if connection.execute(
            "SELECT 1 FROM prescriptions WHERE id = ?", (prescription_id,)
        ).fetchone() is None:
            raise PharmacyError(f"Prescription {prescription_id} does not exist. Refresh the prescription list and select an existing record.")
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


def prescription_total(prescription_id: int, *, db_path: str | Path = DB_PATH) -> Decimal:
    """Read-only display helper: sum of unit price x quantity for every line."""
    prescription_id = require_positive_integer(prescription_id, "Prescription ID")
    with closing(connect(db_path)) as connection:
        if connection.execute(
            "SELECT 1 FROM prescriptions WHERE id = ?", (prescription_id,)
        ).fetchone() is None:
            raise PharmacyError(f"Prescription {prescription_id} does not exist.")
        rows = connection.execute(
            """SELECT m.unit_price_minor, l.quantity
               FROM prescription_lines AS l
               JOIN medicines AS m ON m.code = l.medicine_code
               WHERE l.prescription_id = ?""",
            (prescription_id,),
        ).fetchall()
    total_minor = sum(row["unit_price_minor"] * row["quantity"] for row in rows)
    return Decimal(total_minor).scaleb(-2)
