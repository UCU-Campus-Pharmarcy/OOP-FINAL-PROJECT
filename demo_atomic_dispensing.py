"""Demonstrate commit, rollback and status transitions on a temporary database.

Run: py demo_atomic_dispensing.py
The temporary database contains only the project's fictional seed data.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from db import PharmacyError, initialize_database
from prescriptions import (
    cancel_prescription,
    create_prescription,
    dispense_prescription,
    list_prescriptions,
)
from stock import list_branches, list_stock, receive_stock


def snapshot(database, branch_id, prescription_id):
    """Read persisted values using new service connections after each operation."""
    stock = {item.medicine_code: item.quantity
             for item in list_stock(branch_id, db_path=database)}
    record = next(item for item in list_prescriptions(db_path=database)
                  if item.id == prescription_id)
    print(f"  MED001: {stock['MED001']} | MED002: {stock['MED002']} | Status: {record.status}")
    return stock, record.status


def main():
    with TemporaryDirectory(prefix="campus-pharmacy-atomic-") as folder:
        database = Path(folder) / "demonstration.db"
        initialize_database(database, seed=True)
        branch_id = next(item.id for item in list_branches(db_path=database)
                         if item.name == "Cedar Campus")
        prescription_id = create_prescription(
            branch_id, "DR001", [("MED001", 2), ("MED002", 13)],
            patient_id="DEMO-ATOMIC-001", db_path=database,
        )
        print("CAMPUS PHARMACY: ATOMIC DISPENSING DEMONSTRATION")
        print("Using a temporary database with fictional seed data.\n")
        print("1. SAVED: Pending prescription requesting MED001 x2 and MED002 x13")
        before = snapshot(database, branch_id, prescription_id)

        print("\n2. ROLLBACK: the second line requests 13 units, but only 12 are available")
        try:
            dispense_prescription(prescription_id, db_path=database)
        except PharmacyError as error:
            print(f"  Message: {error}")
        else:
            raise AssertionError("The shortage should reject dispensing.")
        assert snapshot(database, branch_id, prescription_id) == before
        print("  Verified: both stock balances and Pending status are unchanged.")

        print("\n3. COMMIT: receive 1 additional unit of MED002, then retry")
        receive_stock(branch_id, "MED002", 1, db_path=database)
        dispense_prescription(prescription_id, db_path=database)
        committed = snapshot(database, branch_id, prescription_id)
        assert committed == ({"MED001": 22, "MED002": 0}, "Dispensed")
        print("  Verified: both deductions and the Dispensed status were saved together.")

        print("\n4. STATUS GUARD: attempt to dispense the same prescription again")
        try:
            dispense_prescription(prescription_id, db_path=database)
        except PharmacyError as error:
            print(f"  Message: {error}")
        else:
            raise AssertionError("A dispensed prescription must not be dispensed again.")
        assert snapshot(database, branch_id, prescription_id) == committed
        print("  Verified: the second attempt did not deduct any stock.")

        print("\n5. CANCELLATION: create another Pending prescription, then cancel it")
        cancelled_id = create_prescription(
            branch_id, None, [("MED001", 1)],
            patient_id="DEMO-CANCEL-001", db_path=database,
        )
        pending_stock, pending_status = snapshot(database, branch_id, cancelled_id)
        assert pending_status == "Pending"
        cancel_prescription(cancelled_id, db_path=database)
        assert snapshot(database, branch_id, cancelled_id) == (pending_stock, "Cancelled")
        print("  Verified: Pending -> Cancelled with no stock deduction.")
        print("\nDemonstration complete. All transaction and status checks passed.")


if __name__ == "__main__":
    main()
