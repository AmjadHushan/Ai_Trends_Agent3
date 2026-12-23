let lastMessageCount = 0;

document.addEventListener("DOMContentLoaded", () => {
    const sendBtn = document.getElementById("chat-send");
    const input = document.getElementById("chat-in");

    sendBtn.addEventListener("click", sendMessage);
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") sendMessage();
    });

    fetchMessages();
    setInterval(fetchMessages, 1500); // تحديث الشات كل 1.5 ثانية من قاعدة البيانات
});

async function fetchMessages() {
    try {
        const res = await fetch("/api/chat");
        const messages = await res.json();
        
        if (messages.length !== lastMessageCount) {
            const chatBox = document.getElementById("chat-box");
            chatBox.innerHTML = "";
            messages.forEach(m => {
                const div = document.createElement("div");
                div.className = `msg ${m.sender}`;
                div.textContent = m.message;
                chatBox.appendChild(div);
            });
            chatBox.scrollTop = chatBox.scrollHeight;
            lastMessageCount = messages.length;
        }
    } catch (err) {
        console.error("خطأ في جلب الرسائل:", err);
    }
}

async function sendMessage() {
    const input = document.getElementById("chat-in");
    const text = input.value.trim();
    if (!text) return;

    input.value = "";
    try {
        await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sender: "user", message: text })
        });
        fetchMessages();
    } catch (err) {
        console.error("خطأ في إرسال الرسالة:", err);
    }
}

