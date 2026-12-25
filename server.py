import asyncio
import base64
from collections import deque
import hashlib
import hmac
import json
import logging
import os
import random
import re
import struct
import sys
import threading
import time
from flask import Flask, jsonify, request
from telethon import TelegramClient
from telethon.errors import (
    ApiIdInvalidError,
    BotResponseTimeoutError,
    MessageIdInvalidError,
    SessionPasswordNeededError,
)

BOT_USERNAME = "PayGoBot"
SESSION_NAME = "paygo_session"
CONFIG_FILE = "tg_config.json"
KEY_CACHE_FILE = "last_2fa_key.txt"

# Termux ANSI কালার কোড
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
MAGENTA = "\033[95m"
BLUE = "\033[94m"
WHITE = "\033[97m"
RED = "\033[91m"
GRAY = "\033[90m"
BOLD = "\033[1m"
RESET = "\033[0m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"

app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)

loop = asyncio.new_event_loop()
client = None
telethon_ready = False
task_lock = None
last_2fa_key = ""
live_logs = deque(maxlen=120)

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def type_text(text, color=WHITE, delay=0.02, newline=True):
    sys.stdout.write(color)
    for ch in text:
        sys.stdout.write(ch)
        sys.stdout.flush()
        time.sleep(delay)
    sys.stdout.write(RESET + ("\n" if newline else ""))
    sys.stdout.flush()


