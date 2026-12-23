document.addEventListener("DOMContentLoaded", () => {
    fetchProgress();
    setInterval(fetchProgress, 1500);
});

async function fetchProgress() {
    try {
        const res = await fetch("http://localhost:8000/api/progress");
        const data = await res.json();
        const pct = Math.min(100, Math.max(0, data.percentage || 0));
        const text = data.status_text || data.status || "النظام جاهز في وضع الاستعداد...";
        
        const progDiv = document.querySelector(".progress");
        if (progDiv) {
            progDiv.textContent = `${text} [${pct}%] ⏳`;
        }
    } catch (err) {
        console.error("Error loading progress:", err);
    }
}

