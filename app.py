import telebot
import os
import subprocess
import zipfile
import time
import shutil
import sys
from telebot import types
import threading
import io

TOKEN = "8740746062:AAH0pi48e4HO0uGGWWQy2aj0NsU4r5bqOB4"
bot = telebot.TeleBot(TOKEN, threaded=True)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOTS_DIR = os.path.join(BASE_DIR, "bots")
os.makedirs(BOTS_DIR, exist_ok=True)
processes = {}

def find_main_fast(folder):
    priority = {"main.py", "app.py", "bot.py", "run.py"}
    for root, _, files in os.walk(folder):
        for f in files:
            if f in priority:
                return os.path.join(root, f)
        for f in files:
            if f.endswith(".py"):
                return os.path.join(root, f)
    return None

@bot.message_handler(commands=['start'])
def start(m):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("📦 Upload", "📂 Bots")
    bot.send_message(m.chat.id, "⚡ Ultra Light Hosting Panel", reply_markup=kb)

@bot.message_handler(func=lambda m: m.text == "📦 Upload")
def upload_info(m):
    bot.send_message(m.chat.id, "Send ZIP file containing your bot.")

@bot.message_handler(content_types=['document'])
def upload_zip(m):
    if not m.document.file_name.endswith(".zip"):
        bot.reply_to(m, "Only ZIP allowed")
        return
    bot.reply_to(m, "⚡ Processing ZIP...")
    threading.Thread(target=process_zip, args=(m,), daemon=True).start()

def process_zip(m):
    try:
        file = bot.get_file(m.document.file_id)
        data = bot.download_file(file.file_path)
        name = str(int(time.time()))
        folder = os.path.join(BOTS_DIR, name)
        os.makedirs(folder, exist_ok=True)
        zip_bytes = io.BytesIO(data)
        with zipfile.ZipFile(zip_bytes) as z:
            z.extractall(folder)
        main = find_main_fast(folder)
        if not main:
            bot.send_message(m.chat.id, "❌ No python file found.")
            shutil.rmtree(folder, ignore_errors=True)
            return
        processes[name] = {
            "folder": folder,
            "main": main,
            "file_name": m.document.file_name,
            "proc": None}
        bot.send_message(
            m.chat.id,
            f"✅ Uploaded: {m.document.file_name}\nID: {name}")
    except Exception as e:
        bot.send_message(m.chat.id, f"❌ Upload failed: {e}")

@bot.message_handler(func=lambda m: m.text == "📂 Bots")
def list_bots(m):
    if not processes:
        bot.send_message(m.chat.id, "No bots uploaded")
        return
    for k, v in processes.items():
        running = v["proc"] is not None and v["proc"].poll() is None
        status = "🟢 RUNNING" if running else "🔴 STOPPED"
        script_name = os.path.basename(v["main"])
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("▶ START", callback_data=f"s|{k}"),
            types.InlineKeyboardButton("⏹ STOP", callback_data=f"x|{k}"))
        kb.add(types.InlineKeyboardButton("🗑 DELETE", callback_data=f"d|{k}"))
        bot.send_message(
            m.chat.id,
            f"📦 File: {v['file_name']}\n"
            f"⚙ Script: {script_name}\n"
            f"Status: {status}",
            reply_markup=kb)

@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    act, key = c.data.split("|")
    if key not in processes:
        return
    info = processes[key]
    if act == "s":
        if info["proc"] and info["proc"].poll() is None:
            bot.answer_callback_query(c.id, "Already running")
            return
        p = subprocess.Popen(
            [sys.executable, info["main"]],
            cwd=info["folder"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        info["proc"] = p
        bot.answer_callback_query(c.id, "Started")
    elif act == "x":
        p = info["proc"]
        if p and p.poll() is None:
            p.kill()
        info["proc"] = None
        bot.answer_callback_query(c.id, "Stopped")
    elif act == "d":
        p = info["proc"]
        if p and p.poll() is None:
            p.kill()
        shutil.rmtree(info["folder"], ignore_errors=True)
        del processes[key]
        bot.answer_callback_query(c.id, "Deleted")

if __name__ == "__main__":
    print("Ultra Light Hosting Bot Running")
    while True:
        try:
            bot.infinity_polling(
                timeout=10,
                long_polling_timeout=10,
                skip_pending=True)
        except Exception as e:
            print("Error:", e)
            time.sleep(3)