def play_dmg_intro_animation():
    inner_w = 40
    title_raw = ">>  D M G   P R O S E N J I T   R A Y  <<"
    if len(title_raw) > inner_w:
        title_raw = "DMG  PROSENJIT  RAY"
    sub_raw = "--- Telegram Macro & Bubble Bridge ---"
    if len(sub_raw) > inner_w:
        sub_raw = "TG Macro & Bubble Bridge"

    top_border = "╔" + ("═" * inner_w) + "╗"
    bot_border = "╚" + ("═" * inner_w) + "╝"
    empty_line = "║" + (" " * inner_w) + "║"
    title_centered = title_raw.center(inner_w)
    sub_centered = sub_raw.center(inner_w)

    try:
        sys.stdout.write(HIDE_CURSOR)
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()

        # ১. বক্স ড্র-ইন অ্যানিমেশন
        for border_line in [top_border, empty_line, empty_line, bot_border]:
            print(f"{CYAN}{BOLD}{border_line}{RESET}", flush=True)
            time.sleep(0.05)

        # ২. ব্যানারের ভেতর টাইপিং ইফেক্ট (লাইন ২ ও ৩)
        left_pad = (inner_w - len(title_raw)) // 2
        right_pad = inner_w - len(title_raw) - left_pad

        # লাইন ২: DMG PROSENJIT RAY টাইপ হবে
        sys.stdout.write(f"\033[2;1H{CYAN}{BOLD}║{RESET}{' ' * left_pad}{WHITE}{BOLD}")
        sys.stdout.flush()
        for ch in title_raw:
            sys.stdout.write(ch)
            sys.stdout.flush()
            time.sleep(0.022)
        sys.stdout.write(f"{' ' * right_pad}{CYAN}{BOLD}║{RESET}")
        sys.stdout.flush()

        # লাইন ৩: সাবটাইটেল টাইপ হবে
        sub_left = (inner_w - len(sub_raw)) // 2
        sub_right = inner_w - len(sub_raw) - sub_left
        sys.stdout.write(f"\033[3;1H{CYAN}{BOLD}║{RESET}{' ' * sub_left}{GRAY}")
        sys.stdout.flush()
        for ch in sub_raw:
            sys.stdout.write(ch)
            sys.stdout.flush()
            time.sleep(0.014)
        sys.stdout.write(f"{' ' * sub_right}{CYAN}{BOLD}║{RESET}")
        sys.stdout.flush()

        # ৩. ব্যানার কালার শিমার / নিওন গ্লো ওয়েভ অ্যানিমেশন
        palette = [CYAN, GREEN, MAGENTA, YELLOW, WHITE, CYAN]
        for idx in range(10):
            c1 = palette[idx % len(palette)]
            c2 = palette[(idx + 2) % len(palette)]
            sys.stdout.write("\033[1;1H")
            sys.stdout.write(f"{c1}{BOLD}{top_border}{RESET}\n")
            sys.stdout.write(f"{c1}{BOLD}║{c2}{BOLD}{title_centered}{c1}{BOLD}║{RESET}\n")
            sys.stdout.write(f"{c1}{BOLD}║{GRAY}{sub_centered}{c1}{BOLD}║{RESET}\n")
            sys.stdout.write(f"{c1}{BOLD}{bot_border}{RESET}\n")
            sys.stdout.flush()
            time.sleep(0.09)

        # ফাইনাল স্থায়ী গ্লোয়িং ব্যানার (উপরে ফিক্সড থাকবে)
        sys.stdout.write("\033[1;1H")
        sys.stdout.write(f"{CYAN}{BOLD}{top_border}{RESET}\n")
        sys.stdout.write(f"{CYAN}{BOLD}║{GREEN}{BOLD}{title_centered}{CYAN}{BOLD}║{RESET}\n")
        sys.stdout.write(f"{CYAN}{BOLD}║{WHITE}{sub_centered}{CYAN}{BOLD}║{RESET}\n")
        sys.stdout.write(f"{CYAN}{BOLD}{bot_border}{RESET}\n")
        sys.stdout.flush()

        # ৪. ইউনিক টাইপিং স্ট্যাটাস ও লোডিং বার (লাইন ৫-৭)
        print("", flush=True)
        type_text("[>] Booting DMG Core Engine...", color=YELLOW, delay=0.018)
        type_text("[>] Linking Telegram & Flask Bridge...", color=CYAN, delay=0.016)

        bar_len = 20
        spinner = ["|", "/", "-", "\\"]
        stages = [
            (25, "Checking Modules..."),
            (55, "Syncing Config...  "),
            (85, "Warming Engine...  "),
            (100, "System Ready!     "),
        ]

        for pct in range(0, 101, 4):
            filled = int((pct / 100.0) * bar_len)
            if filled < bar_len:
                bar = ("█" * filled) + "▓" + ("░" * (bar_len - filled - 1))
            else:
                bar = "█" * bar_len

            stage_msg = stages[-1][1]
            for limit, msg in stages:
                if pct <= limit:
                    stage_msg = msg
                    break

            sp = spinner[(pct // 4) % len(spinner)]
            bar_color = GREEN if pct == 100 else CYAN
            sys.stdout.write(
                f"\r{YELLOW}[{sp}] {bar_color}[{bar}] {WHITE}{BOLD}{pct:3d}% {GRAY}| {stage_msg}{RESET}"
            )
            sys.stdout.flush()
            time.sleep(0.035)

        sys.stdout.write(
            f"\r{GREEN}[✔] [{ '█' * bar_len }] {BOLD}100% {WHITE}| DMG Ready!         {RESET}\n"
        )
        print(f"{GRAY}{'─' * (inner_w + 2)}{RESET}", flush=True)

    finally:
        sys.stdout.write(SHOW_CURSOR)
        sys.stdout.flush()


def log_live(msg):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    live_logs.append(line)
    print(f"{GRAY}{line}{RESET}", flush=True)


def human_sleep(min_sec=1.0, max_sec=2.4):
    return asyncio.sleep(random.uniform(min_sec, max_sec))


def clean_message_text(text):
    if not text:
        return ""
    return text.replace("`", "").strip()


def extract_field(field_name, text):
    pattern = rf"(?:\*+|_+)?{re.escape(field_name)}(?:\*+|_+)?\s*:\s*(.+)"
    m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if not m:
        return ""
    value = m.group(1).strip()
    value = re.sub(r"^[`*_\"'\s]+|[`*_\"'\s]+$", "", value)
    return value.strip()


def parse_credentials(text):
    cleaned = clean_message_text(text)
    return {
        "name": extract_field("First name", cleaned),
        "login": extract_field("Login", cleaned),
        "password": extract_field("Password", cleaned),
        "email": extract_field("Email", cleaned),
    }


def extract_email_only(text):
    cleaned = clean_message_text(text)
    field_val = extract_field("Email", cleaned)
    if field_val:
        m = EMAIL_REGEX.search(field_val)
        if m:
            return m.group(0).strip().lower()
    m = EMAIL_REGEX.search(cleaned)
    return m.group(0).strip().lower() if m else ""


def normalize_2fa_key(raw_key):
    if not raw_key:
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", str(raw_key)).upper()


def format_2fa_key_grouped(raw_key, group_size=4):
    key_clean = normalize_2fa_key(raw_key)
    if not key_clean:
        return ""
    parts = [key_clean[i:i + group_size] for i in range(0, len(key_clean), group_size)]
    return " ".join(parts)


def load_cached_2fa_key_disk():
    try:
        if os.path.exists(KEY_CACHE_FILE):
            with open(KEY_CACHE_FILE, "r", encoding="utf-8") as f:
                return normalize_2fa_key(f.read())
    except Exception:
        pass
    return ""


def save_cached_2fa_key_disk(key_clean):
    if not key_clean:
        return
    try:
        with open(KEY_CACHE_FILE, "w", encoding="utf-8") as f:
            f.write(key_clean)
    except Exception:
        pass


def load_saved_api_config():
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                api_id = str(data.get("api_id", "")).strip()
                api_hash = str(data.get("api_hash", "")).strip()
                if api_id.isdigit() and len(api_hash) >= 10:
                    return int(api_id), api_hash
    except Exception:
        pass
    return None, None


def save_api_config(api_id, api_hash):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"api_id": api_id, "api_hash": api_hash}, f, indent=2)
    except Exception:
        pass


