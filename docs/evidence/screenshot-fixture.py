"""Launch a disposable, fictional-data preview without using pharmacy.db."""
from pathlib import Path
import sys
import tempfile
import tkinter as tk

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY))

from db import initialize_database
from gui import PharmacyApp
from medicines import register_medicine
from prescriptions import create_prescription
from stock import create_branch, receive_stock

with tempfile.TemporaryDirectory(prefix='campus-ui-preview-') as folder:
    database = Path(folder) / 'preview.db'
    initialize_database(db_path=database)
    branches = [create_branch(name, db_path=database)
                for name in ('Main Campus', 'Hostel Clinic', 'Sports Centre')]
    examples = (
        ('PAR001', 'Paracetamol 500 mg', '2.50', 20, 64),
        ('AMX001', 'Amoxicillin 250 mg', '12.00', 15, 12),
        ('ORS001', 'Oral rehydration salts', '3.00', 10, 36),
        ('IBU001', 'Ibuprofen 200 mg', '4.50', 10, 24),
        ('CET001', 'Cetirizine 10 mg', '5.00', 8, 0),
        ('VIT001', 'Vitamin C tablets', '6.50', 12, 12),
    )
    for code, name, price, reorder, quantity in examples:
        register_medicine(code, name, price, reorder, 'Ordinary', db_path=database)
        # A zero row is obtained through the same dispensing workflow as the app.
        receive_stock(branches[0].id, code, max(1, quantity), db_path=database)
    from prescriptions import dispense_prescription
    zero = create_prescription(branches[0].id, None, [('CET001', 1)],
        patient_id='DEMO-000', db_path=database)
    dispense_prescription(zero, db_path=database)
    for index, code in enumerate(('PAR001', 'ORS001', 'IBU001'), 1):
        create_prescription(branches[0].id, None, [(code, index)],
            patient_id=f'DEMO-{index:03}', db_path=database)
    root = tk.Tk()
    app = PharmacyApp(root, db_path=database)
    root.title('Campus Pharmacy - Verification')
    root.mainloop()
