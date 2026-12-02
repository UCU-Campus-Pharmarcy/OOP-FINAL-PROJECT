from contextlib import closing
from dataclasses import dataclass

from db import DB_PATH, PharmacyError, connect, require_positive_integer


@dataclass(frozen=True)
class LowStockItem:
    medicine_code: str
    name: str
    quantity: int
    reorder_level: int


def list_low_stock(branch_id: int, *, db_path=DB_PATH) -> list[LowStockItem]:
    """Include tracked medicines at zero or at their reorder level."""
    require_positive_integer(branch_id, "Branch ID")
    with closing(connect(db_path)) as connection:
        branch = connection.execute(
            "SELECT 1 FROM branches WHERE id = ?", (branch_id,)
        ).fetchone()
        if branch is None:
            raise PharmacyError(
                "The selected branch is no longer available. "
                "Refresh the branch list and select an existing branch."
            )
        rows = connection.execute(
            """SELECT s.medicine_code, m.name, s.quantity, m.reorder_level
               FROM stock AS s
               JOIN medicines AS m ON m.code = s.medicine_code
               WHERE s.branch_id = ? AND s.quantity <= m.reorder_level
               ORDER BY s.medicine_code""",
            (branch_id,),
        ).fetchall()
    return [LowStockItem(**row) for row in rows]