def prompt_api_config():
    while True:
        raw_id = input(f"{CYAN}Enter API_ID: {RESET}").strip()
        if raw_id.isdigit():
            api_id = int(raw_id)
            break
        print(f"{RED}ভুল API_ID! শুধু সংখ্যা দিন।{RESET}")

    while True:
        api_hash = input(f"{CYAN}Enter API_HASH: {RESET}").strip()
        if len(api_hash) >= 10:
            break
        print(f"{RED}সঠিক API_HASH দিন!{RESET}")

    save_api_config(api_id, api_hash)
    return api_id, api_hash


def generate_totp(secret, digits=6, period=30):
    key_clean = normalize_2fa_key(secret)
    if not key_clean:
        raise ValueError("2FA key খালি")

    try:
        padded = key_clean + "=" * ((8 - len(key_clean) % 8) % 8)
        key_bytes = base64.b32decode(padded, casefold=True)
    except Exception:
        if re.fullmatch(r"[0-9A-F]+", key_clean) and len(key_clean) % 2 == 0:
            key_bytes = bytes.fromhex(key_clean)
        else:
            raise ValueError("অবৈধ 2FA key (Base32 বা Base16 প্রয়োজন)")

    counter = int(time.time()) // period
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key_bytes, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    otp = str(code_int % (10 ** digits)).zfill(digits)
    return otp, key_clean


def extract_2fa_key_from_text(text):
    cleaned = clean_message_text(text)
    m = re.search(
        r"(?:2fa|secret|key|totp)[\s:=]*([A-Za-z0-9]{8,64})",
        cleaned,
        re.IGNORECASE,
    )
    return normalize_2fa_key(m.group(1)) if m else ""


