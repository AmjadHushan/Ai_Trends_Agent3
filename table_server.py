from fastapi import APIRouter
from pydantic import BaseModel
from database_stage1 import get_connection

router = APIRouter(prefix="/api/table", tags=["Table"])

class CellUpdate(BaseModel):
    cell_id: str
    value: str

@router.get("")
def get_all_cells():
    conn = get_connection()
    rows = conn.execute("SELECT cell_id, value FROM table_cells").fetchall()
    conn.close()
    return {r["cell_id"]: r["value"] for r in rows}

@router.post("")
def update_cell(data: CellUpdate):
    conn = get_connection()
    conn.execute(
        "INSERT INTO table_cells (cell_id, value) VALUES (?, ?) "
        "ON CONFLICT(cell_id) DO UPDATE SET value=excluded.value",
        (data.cell_id.lower(), data.value)
    )
    conn.commit()
    conn.close()
    return {"status": "saved", "cell_id": data.cell_id, "value": data.value}

