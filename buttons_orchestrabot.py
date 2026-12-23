import time
import gc
import subprocess
import threading
import urllib.request
from datetime import datetime
from database_stage1 import get_connection

bot_process = None
last_q4_state = None
timer_remaining_seconds = 0
last_q2_config = (None, None)
last_q8_state = None
last_q9_state = None
last_q10_state = None
last_q11_state = None

def send_chat(message: str, sender: str = "user"):
   conn = get_connection()
   now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
   conn.execute(
       "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
       (sender, message, now)
   )
   conn.commit()
   conn.close()

def set_q1_on():
   conn = get_connection()
   conn.execute("UPDATE ui_buttons SET state = 'ON' WHERE btn_id = 'q1'")
   conn.commit()
   conn.close()

def reset_q3():
   conn = get_connection()
   conn.execute("UPDATE ui_buttons SET state = '0', extra_value = '' WHERE btn_id = 'q3'")
   conn.commit()
   conn.close()

def clean_ram():
   gc.collect()
   try:
       subprocess.run(["sync"], check=False)
   except Exception:
       pass

def update_lamp(btn_id: str, is_on: bool, extra: str = None):
   state = "ON" if is_on else "OFF"
   conn = get_connection()
   if extra is not None:
       conn.execute("UPDATE ui_buttons SET state = ?, extra_value = ? WHERE btn_id = ?", (state, extra, btn_id))
   else:
       conn.execute("UPDATE ui_buttons SET state = ? WHERE btn_id = ?", (state, btn_id))
   conn.commit()
   conn.close()

def is_orchestrator_alive() -> bool:
   if bot_process is not None and bot_process.poll() is None:
       return True
   try:
       res = subprocess.run(["pgrep", "-f", "orchestrator_bot.py"], stdout=subprocess.DEVNULL)
       return res.returncode == 0
   except Exception:
       return False

def is_ollama_alive() -> bool:
   try:
       with urllib.request.urlopen("http://127.0.0", timeout=0.5) as resp:
           return resp.status == 200
   except Exception:
       return False

def is_translator_alive() -> bool:
   try:
      res = subprocess.run(["pgrep", "-f", "translator_bot.py"], stdout=subprocess.DEVNULL)
      return res.returncode == 0
   except Exception:
      return False

def is_writer_alive() -> bool:
   try:
      res = subprocess.run(["pgrep", "-f", "writer_bot.py"], stdout=subprocess.DEVNULL)
      return res.returncode == 0
   except Exception:
      return False



def manage_orchestrator(q1_state: str):
   global bot_process
   if q1_state == "ON":
      if bot_process is None or bot_process.poll() is not None:
         bot_process = subprocess.Popen(["python3", "orchestrator_bot.py"])
   else:
      if bot_process is not None and bot_process.poll() is None:
         bot_process.terminate()
         try:
            bot_process.wait(timeout=5)
         except subprocess.TimeoutExpired:
            bot_process.kill()
         bot_process = None
      try:
         subprocess.run(["pkill", "-f", "orchestrator_bot.py"], check=False)
         subprocess.run(["pkill", "-f", "translator_bot.py"], check=False)
         subprocess.run(["pkill", "-f", "writer_bot.py"], check=False)
         subprocess.run(["pkill", "-f", "ollama"], check=False)
      except Exception:
         pass



def monitor_loop():
   global last_q4_state, timer_remaining_seconds, last_q2_config
   global last_q8_state, last_q9_state, last_q10_state, last_q11_state

   while True:
       try:
           # نبضة لمبة مراقب الأزرار q7 بالتوازي كل 5 ثوانٍ
           update_lamp("q7", True, str(time.time()))

           conn = get_connection()
           rows = conn.execute("SELECT btn_id, state, extra_value FROM ui_buttons").fetchall()
           conn.close()

           buttons = {r["btn_id"]: {"state": r["state"], "extra": r["extra_value"]} for r in rows}

           # 1. q1: تشغيل أو إيقاف orchestrator_bot.py
           q1_state = str(buttons.get("q1", {}).get("state", "OFF")).strip().upper()
           manage_orchestrator(q1_state)

           # تحديث لمبة الأوركسترا q8 ولمبة Ollama q9
           q8_alive = is_orchestrator_alive()
           if q8_alive != last_q8_state:
               update_lamp("q8", q8_alive)
               last_q8_state = q8_alive

           q9_alive = is_ollama_alive()
           if q9_alive != last_q9_state:
               update_lamp("q9", q9_alive)
               last_q9_state = q9_alive

           q10_alive = is_translator_alive()
           if q10_alive != last_q10_state:
               update_lamp("q10", q10_alive)
               last_q10_state = q10_alive

           q11_alive = is_writer_alive()
           if q11_alive != last_q11_state:
               update_lamp("q11", q11_alive)
               last_q11_state = q11_alive


           # 2. q2: العداد المرتبط بـ q1
           q2_state = buttons.get("q2", {}).get("state", "OFF")
           q2_hours_str = buttons.get("q2", {}).get("extra", "30")

           if q2_state == "ON":
               if last_q2_config != (q2_state, q2_hours_str):
                   hours = int(q2_hours_str) if q2_hours_str.isdigit() else 30
                   timer_remaining_seconds = hours * 3600
                   last_q2_config = (q2_state, q2_hours_str)

               if timer_remaining_seconds > 0:
                   timer_remaining_seconds -= 5
               else:
                   if q1_state == "OFF":
                       set_q1_on()
                   hours = int(q2_hours_str) if q2_hours_str.isdigit() else 30
                   timer_remaining_seconds = hours * 3600
           else:
               last_q2_config = ("OFF", q2_hours_str)
               timer_remaining_seconds = 0

           # 3. q3: تنظيف الذاكرة العشوائية ثم تصفير الحقل
           q3_val = buttons.get("q3", {}).get("state", "0")
           if q3_val != "0":
               clean_ram()
               reset_q3()

           # 4. q4: إرسال كلمة start فقط إلى الشات
           q4_state = buttons.get("q4", {}).get("state", "OFF")
           if last_q4_state is None:
               last_q4_state = q4_state
           elif q4_state != last_q4_state:
               last_q4_state = q4_state
               send_chat("start", "user")

       except Exception as e:
           print(f"[Buttons Orchestrator Error]: {e}")

       time.sleep(5)

def start_background_monitor():
   thread = threading.Thread(target=monitor_loop, daemon=True)
   thread.start()

if __name__ == "__main__":
   monitor_loop()
