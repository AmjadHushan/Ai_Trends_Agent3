const API_TABLE_URL = "http://localhost:8000/api/table";
const COLS = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];

function setupTable() {
    const table = document.querySelector(".table");
    if (!table) return;

    const rows = table.querySelectorAll("tr");
    // الصفان 0 و 1 للعناوين، والصفوف من 2 إلى 9 هي الصفوف 1 إلى 8
    for (let r = 2; r < rows.length; r++) {
        const rowNum = r - 1;
        const cells = rows[r].querySelectorAll('td[contenteditable="true"]');
        
        cells.forEach((td, colIndex) => {
            const colChar = COLS[colIndex];
            if (!colChar) return;

            const cellId = `${colChar}${rowNum}`;
            td.dataset.cellId = cellId;
            td.title = `${cellId} : خلية`;

            // الحفظ عند الخروج من الخلية
            td.addEventListener("blur", () => {
                saveCell(cellId, td.textContent.trim());
            });

            // الحفظ عند الضغط على زر Enter
            td.addEventListener("keydown", (e) => {
                if (e.key === "Enter") {
                    e.preventDefault();
                    td.blur();
                }
            });
        });
    }

    loadTableData();
    setInterval(loadTableData, 3000);
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupTable);
} else {
    setupTable();
}

async function loadTableData() {
    try {
        const res = await fetch(API_TABLE_URL);
        if (!res.ok) return;
        const data = await res.json();

        Object.keys(data).forEach(cellId => {
            const cell = document.querySelector(`td[data-cell-id="${cellId}"]`);
            if (cell && document.activeElement !== cell) {
                cell.textContent = data[cellId];
            }
        });
    } catch (err) {
        console.error("خطأ في جلب بيانات الجدول:", err);
    }
}

async function saveCell(cellId, value) {
    try {
        await fetch(API_TABLE_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ cell_id: cellId, value: value })
        });
    } catch (err) {
        console.error(`خطأ في حفظ الخلية ${cellId}:`, err);
    }
}