def extract_otp_from_text(text):
    cleaned = clean_message_text(text)
    if not cleaned:
        return ""
    low = cleaned.lower()
    if (
        "searching for email" in low
        or "ordering email" in low
        or "please enter your 2fa key" in low
        or "waiting" in low
    ):
        return ""
    m = re.search(r"\b(\d{6,8})\b", cleaned)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"\b(\d{3}\s?\d{3})\b", cleaned)
    return m2.group(1).replace(" ", "").strip() if m2 else ""


async def ensure_connected():
    if client is None:
        raise RuntimeError("Telegram client initialize হয়নি।")
    if not client.is_connected():
        log_live("Reconnecting Telegram client...")
        await client.connect()
    if not await client.is_user_authorized():
        raise RuntimeError("Telegram session authorized নয়।")


async def find_latest_cred_message(limit=8):
    async for msg in client.iter_messages(BOT_USERNAME, limit=limit):
        if msg.text and ("Login:" in msg.text or "Email:" in msg.text):
            creds = parse_credentials(msg.text)
            if creds["login"] or creds["email"]:
                return msg.id, creds, clean_message_text(msg.text)
    return None, {"name": "", "login": "", "password": "", "email": ""}, ""


async def click_button(keywords, limit=6, min_msg_id=0):
    async for msg in client.iter_messages(BOT_USERNAME, limit=limit):
        if min_msg_id and msg.id <= min_msg_id:
            continue
        if msg.buttons:
            for row in msg.buttons:
                for btn in row:
                    btn_text = (btn.text or "").lower()
                    if any(k.lower() in btn_text for k in keywords):
                        await human_sleep(0.4, 1.0)
                        try:
                            await btn.click()
                            log_live(f"Clicked button: {btn.text}")
                            return True, btn.text
                        except BotResponseTimeoutError:
                            log_live(f"Clicked button (bot response slow): {btn.text}")
                            return True, btn.text
                        except MessageIdInvalidError:
                            log_live(f"Button message expired/edited: {btn.text}")
                            break
    return False, None


async def click_registered_button(limit=10, min_msg_id=0):
    for _ in range(5):
        clicked, btn_text = await click_button(
            ["account registered", "registered"],
            limit=limit,
            min_msg_id=min_msg_id,
        )
        if clicked:
            return True, btn_text
        await asyncio.sleep(1.3)

    clicked, btn_text = await click_button(
        ["account registered", "registered", "done", "confirm"],
        limit=limit,
    )
    return clicked, btn_text


async def wait_for_new_creds(previous_msg_id, timeout_sec=25):
    elapsed = 0.0
    while elapsed < timeout_sec:
        msg_id, creds, raw = await find_latest_cred_message(limit=8)
        if msg_id is not None and msg_id != previous_msg_id:
            if creds["login"] or creds["email"]:
                return creds, raw
        step = random.uniform(1.4, 2.4)
        await asyncio.sleep(step)
        elapsed += step
    return {"name": "", "login": "", "password": "", "email": ""}, ""


def run_coro(coro, timeout=45):
    if not telethon_ready or client is None:
        raise RuntimeError("Telegram session authorized নয়।")
    if not loop.is_running():
        raise RuntimeError("Telethon event loop চালু নেই।")

    async def _wrapped():
        return await asyncio.wait_for(coro, timeout=max(5, timeout - 1))

    fut = asyncio.run_coroutine_threadsafe(_wrapped(), loop)
    return fut.result(timeout=timeout + 2)


