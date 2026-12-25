let q3Clicks = 0;
let q4State = "OFF";

document.addEventListener("DOMContentLoaded", () => {
   const q1 = document.querySelector('.switch input[type="checkbox"]');
   const q2 = document.querySelector('.loop input[type="checkbox"]');
   const q2Select = document.querySelector('.loop-select');
   const q3 = document.querySelector('.clean');
   const q4 = document.querySelector('.start');
   const q5 = document.getElementById('wait-minutes');

   
   loadButtonsState();
   setInterval(loadButtonsState, 3000);

   // q1: مفتاح التبديل الأول
   if (q1) {
       q1.addEventListener("change", () => {
           saveButton("q1", q1.checked ? "ON" : "OFF", "");
       });
   }

   // q2: مفتاح التبديل الثاني + القائمة
   if (q2 && q2Select) {
       const updateQ2 = () => {
           saveButton("q2", q2.checked ? "ON" : "OFF", q2Select.value);
       };
       q2.addEventListener("change", updateQ2);
       q2Select.addEventListener("change", updateQ2);
   }

   // q3: زر Clean Data (يحفظ القيمة فقط ولا يمسح القاعدة)
   if (q3) {
       q3.addEventListener("click", () => {
           q3Clicks += 1;
           saveButton("q3", String(q3Clicks), "clicked");
       });
   }

   // q4: زر Start
   if (q4) {
       q4.addEventListener("click", () => {
           q4State = q4State === "ON" ? "OFF" : "ON";
           saveButton("q4", q4State, "");
       });
   }

   // q5: مدة الانتظار
   if (q5) {
       q5.addEventListener("change", () => {
           saveButton("q5", q5.value, "");
       });
   }
});

async function loadButtonsState() {
   const lampQ6 = document.getElementById("q6");
   const lampQ7 = document.getElementById("q7");

   try {
       const res = await fetch("/api/buttons");
       const data = await res.json();

       // q6: لمبة السيرفر الرئيسي (خضراء طالما السيرفر يستجيب)
       if (lampQ6) lampQ6.classList.add("active");

       const q1 = document.querySelector('.switch input[type="checkbox"]');
       const q2 = document.querySelector('.loop input[type="checkbox"]');
       const q2Select = document.querySelector('.loop-select');
       const q5 = document.getElementById('wait-minutes');

       if (data.q1 && q1) q1.checked = data.q1.state === "ON";
       if (data.q2 && q2) {
           q2.checked = data.q2.state === "ON";
           if (data.q2.extra_value && q2Select) q2Select.value = data.q2.extra_value;
       }
       if (data.q3) q3Clicks = parseInt(data.q3.state || "0", 10);
       if (data.q4) q4State = data.q4.state || "OFF";
       if (data.q5 && q5 && document.activeElement !== q5) {
           q5.value = data.q5.state || "5";
       }

       // q7: لمبة مراقب الأزرار (خضراء طالما أرسل نبضة خلال آخر 8 ثوانٍ)
       if (lampQ7 && data.q7) {
           const lastBeat = parseFloat(data.q7.extra_value || "0");
           const isMonitorAlive = (data.q7.state === "ON") && (((Date.now() / 1000) - lastBeat) <= 8);
           lampQ7.classList.toggle("active", isMonitorAlive);
       }

       // q8 و q9: لمبة الأوركسترا ولمبة Ollama
       ["q8", "q9", "q10", "q11"].forEach(qId => {
           const lamp = document.getElementById(qId);
           if (lamp && data[qId]) {
               lamp.classList.toggle("active", data[qId].state === "ON");
           }
       });

   } catch (err) {
       console.error("خطأ في جلب حالة الأزرار:", err);
       if (lampQ6) lampQ6.classList.remove("active");
       if (lampQ7) lampQ7.classList.remove("active");
   }
}

async function saveButton(btnId, state, extraValue) {
   try {
       await fetch("/api/buttons", {
           method: "POST",
           headers: { "Content-Type": "application/json" },
           body: JSON.stringify({ btn_id: btnId, state: state, extra_value: extraValue })
       });
   } catch (err) {
       console.error(`خطأ في حفظ الزر ${btnId}:`, err);
   }
}
