from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from db import PharmacyError, initialize_database
from low_stock import list_low_stock
from medicines import register_medicine
from prescriptions import create_prescription, dispense_prescription
from stock import create_branch, receive_stock


class LowStockTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "report.db"
        initialize_database(self.path)
        self.north = create_branch("Report North", db_path=self.path)
        self.south = create_branch("Report South", db_path=self.path)
        register_medicine("A", "Fictional A", "1.00", 3, "Ordinary", db_path=self.path)
        register_medicine("B", "Fictional B", "2.00", 0, "Ordinary", db_path=self.path)

    def test_threshold_is_inclusive_and_one_above_is_excluded(self):
        receive_stock(self.north.id, "A", 3, db_path=self.path)
        receive_stock(self.south.id, "A", 4, db_path=self.path)
        items = list_low_stock(self.north.id, db_path=self.path)
        self.assertEqual([(item.medicine_code, item.quantity, item.reorder_level) for item in items],
                         [("A", 3, 3)])
        self.assertEqual(list_low_stock(self.south.id, db_path=self.path), [])

    def test_zero_after_dispensing_is_reported_at_zero_reorder_level(self):
        receive_stock(self.north.id, "B", 1, db_path=self.path)
        prescription_id = create_prescription(
            self.north.id, None, [("B", 1)], db_path=self.path,
            patient_id="PAT-REPORT-001",
        )
        dispense_prescription(prescription_id, db_path=self.path)
        items = list_low_stock(self.north.id, db_path=self.path)
        self.assertEqual([(item.medicine_code, item.quantity) for item in items], [("B", 0)])

    def test_untracked_items_and_other_branch_rows_are_excluded(self):
        receive_stock(self.south.id, "A", 1, db_path=self.path)
        self.assertEqual(list_low_stock(self.north.id, db_path=self.path), [])
        self.assertEqual(len(list_low_stock(self.south.id, db_path=self.path)), 1)

    def test_missing_and_invalid_branch_are_domain_errors(self):
        for branch_id in (0, -1, True, 1.5, "1", 9999):
            with self.subTest(branch_id=branch_id), self.assertRaises(PharmacyError):
                list_low_stock(branch_id, db_path=self.path)


if __name__ == "__main__":
    unittest.main()