def ensure_authorized_sync():
    global client, telethon_ready, task_lock, last_2fa_key

    play_dmg_intro_animation()

    asyncio.set_event_loop(loop)
    task_lock = asyncio.Lock()
    last_2fa_key = load_cached_2fa_key_disk()

    api_id, api_hash = load_saved_api_config()
    if not (api_id and api_hash):
        api_id, api_hash = prompt_api_config()

    while True:
        client = TelegramClient(SESSION_NAME, api_id, api_hash)
        loop.run_until_complete(client.connect())

        if not loop.run_until_complete(client.is_user_authorized()):
            phone = input(f"{CYAN}Enter phone number (+8801XXXXXXXXX): {RESET}").strip()
            try:
                sent = loop.run_until_complete(client.send_code_request(phone))
            except ApiIdInvalidError:
                print(f"{RED}API_ID বা API_HASH ভুল হয়েছে! আবার দিন:{RESET}")
                try:
                    loop.run_until_complete(client.disconnect())
                except Exception:
                    pass
                if os.path.exists(CONFIG_FILE):
                    os.remove(CONFIG_FILE)
                api_id, api_hash = prompt_api_config()
                continue

            code = input(f"{CYAN}Enter Telegram OTP code: {RESET}").strip()
            try:
                loop.run_until_complete(
                    client.sign_in(phone=phone, code=code, phone_code_hash=sent.phone_code_hash)
                )
            except SessionPasswordNeededError:
                pw = input(f"{CYAN}Enter Telegram 2FA password: {RESET}").strip()
                loop.run_until_complete(client.sign_in(password=pw))

            type_text("লগইন সফল — session save হয়েছে।", color=GREEN, delay=0.015)
        break

    me = loop.run_until_complete(client.get_me())
    full_name = " ".join(p for p in [me.first_name, me.last_name] if p).strip()
    display_name = full_name or me.username or "User"
    type_text(f"Logged in as: {display_name}", color=GREEN + BOLD, delay=0.02)
    telethon_ready = True


def run_telethon():
    try:
        asyncio.set_event_loop(loop)
        if not client.is_connected():
            loop.run_until_complete(client.connect())
        if not loop.run_until_complete(client.is_user_authorized()):
            log_live("Session authorized নয়।")
            return
        loop.run_forever()
    except Exception as e:
        log_live(f"Telethon thread error: {e}")


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "status": "ok",
        "owner": "DMG Prosenjit Ray",
        "service": "PayGo Termux Bridge",
        "telethon_ready": telethon_ready,
    })


@app.route("/status", methods=["GET"])
def status():
    return jsonify({
        "status": "ok",
        "telethon_ready": telethon_ready,
        "connected": bool(client and client.is_connected()),
        "cached_2fa_key": last_2fa_key,
    })


@app.route("/logs", methods=["GET"])
def get_logs():
    return jsonify({"status": "ok", "logs": list(live_logs)})


@app.route("/start-task", methods=["GET"])
def start_task():
    log_live("/start-task requested")

    async def flow():
        async with task_lock:
            await ensure_connected()
            prev_id, _, _ = await find_latest_cred_message(limit=8)

            ok_tasks, btn_tasks = await click_button(["Tasks"])
            if not ok_tasks:
                await human_sleep(1.0, 2.0)
                await client.send_message(BOT_USERNAME, "/start")
                await human_sleep(2.0, 3.5)
                ok_tasks, btn_tasks = await click_button(["Tasks"])

            await human_sleep(1.5, 3.0)
            ok_task, btn_task = await click_button(["Create Inst", "2FA"])

            await human_sleep(1.5, 3.2)
            ok_start, btn_start = await click_button(["Start"])

            creds, raw = await wait_for_new_creds(prev_id, timeout_sec=25)
            log_live(f"Task ready login={creds.get('login', '')}")
            return {
                "status": "ok",
                "steps": {
                    "tasks": [ok_tasks, btn_tasks],
                    "task": [ok_task, btn_task],
                    "start": [ok_start, btn_start],
                },
                "credentials": creds,
                "raw": raw,
            }

    try:
        return jsonify(run_coro(flow(), timeout=60))
    except Exception as e:
        log_live(f"/start-task error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/fetch-gmail", methods=["GET"])
