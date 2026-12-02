"""Real-widget workflow checks using a separate SQLite file for every test."""

import importlib
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    import tkinter as tk
except ImportError:
    tk = None

from db import connect
from medicines import list_medicines, register_medicine
from prescriptions import (
    create_prescription,
    dispense_prescription,
    list_prescription_lines,
    list_prescriptions,
)
from stock import create_branch, list_branches, receive_stock


class PharmacyGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if tk is None:
            raise unittest.SkipTest("Tkinter is unavailable.")
        # Guard the import so a startup regression cannot open the default DB.
        with patch("sqlite3.connect", side_effect=AssertionError("Database opened during import")):
            with patch.object(tk, "Tk", side_effect=AssertionError("Window opened during import")):
                cls.gui = importlib.import_module("gui")
        try:
            probe = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest(f"Tkinter display is unavailable. {error}") from error
        probe.destroy()

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.db_path = Path(directory) / "gui-test.db"
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.showerror = self.enterContext(patch.object(self.gui.messagebox, "showerror"))
        self.enterContext(patch.object(self.gui.messagebox, "showinfo"))
        self.askyesno = self.enterContext(
            patch.object(self.gui.messagebox, "askyesno", return_value=True)
        )
        self.askstring = self.enterContext(
            patch.object(self.gui.simpledialog, "askstring", return_value="DR001")
        )
        self.app = self.gui.PharmacyApp(self.root, db_path=self.db_path)
        self.root.update_idletasks()

    @staticmethod
    def fill(entry, value):
        entry.delete(0, tk.END)
        entry.insert(0, value)

    def make_inventory(self, *, stocked=True):
        zulu = create_branch("Zulu Clinic", db_path=self.db_path)
        alpha = create_branch("Alpha Clinic", db_path=self.db_path)
        register_medicine("MED-A", "Fictional Relief", "12.50", 3, "Ordinary", db_path=self.db_path)
        register_medicine("MED-B", "Fictional Control", "25.00", 2, "Controlled", db_path=self.db_path)
        if stocked:
            for branch_id in (zulu.id, alpha.id):
                receive_stock(branch_id, "MED-A", 9, db_path=self.db_path)
                receive_stock(branch_id, "MED-B", 5, db_path=self.db_path)
        with closing(connect(self.db_path)) as connection, connection:
            connection.executemany(
                "INSERT INTO prescribers (code, name) VALUES (?, ?)",
                [("DR001", "DR.CHEMO"),
                 ("DR002", "DR.MUTAGAMBA"),
                 ("DR003", "DR.KIRABO WAGAGAI")],
            )
        self.app.refresh_all()
        return alpha, zulu

    def add_line(self, medicine_code, quantity):
        self.app.prescription_medicine_combo.set(medicine_code)
        self.fill(self.app.prescription_quantity_entry, str(quantity))
        self.app.handle_add_line()

    def stock_rows(self):
        with closing(connect(self.db_path)) as connection:
            return [tuple(row) for row in connection.execute(
                "SELECT branch_id, medicine_code, quantity FROM stock ORDER BY branch_id, medicine_code"
            )]

    def select_prescription(self, prescription_id):
        self.app.show_page("dispense")
        self.app.dispense_tree.selection_set(str(prescription_id))
        self.root.update()

    def test_import_does_not_open_a_window_or_database(self):
        with patch("sqlite3.connect", side_effect=AssertionError("Database opened during import")):
            with patch.object(tk, "Tk", side_effect=AssertionError("Window opened during import")):
                importlib.reload(self.gui)

    def test_empty_screens_and_stale_choices_are_safe(self):
        for page in ("medicines", "branches", "stock", "prescription", "dispense", "reports"):
            with self.subTest(page=page):
                self.app.show_page(page)
                self.root.update_idletasks()
        self.assertEqual(self.app.branch_ids, {})
        self.assertEqual(tuple(self.app.stock_branch_combo["values"]), ())
        self.assertEqual(tuple(self.app.stock_medicine_combo["values"]), ())
        self.assertEqual(self.app.dispense_tree.get_children(), ())
        self.assertEqual(self.app.low_stock_tab.report.get_children(), ())

        self.app.stock_branch_combo.set("Removed branch")
        self.app.stock_medicine_combo.set("REMOVED")
        self.app.refresh_stock_choices()
        self.assertEqual(self.app.stock_branch_combo.get(), "")
        self.assertEqual(self.app.stock_medicine_combo.get(), "")
        self.fill(self.app.stock_quantity_entry, "1")
        self.app.handle_receive_stock()
        self.showerror.assert_called_once()
        self.assertEqual(self.stock_rows(), [])

    def test_controlled_prompt_uses_seeded_allow_list(self):
        alpha, _ = self.make_inventory()
        self.app.show_page("prescription")
        self.fill(self.app.prescription_patient_entry, "TEST-ISSUED")
        self.app.prescription_branch_combo.set(alpha.name)
        self.add_line("MED-B", 1)
        self.app.handle_save_prescription()
        prescription_id = list_prescriptions(db_path=self.db_path)[0].id
        self.select_prescription(prescription_id)
        self.askstring.return_value = None
        before = self.stock_rows()
        self.app.handle_dispense()
        self.assertEqual(self.stock_rows(), before)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Pending")
        self.askstring.return_value = "BAD-CODE"
        self.app.handle_dispense()
        self.assertIn("Prescriber authorisation failed", self.showerror.call_args.args[0])
        self.assertIn("not recognised", self.showerror.call_args.args[1])
        self.assertEqual(self.stock_rows(), before)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Pending")
        self.askstring.return_value = "DR002"
        self.app.handle_dispense()
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].prescriber_code, "DR002")
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Dispensed")
        prompt_count = self.askstring.call_count
        ordinary = create_prescription(alpha.id, None, [("MED-A", 1)],
                                       patient_id="TEST-ORDINARY", db_path=self.db_path)
        self.app.refresh_all()
        self.select_prescription(ordinary)
        self.app.handle_dispense()
        self.assertEqual(self.askstring.call_count, prompt_count)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Dispensed")

    def test_registration_and_receipts_use_actual_branch_ids(self):
        self.fill(self.app.medicine_code_entry, " med-a ")
        self.fill(self.app.medicine_name_entry, "Fictional Relief")
        self.fill(self.app.unit_price_entry, "12.50")
        self.fill(self.app.reorder_level_entry, "3")
        self.app.medicine_type.set("Ordinary")
        self.app.handle_register()
        self.assertEqual([(item.code, item.unit_price_minor)
                          for item in list_medicines(db_path=self.db_path)], [("MED-A", 1250)])

        for name in ("Zulu Clinic", "Alpha Clinic"):
            self.fill(self.app.branch_name_entry, name)
            self.app.handle_create_branch()
        branches = list_branches(db_path=self.db_path)
        self.assertEqual([(item.id, item.name) for item in branches],
                         [(2, "Alpha Clinic"), (1, "Zulu Clinic")])
        self.app.show_page("stock")
        self.assertEqual(self.app.branch_ids["Alpha Clinic"], 2)
        self.app.stock_branch_combo.set("Alpha Clinic")
        self.app.stock_medicine_combo.set("MED-A")
        for quantity in ("5", "3"):
            self.fill(self.app.stock_quantity_entry, quantity)
            self.app.handle_receive_stock()
        self.showerror.assert_not_called()
        self.assertEqual(self.stock_rows(), [(2, "MED-A", 8)])
        self.assertEqual(len(self.app.medicine_tree.get_children()), 1)
        self.assertEqual(len(self.app.branch_tree.get_children()), 2)

    def test_remove_line_and_failed_save_preserve_the_remaining_draft(self):
        self.make_inventory(stocked=False)
        self.app.show_page("prescription")
        self.app.prescription_branch_combo.set("Alpha Clinic")
        self.add_line("MED-A", 2)
        self.add_line("MED-B", 1)
        self.app.prescription_lines_list.selection_set("1")
        self.app.handle_remove_line()
        self.assertEqual(self.app.draft_lines, [("MED-A", 2)])
        self.assertEqual(len(self.app.prescription_lines_list.get_children()), 1)

        self.fill(self.app.prescription_patient_entry, "")
        self.app.handle_save_prescription()
        self.showerror.assert_called_once()
        self.assertEqual(self.app.draft_lines, [("MED-A", 2)])
        self.assertEqual(list_prescriptions(db_path=self.db_path), [])

        # Simulate a catalogue change after a line was added to the draft.
        with closing(connect(self.db_path)) as connection, connection:
            connection.execute("DELETE FROM medicines WHERE code = ?", ("MED-A",))
        self.fill(self.app.prescription_patient_entry, "TEST-FAILED")
        self.showerror.reset_mock()
        self.app.handle_save_prescription()
        self.showerror.assert_called_once()
        self.assertEqual(self.app.draft_lines, [("MED-A", 2)])
        self.assertEqual(len(self.app.prescription_lines_list.get_children()), 1)
        self.assertEqual(list_prescriptions(db_path=self.db_path), [])

    def test_two_line_save_and_dispense_refresh_the_saved_record(self):
        alpha, zulu = self.make_inventory()
        self.app.show_page("prescription")
        self.fill(self.app.prescription_patient_entry, " TEST-GUI-001 ")
        self.app.prescription_branch_combo.set(alpha.name)
        self.add_line("MED-A", 2)
        self.add_line("MED-B", 1)
        self.app.handle_save_prescription()
        self.showerror.assert_not_called()
        self.assertEqual(self.app.draft_lines, [])
        self.assertEqual(self.app.prescription_lines_list.get_children(), ())
        record = list_prescriptions(db_path=self.db_path)[0]
        self.assertEqual((record.patient_id, record.branch_id, record.prescriber_code, record.status),
                         ("TEST-GUI-001", alpha.id, None, "Pending"))
        self.assertEqual(
            [(line.medicine_code, line.quantity)
             for line in list_prescription_lines(record.id, db_path=self.db_path)],
            [("MED-A", 2), ("MED-B", 1)],
        )

        self.select_prescription(record.id)
        self.app.handle_dispense()
        self.askstring.assert_called_once()
        self.assertEqual(self.app.dispense_tree.set(str(record.id), "status"), "Dispensed")
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].prescriber_code, "DR001")
        expected = [(zulu.id, "MED-A", 9), (zulu.id, "MED-B", 5),
                    (alpha.id, "MED-A", 7), (alpha.id, "MED-B", 4)]
        self.assertEqual(self.stock_rows(), expected)
        self.select_prescription(record.id)
        self.app.handle_dispense()
        self.showerror.assert_called_once()
        self.assertEqual(self.stock_rows(), expected)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Dispensed")

    def test_dispense_failures_keep_all_stock_and_pending_status(self):
        alpha, _zulu = self.make_inventory()
        unauthorized = create_prescription(
            alpha.id, "UNKNOWN", [("MED-A", 2), ("MED-B", 1)],
            db_path=self.db_path, patient_id="TEST-UNAUTHORIZED",
        )
        insufficient = create_prescription(
            alpha.id, "DR001", [("MED-A", 2), ("MED-B", 6)],
            db_path=self.db_path, patient_id="TEST-INSUFFICIENT",
        )
        before = self.stock_rows()
        for prescription_id in (unauthorized, insufficient):
            with self.subTest(prescription_id=prescription_id):
                self.askstring.return_value = "UNKNOWN" if prescription_id == unauthorized else "DR001"
                self.showerror.reset_mock()
                self.select_prescription(prescription_id)
                self.app.handle_dispense()
                self.showerror.assert_called_once()
                self.assertEqual(self.stock_rows(), before)
                self.assertEqual(self.app.dispense_tree.set(str(prescription_id), "status"), "Pending")
        self.assertEqual([record.status for record in list_prescriptions(db_path=self.db_path)],
                         ["Pending", "Pending"])

    def test_confirmed_cancellation_changes_pending_status_without_stock_changes(self):
        alpha, _zulu = self.make_inventory()
        prescription_id = create_prescription(
            alpha.id, None, [("MED-A", 2)],
            db_path=self.db_path, patient_id="TEST-CANCEL",
        )
        before = self.stock_rows()
        self.select_prescription(prescription_id)
        self.assertTrue(self.app.cancel_button.instate(["!disabled"]))
        self.app.handle_cancel_prescription()
        self.root.update()
        self.askyesno.assert_called_once()
        self.showerror.assert_not_called()
        self.assertEqual(self.stock_rows(), before)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Cancelled")
        self.assertEqual(self.app.dispense_tree.set(str(prescription_id), "status"), "Cancelled")
        self.assertTrue(self.app.cancel_button.instate(["disabled"]))
        self.assertTrue(self.app.dispense_button.instate(["disabled"]))

    def test_declining_cancellation_preserves_pending_status_and_stock(self):
        alpha, _zulu = self.make_inventory()
        prescription_id = create_prescription(
            alpha.id, None, [("MED-A", 2)],
            db_path=self.db_path, patient_id="TEST-KEEP-PENDING",
        )
        before = self.stock_rows()
        self.askyesno.return_value = False
        self.select_prescription(prescription_id)
        self.app.handle_cancel_prescription()
        self.askyesno.assert_called_once()
        self.showerror.assert_not_called()
        self.assertEqual(self.stock_rows(), before)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Pending")
        self.assertEqual(self.app.dispense_tree.set(str(prescription_id), "status"), "Pending")

    def test_dispensed_prescription_cannot_be_cancelled_through_the_callback(self):
        alpha, _zulu = self.make_inventory()
        prescription_id = create_prescription(
            alpha.id, None, [("MED-A", 2)],
            db_path=self.db_path, patient_id="TEST-ALREADY-DISPENSED",
        )
        dispense_prescription(prescription_id, db_path=self.db_path)
        before = self.stock_rows()
        self.select_prescription(prescription_id)
        self.assertTrue(self.app.cancel_button.instate(["disabled"]))
        self.app.handle_cancel_prescription()
        self.showerror.assert_called_once()
        self.assertEqual(self.stock_rows(), before)
        self.assertEqual(list_prescriptions(db_path=self.db_path)[0].status, "Dispensed")
        self.assertEqual(self.app.dispense_tree.set(str(prescription_id), "status"), "Dispensed")


if __name__ == "__main__":
    unittest.main()
