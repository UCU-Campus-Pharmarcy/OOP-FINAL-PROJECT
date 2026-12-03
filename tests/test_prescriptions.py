"""Prescription behavior checked through public services and a temporary DB."""

from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import sqlite3
import unittest

from db import MAX_SQLITE_INTEGER, PharmacyError, connect, initialize_database
from prescriptions import (
    cancel_prescription,
    create_prescription,
    dispense_prescription,
    list_prescribers,
    list_prescription_lines,
    list_prescriptions,
    prescription_total,
)
from stock import list_branches, list_stock, receive_stock


class PrescriptionTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "prescriptions.db"
        initialize_database(self.path, seed=True)
        branches = {branch.name: branch.id for branch in list_branches(db_path=self.path)}
        self.cedar = branches["Cedar Campus"]
        self.lake = branches["Lake Campus"]

    def create(self, lines, prescriber_code=None):
        return create_prescription(
            self.cedar, prescriber_code, lines,
            patient_id="PAT-TEST-001", db_path=self.path,
        )

    def quantities(self, branch):
        return {item.medicine_code: item.quantity for item in list_stock(branch, db_path=self.path)}

    def status(self, prescription_id):
        return next(
            record.status for record in list_prescriptions(db_path=self.path)
            if record.id == prescription_id
        )

    def test_multi_line_dispense_changes_selected_branch_and_status(self):
        prescription_id = self.create([("MED001", 2), ("MED002", 3)], " dr001 ")
        dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), {"MED001": 22, "MED002": 9})
        self.assertEqual(self.quantities(self.lake), {"MED001": 3, "MED002": 8})
        self.assertEqual(self.status(prescription_id), "Dispensed")
        record = list_prescriptions(db_path=self.path)[0]
        self.assertEqual((record.patient_id, record.prescriber_code), ("PAT-TEST-001", "DR001"))

    def test_prescription_total_is_price_times_quantity_summed(self):
        prescription_id = self.create([("MED001", 2), ("MED002", 3)])
        self.assertEqual(str(prescription_total(prescription_id, db_path=self.path)), "100.00")
        with self.assertRaises(PharmacyError):
            prescription_total(999, db_path=self.path)

    def test_seeded_allow_list_is_checked_and_saved_at_dispense(self):
        self.assertEqual({item.code for item in list_prescribers(db_path=self.path)},
                         {"DR001", "DR002", "DR003"})
        prescription_id = self.create([("MED002", 1)])
        with self.assertRaisesRegex(PharmacyError, "authorised prescriber"):
            dispense_prescription(prescription_id, prescriber_code="NOT-APPROVED", db_path=self.path)
        self.assertEqual(self.status(prescription_id), "Pending")
        self.assertIsNone(list_prescriptions(db_path=self.path)[0].prescriber_code)
        self.assertEqual(self.quantities(self.cedar)["MED002"], 12)
        dispense_prescription(prescription_id, prescriber_code="dr003", db_path=self.path)
        record = next(item for item in list_prescriptions(db_path=self.path)
                      if item.id == prescription_id)
        self.assertEqual((record.status, record.prescriber_code),
                         ("Dispensed", "DR003"))
        self.assertEqual(self.quantities(self.cedar)["MED002"], 11)

    def test_second_line_failure_rolls_back_and_retry_can_succeed(self):
        prescription_id = self.create([("MED001", 2), ("MED002", 13)], "DR001")
        with self.assertRaisesRegex(PharmacyError, "Insufficient stock for MED002"):
            dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), {"MED001": 24, "MED002": 12})
        self.assertEqual(self.quantities(self.lake), {"MED001": 3, "MED002": 8})
        self.assertEqual(self.status(prescription_id), "Pending")
        receive_stock(self.cedar, "MED002", 1, db_path=self.path)
        dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), {"MED001": 22, "MED002": 0})
        self.assertEqual(self.status(prescription_id), "Dispensed")

    def test_status_update_failure_rolls_back_stock_and_allows_retry(self):
        prescription_id = self.create([("MED001", 2), ("MED002", 3)], "DR001")
        before_cedar = self.quantities(self.cedar)
        before_lake = self.quantities(self.lake)
        with closing(connect(self.path)) as connection, connection:
            # Observe the uncommitted deductions before failing the status write.
            connection.execute(
                f"""CREATE TRIGGER fail_dispense_status
                    BEFORE UPDATE OF status ON prescriptions
                    WHEN NEW.status = 'Dispensed'
                    BEGIN
                        SELECT RAISE(ABORT, 'Stock deductions were not applied before status update')
                        WHERE (SELECT quantity FROM stock
                               WHERE branch_id = {self.cedar} AND medicine_code = 'MED001') IS NOT 22
                           OR (SELECT quantity FROM stock
                               WHERE branch_id = {self.cedar} AND medicine_code = 'MED002') IS NOT 9;
                        SELECT RAISE(ABORT, 'Simulated status update failure');
                    END"""
            )

        with self.assertRaisesRegex(sqlite3.IntegrityError, "Simulated status update failure"):
            dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), before_cedar)
        self.assertEqual(self.quantities(self.lake), before_lake)
        self.assertEqual(self.status(prescription_id), "Pending")

        with closing(connect(self.path)) as connection, connection:
            connection.execute("DROP TRIGGER fail_dispense_status")
        dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), {"MED001": 22, "MED002": 9})
        self.assertEqual(self.quantities(self.lake), before_lake)
        self.assertEqual(self.status(prescription_id), "Dispensed")

    def test_duplicate_codes_are_aggregated_before_saving(self):
        prescription_id = self.create([("MED001", 2), (" med001 ", 3)])
        lines = list_prescription_lines(prescription_id, db_path=self.path)
        self.assertEqual([(line.medicine_code, line.quantity) for line in lines], [("MED001", 5)])
        dispense_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar)["MED001"], 19)

    def test_cancelled_prescription_rejects_dispense_and_repeat_cancellation(self):
        prescription_id = self.create([("MED001", 2)])
        before = self.quantities(self.cedar)
        cancel_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.status(prescription_id), "Cancelled")
        with self.assertRaisesRegex(PharmacyError, "cancelled"):
            dispense_prescription(prescription_id, db_path=self.path)
        with self.assertRaisesRegex(PharmacyError, "pending"):
            cancel_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.quantities(self.cedar), before)

    def test_dispensed_prescription_rejects_cancellation(self):
        prescription_id = self.create([("MED001", 2)])
        dispense_prescription(prescription_id, db_path=self.path)
        with self.assertRaisesRegex(PharmacyError, "pending"):
            cancel_prescription(prescription_id, db_path=self.path)
        self.assertEqual(self.status(prescription_id), "Dispensed")
        self.assertEqual(self.quantities(self.cedar)["MED001"], 22)

    def test_concurrent_dispense_reduces_stock_only_once(self):
        prescription_id = self.create([("MED001", 2)])
        barrier = Barrier(2)

        def attempt_dispense():
            barrier.wait(timeout=10)
            try:
                dispense_prescription(prescription_id, db_path=self.path)
            except PharmacyError:
                return "rejected"
            return "dispensed"

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(attempt_dispense) for _ in range(2)]
            results = [future.result(timeout=15) for future in futures]

        self.assertCountEqual(results, ["dispensed", "rejected"])
        self.assertEqual(self.quantities(self.cedar)["MED001"], 22)
        self.assertEqual(self.status(prescription_id), "Dispensed")

    def test_invalid_lines_create_no_prescription(self):
        for lines in (None, [], [("MED001",)], [("MED001", 1, 2)],
                      [("MED001", True)], [("MED001", MAX_SQLITE_INTEGER + 1)]):
            with self.subTest(lines=lines), self.assertRaises(PharmacyError):
                self.create(lines)
        self.assertEqual(list_prescriptions(db_path=self.path), [])