def fetch_gmail():
    log_live("/fetch-gmail requested")

    async def flow():
        async with task_lock:
            await ensure_connected()
            msgs = await client.get_messages(BOT_USERNAME, limit=8)
            found_email = ""
            for m in msgs:
                if m.text:
                    candidate = extract_email_only(m.text)
                    if candidate:
                        found_email = candidate
                        break
            domain = found_email.split("@")[1] if "@" in found_email else ""
            log_live(f"Fetched gmail={found_email}")
            return {"status": "ok", "email": found_email, "domain": domain}

    try:
        return jsonify(run_coro(flow(), timeout=18))
    except Exception as e:
        log_live(f"/fetch-gmail error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/get-code", methods=["GET"])
def get_code():
    log_live("/get-code requested")

    async def flow():
        async with task_lock:
            await ensure_connected()
            latest_msgs = await client.get_messages(BOT_USERNAME, limit=1)
            prev_id = latest_msgs[0].id if latest_msgs else 0
            prev_text = clean_message_text(latest_msgs[0].text) if latest_msgs and latest_msgs[0].text else ""

            clicked, btn_text = await click_button(["Get code", "Code"], limit=6)
            if not clicked:
                log_live("Get code button not found")
                return {
                    "status": "error",
                    "message": "Bot-এ Get code বাটন পাওয়া যায়নি",
                    "clicked": False,
                }

            otp_found = ""
            raw_reply = ""
            elapsed = 0.0
            while elapsed < 30.0:
                await asyncio.sleep(1.5)
                elapsed += 1.5
                msgs = await client.get_messages(BOT_USERNAME, limit=6)
                for m in msgs:
                    if not m.text:
                        continue
                    cleaned = clean_message_text(m.text)
                    is_new = m.id > prev_id
                    is_edited_prev = (m.id == prev_id and cleaned != prev_text)
                    if is_new or is_edited_prev:
                        code = extract_otp_from_text(cleaned)
                        if code:
                            otp_found = code
                            raw_reply = cleaned
                            break
                if otp_found:
                    break

            log_live(f"/get-code otp={otp_found}")
            return {
                "status": "ok" if otp_found else "error",
                "clicked": clicked,
                "button": btn_text,
                "otp": otp_found,
                "bot_reply": raw_reply,
                "message": "OTP পাওয়া যায়নি" if not otp_found else "ok",
            }

    try:
        return jsonify(run_coro(flow(), timeout=38))
    except Exception as e:
        log_live(f"/get-code error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/resend-code", methods=["GET"])
def resend_code():
    log_live("/resend-code requested")

    async def flow():
        async with task_lock:
            await ensure_connected()
            latest_msgs = await client.get_messages(BOT_USERNAME, limit=1)
            prev_id = latest_msgs[0].id if latest_msgs else 0

            await human_sleep(0.8, 1.6)
            await client.send_message(BOT_USERNAME, "Resend confirmation code")

            resent_ok = False
            reply_text = ""
            elapsed = 0.0
            while elapsed < 18.0:
                await asyncio.sleep(1.5)
                elapsed += 1.5
                msgs = await client.get_messages(BOT_USERNAME, limit=4)
                for m in msgs:
                    if m.id > prev_id and m.text:
                        cleaned = clean_message_text(m.text)
                        low = cleaned.lower()
                        if "resent" in low or "sent" in low or "code" in low:
                            resent_ok = True
                            reply_text = cleaned
                            break
                if resent_ok:
                    break

            return {
                "status": "ok",
                "resent": resent_ok,
                "message": "resent hoiche" if resent_ok else "wait/no reply",
                "bot_reply": reply_text,
            }

    try:
        return jsonify(run_coro(flow(), timeout=24))
    except Exception as e:
        log_live(f"/resend-code error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/2fa-send-copy", methods=["GET", "POST"])
def twofa_send_copy():
    global last_2fa_key

    payload = request.get_json(silent=True) or {}
    raw_key = payload.get("key") or request.args.get("key") or ""
    log_live(f"/2fa-send-copy hit raw_len={len(str(raw_key))}")

    async def flow():
        global last_2fa_key
        async with task_lock:
            await ensure_connected()
            key_clean = normalize_2fa_key(raw_key)
            if not key_clean:
                key_clean = normalize_2fa_key(last_2fa_key)
            if not key_clean:
                key_clean = load_cached_2fa_key_disk()
            if not key_clean:
                msgs = await client.get_messages(BOT_USERNAME, limit=8)
                for m in msgs:
                    if m.text:
                        found = extract_2fa_key_from_text(m.text)
                        if found:
                            key_clean = found
                            break
            if not key_clean:
                raise ValueError("2FA key পাওয়া যায়নি")

            last_2fa_key = key_clean
            save_cached_2fa_key_disk(key_clean)
            key_grouped = format_2fa_key_grouped(key_clean, group_size=4)

            entity = await client.get_entity(BOT_USERNAME)
            latest_msgs = await client.get_messages(entity, limit=1)
            prev_id = latest_msgs[0].id if latest_msgs else 0

            await human_sleep(0.5, 1.0)
            log_live(f"[2FA] sending to {BOT_USERNAME}: {key_grouped}")
            sent_msg = await client.send_message(entity, key_grouped)
            sent_id = sent_msg.id if sent_msg and sent_msg.id else prev_id
            log_live(f"[2FA] sent msg_id={sent_id}")

            otp_found = ""
            raw_reply = ""
            source = "bot"
            elapsed = 0.0
            while elapsed < 26.0:
                await asyncio.sleep(1.5)
                elapsed += 1.5
                msgs = await client.get_messages(entity, limit=6)
                for m in msgs:
                    if m.id > sent_id and m.text:
                        cleaned = clean_message_text(m.text)
                        code = extract_otp_from_text(cleaned)
                        if code:
                            otp_found = code
                            raw_reply = cleaned
                            break
                if otp_found:
                    break

            if not otp_found:
                try:
                    otp_found, _ = generate_totp(key_clean)
                    source = "totp_fallback"
                except Exception:
                    otp_found = ""

            log_live(f"[2FA] otp={otp_found} source={source}")

            reg_ok = False
            reg_btn = None
            if otp_found:
                await human_sleep(1.0, 2.0)
                reg_ok, reg_btn = await click_registered_button(limit=10, min_msg_id=sent_id)
                log_live(f"[2FA] registered_clicked={reg_ok} btn={reg_btn}")

            return {
                "status": "ok" if otp_found else "error",
                "twofa_key": key_clean,
                "twofa_key_grouped": key_grouped,
                "otp": otp_found,
                "copy_text": otp_found,
                "otp_source": source,
                "bot_reply": raw_reply,
                "registered_clicked": reg_ok,
                "registered_button": reg_btn,
                "message": "OTP পাওয়া যায়নি" if not otp_found else "ok",
            }

    try:
        return jsonify(run_coro(flow(), timeout=50))
    except Exception as e:
        log_live(f"/2fa-send-copy error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/cancel-task", methods=["GET"])
def cancel_task():
    log_live("/cancel-task requested")

    async def flow():
        async with task_lock:
            await ensure_connected()
            ok, btn = await click_button(["Cancel"])
            return {"status": "ok", "clicked": ok, "button": btn}

    try:
        return jsonify(run_coro(flow(), timeout=18))
    except Exception as e:
        log_live(f"/cancel-task error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == "__main__":
    ensure_authorized_sync()
    t = threading.Thread(target=run_telethon, daemon=True)
    t.start()
    for _ in range(30):
        if loop.is_running():
            break
        time.sleep(0.1)
    type_text("Flask bridge listening on http://127.0.0.1:5000", color=CYAN, delay=0.012)
    print(f"{GRAY}{'─' * 42}{RESET}\n", flush=True)
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
