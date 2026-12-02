#!/usr/bin/env python3
"""Command panel, manual giveaway/vote tracking and group abuse alerts."""
import asyncio
import re
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
from telethon import events, Button

IST = ZoneInfo("Asia/Kolkata")

PANEL = {
    "basic": (
        "🔹 **BASIC COMMANDS**\n"
        "• `/Shahnawaz` — main control panel\n"
        "• `/Panel` — open command panel\n"
        "• `/Help` — command help\n"
        "• `.alive` — bot status\n"
        "• `.profile` — account profile\n"
        "• `.id` — current chat/user ID\n\n"
        "Example: `/Panel`"
    ),
    "userbot": (
        "👤 **USERBOT COMMANDS**\n"
        "All legacy commands from the original bot.py remain available.\n"
        "The command list with examples is shown below this section.\n"
        "Examples:\n"
        "• `.schedule 2026-12-05 10:00 AM @username Hello`\n"
        "• `.schedules` — pending schedules\n"
        "• `.cancelschedule ID` — cancel a schedule\n"
        "• `.alive` — status"
    ),
    "jarvis": (
        "🤖 **JARVIS AI**\n"
        "• `/Jarvis <question>` — chat with AI\n"
        "• `Jarvis <question>` — wake phrase\n"
        "• `/Jarcancel` — show pending Jarvis tasks\n"
        "• `/Jarcancel ID` — cancel a Jarvis task\n"
        "• `/Jarvisquiz 20 Biology Chapter Name` — 20-question quiz\n"
        "• `.jgrant USER_ID basic|quiz|pdf|voice|full` — grant access\n"
        "• `.jrevoke USER_ID` — revoke access\n\n"
        "Example: `/Jarvis Explain Newton's laws`"
    ),
    "scheduler": (
        "⏰ **SCHEDULER**\n"
        "Natural-language examples:\n"
        "• `Jarvis, kal 2:03 PM par reminder dena.`\n"
        "• `Jarvis, @username ko kal raat 8 baje DM karna.`\n"
        "• `Jarvis, https://t.me/channel/123 par kal raat 8 baje comment karna.`\n"
        "• `Jarvis, 5 December ko 10 AM par task schedule karna.`\n"
        "After the request, send the exact message/comment text and press Confirm.\n"
        "• `.schedules` — list\n"
        "• `.cancelschedule ID` — cancel legacy schedule\n"
        "• `/Jarcancel` — list/cancel Jarvis schedules\n\n"
        "Timezone: Asia/Kolkata (IST). Telegram delivery may be delayed by network/API latency."
    ),
    "abuse": (
        "🛡️ **ABUSE DETECTION**\n"
        "• `.jmonitor status` — settings\n"
        "• `.jmonitor abuse on` — enable alerts\n"
        "• `.jmonitor abuse off` — disable alerts\n"
        "• `.jmonitor group-only on/off` — group filter\n\n"
        "Abuse detection runs only in groups where the connected account has admin permission. "
        "It uses keywords, so false positives and missed messages are possible."
    ),
    "giveaway": (
        "🎁 **GIVEAWAY & VOTE MANAGER**\n"
        "• `.giveaway add LINK [title]` — save a competition\n"
        "• `.giveaway target ID 90` — set vote target\n"
        "• `.giveaway deadline ID 2026-12-05 10:00` — deadline (IST)\n"
        "• `.giveaway progress ID 25` — update current vote count\n"
        "• `.giveaways` — list saved competitions\n"
        "• `.giveaway notify on/off` — progress/deadline alerts\n"
        "• `.giveaway delete ID` — remove entry\n\n"
        "Votes are entered manually. The bot does not cast votes or manipulate polls."
    ),
    "islamic": (
        "🕌 **ISLAMIC COMMANDS**\n"
        "• `.quran 2:255` — Quran Arabic + English translation\n"
        "• `.jislam <question>` — search imported sources and ask AI\n"
        "• `.jislam_import hadith Book/page` — reply to searchable PDF/TXT\n"
        "• `.jislam_sources` — list imported sources\n"
        "• `.jislam_attest ID Book/edition/page` — record owner attestation\n\n"
        "Uploaded sources are not independently verified by the bot. Check citations with trusted editions/scholars."
    ),
    "quiz": (
        "📚 **PDF & QUIZ**\n"
        "• `/Jarvisquiz 20 Biology Chapter Name` — generate 20 MCQs\n"
        "• `.jquiz Biology: Cell 5` — generate 5 MCQs\n"
        "• Reply to a searchable PDF/document with `.jread`\n"
        "• Reply to a voice note with `.jtranscribe`\n"
        "• `.jspeak text` — text-to-speech\n"
        "AI-generated quiz answers should be checked against your textbook."
    ),
    "help": (
        "❔ **COMMAND HELP**\n"
        "• `/Shahnawaz` — main panel\n"
        "• `/Panel` — panel shortcut\n"
        "• `/Help` — this help\n"
        "• `.help` — legacy userbot command list\n"
        "Open a category button for commands, explanations and examples."
    )
}

BUTTONS = [
    ("🔹 Basic Commands", "basic"),
    ("👤 Userbot Commands", "userbot"),
    ("🤖 Jarvis AI", "jarvis"),
    ("⏰ Scheduler", "scheduler"),
    ("🛡️ Abuse Detection", "abuse"),
    ("🎁 Giveaway Manager", "giveaway"),
    ("🕌 Islamic Commands", "islamic"),
    ("📚 PDF & Quiz", "quiz"),
    ("❔ Command Help", "help"),
]


LEGACY_COMMANDS = ['ss', 'vanish', 'notes', 'remind', 'reminders', 'cancelreminder', 'afk', 'stats', 'privacy', 'mycommands', 'health', 'cleanup', 'backup', 'exportdata', 'restore', 'cancelall', 'dmaudit', 'help', 'alive', 'profile', 'id', 'info', 'ai', 'aireply', 'save', 'saveaudio', 'savemsg', 'savechannel', 'clone', 'reclone', 'cloneall', 'recloneall', 'saveprofile', 'restoreprofile', 'ghost', 'unghost', 'ghostall', 'unghostall', 'admins', 'addadmin', 'deladmin', 'mute', 'unmute', 'gmute', 'gunmute', 'lock', 'unlock', 'ban', 'unban', 'tagall', 'tagall2', 'stoptag', 'raid', 'purge', 'throw', 'stop', 'fastgc', 'autoreact', 'autoreactg', 'autoreply', 'pmguard', 'approve', 'disapprove', 'approvelist', 'blacklist', 'removeblacklist', 'schedule', 'schedulech', 'schedules', 'cancelschedule', 'sync', 'autodel', 'reply', 'sreply', 'rr', 'srr', 'flag', 'sflag', 'hrr', 'shrr', 'spray', 'dspray', 'ping', 'flip', 'dice', 'calc', 'reverse', 'dadjoke', 'stalk', 'allpfp', 'lastmsg', 'lyrics', 'songinfo', 'spotify', 'trending', 'ringtone', 'playlist', 't2i', 'animate', 'spinner', 'loveu', 'loves', 'matrix', 'hearts', 'countdown', 'wave', 'text', 'banner', 'weather', 'news', 'azan', 'play', 'sticker', 'toimg', 'blur', 'img2pdf', 'forecast', 'aqi']

FEATURE_COMMANDS = {
    "basic": [
        ("/Shahnawaz", "Open the main nine-category control panel.", "/Shahnawaz"),
        ("/Panel", "Open the same command panel.", "/Panel"),
        ("/Help", "Show the command help page.", "/Help"),
        (".alive", "Show userbot status and uptime.", ".alive"),
        (".profile", "Show the connected account profile.", ".profile"),
        (".id", "Show the current chat ID or replied user's ID.", ".id"),
    ],
    "jarvis": [
        ("/Jarvis", "Ask Jarvis an AI question.", "/Jarvis Explain photosynthesis"),
        ("Jarvis wake phrase", "Start a natural-language Jarvis request.", "Jarvis, kal 2 PM par reminder dena"),
        ("/Jarcancel", "List pending Jarvis tasks; add an ID to cancel one.", "/Jarcancel"),
        ("/Jarvisquiz", "Create a multiple-choice quiz; count comes first.", "/Jarvisquiz 20 Biology Cell"),
        (".jarvis on/off", "Enable or disable the Jarvis wake phrase.", ".jarvis on"),
        (".jgrant", "Grant a member a Jarvis permission.", ".jgrant 123456789 quiz"),
        (".jrevoke", "Remove a member's Jarvis permissions.", ".jrevoke 123456789"),
        (".jperms", "List delegated Jarvis permissions.", ".jperms"),
        (".aiset auto", "Try configured providers in automatic backup order.", ".aiset auto"),
        (".aiset manual PROVIDER", "Use one selected provider only.", ".aiset manual groq"),
        (".aiset primary PROVIDER", "Set preferred provider for automatic mode.", ".aiset primary openrouter"),
        (".aistatus", "Show configured providers and models without revealing keys.", ".aistatus"),
    ],
    "scheduler": [
        ("Natural DM", "Schedule one DM; preview and confirmation required.", "Jarvis, @username ko kal 8 PM par DM karna"),
        ("Natural comment", "Schedule one comment on an accessible Telegram post; preview and confirmation required.", "Jarvis, https://t.me/channel/123 par kal 8 PM comment karna"),
        ("Natural reminder", "Schedule a self reminder in Saved Messages.", "Jarvis, kal 2:03 PM par reminder dena"),
        (".schedule", "Schedule a message using date/time/target.", ".schedule 2026-12-05 10:00 AM @username Hello"),
        (".schedulech", "Schedule a channel comment/post using the legacy command.", ".schedulech 2026-12-05 10:00 AM https://t.me/channel/1 Hello"),
        (".schedules", "List pending scheduled messages.", ".schedules"),
        (".cancelschedule", "Cancel a legacy scheduled message by ID.", ".cancelschedule ID"),
    ],
    "abuse": [
        (".jmonitor status", "Show abuse-monitor settings.", ".jmonitor status"),
        (".jmonitor abuse on", "Enable keyword alerts in groups where this account is admin.", ".jmonitor abuse on"),
        (".jmonitor abuse off", "Disable abuse alerts.", ".jmonitor abuse off"),
        ("Natural abuse toggle", "Enable alerts in the current admin group.", "Jarvis, is group mein abuse alerts enable karo"),
    ],
    "giveaway": [
        (".giveaway add", "Save a competition link.", ".giveaway add https://example.com/contest My contest"),
        (".giveaway target", "Set the target vote count.", ".giveaway target ID 90"),
        (".giveaway deadline", "Set the deadline in IST.", ".giveaway deadline ID 2026-12-05 10:00"),
        (".giveaway progress", "Manually update current votes and send a progress notification.", ".giveaway progress ID 25"),
        (".giveaways", "List saved competitions and progress.", ".giveaways"),
        (".giveaway notify", "Enable or disable progress/deadline alerts.", ".giveaway notify on"),
        (".giveaway delete", "Delete a saved competition record.", ".giveaway delete ID"),
        ("Natural giveaway setup/update", "Create a giveaway from a link or update the latest saved one; preview and confirmation required.", "Jarvis, giveaway save karo https://example.com/contest target 90 votes deadline 5 December"),
    ],
    "islamic": [
        (".quran", "Look up a Quran ayah in Arabic and English translation.", ".quran 2:255"),
        (".jislam", "Search imported source excerpts and ask a source-conscious question.", ".jislam Hadith about kindness"),
        (".jislam_import", "Import searchable PDF/TXT source text by replying to it.", ".jislam_import hadith Book/page"),
        (".jislam_sources", "List imported Islamic source entries.", ".jislam_sources"),
        (".jislam_attest", "Record the owner's source citation/attestation.", ".jislam_attest ID Book/edition/page"),
    ],
    "quiz": [
        ("/Jarvisquiz", "Generate up to 20 MCQs; count first, then topic.", "/Jarvisquiz 20 Physics Electric Charge and Field"),
        (".jquiz", "Generate an AI quiz from a topic.", ".jquiz Biology: Cell 5"),
        (".jread", "Read and summarize a searchable PDF/document reply.", "Reply to PDF, then .jread"),
        (".jtranscribe", "Transcribe a Telegram voice/audio reply.", "Reply to voice note, then .jtranscribe"),
        (".jspeak", "Convert text to a voice note.", ".jspeak Assalamualaikum"),
    ],
    "userbot": [],
    "help": [
        (".help", "Show the complete legacy userbot help menu.", ".help"),
        ("/Help", "Show the main command help page.", "/Help"),
        ("/Panel", "Open the command panel.", "/Panel"),
    ],
}


def register_modules(client, account_id, db, save_callback):
    owner_id = int(account_id)
    db.setdefault("jarvis_owner_data", {}).setdefault(str(owner_id), {})
    db.setdefault("jarvis_member_data", {})
    giveaway_state = db.setdefault("jarvis_giveaways", {})
    giveaway_state.setdefault("items", [])
    giveaway_state.setdefault("notify", True)
    giveaway_state.setdefault("pending_confirmations", {})
    monitor = db.setdefault("jarvis_monitor", {})
    monitor.setdefault("giveaway_enabled", True)
    monitor.setdefault("abuse_enabled", True)
    monitor.setdefault("group_only", True)
    monitor.setdefault("last_alert", {})
    monitor.setdefault("admin_cache", {})

    async def save():
        try:
            result = save_callback()
            if hasattr(result, "__await__"):
                await result
        except Exception:
            pass

    def is_owner(uid):
        return int(uid or 0) == owner_id

    def is_authorized(uid):
        jar = db.get("jarvis", {})
        if is_owner(uid):
            return True
        grants = jar.get("grants", {}).get(str(uid), [])
        return "full" in grants or "basic" in grants

    def panel_markup():
        rows = []
        row = []
        for label, key in BUTTONS:
            row.append(Button.inline(label, f"shpanel:{key}".encode()))
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        return rows

    @client.on(events.NewMessage(pattern=r"(?i)^/(?:Shahnawaz|Panel)$", outgoing=True))
    async def open_panel(event):
        if not is_authorized(event.sender_id):
            await event.reply("⛔ Is userbot panel ka access sirf authorized account ko hai.")
            return
        await event.reply(
            "⚡ **SHAHNAWAZ BOT — MAIN CONTROL PANEL**\n"
            "Category select karo. Har section mein commands, explanation aur example hain.",
            buttons=panel_markup(),
            parse_mode="markdown"
        )

    @client.on(events.NewMessage(pattern=r"(?i)^/Help$", outgoing=True))
    async def help_command(event):
        if not is_authorized(event.sender_id):
            await event.reply("⛔ Is help panel ka access nahi hai.")
            return
        await event.reply(PANEL["help"], buttons=panel_markup(), parse_mode="markdown")

    @client.on(events.NewMessage(pattern=r"^\.jpanel$", outgoing=True))
    async def legacy_panel(event):
        if not is_authorized(event.sender_id):
            await event.reply("⛔ Is userbot panel ka access sirf authorized account ko hai.")
            return
        await event.reply("⚡ **SHAHNAWAZ BOT PANEL**", buttons=panel_markup(), parse_mode="markdown")

    def commands_for(category):
        if category == "userbot":
            return [(f".{name}", f"Legacy userbot command `.{name}`. Exact arguments and detailed help are available with `.help`.", f".{name}") for name in LEGACY_COMMANDS]
        return FEATURE_COMMANDS.get(category, [])

    async def show_category(event, category, page=0):
        body = PANEL.get(category)
        if not body:
            await event.answer("Unknown panel section", alert=True)
            return
        commands = commands_for(category)
        # Commands are plain readable text; category and navigation buttons remain.
        page_size = 10
        pages = max(1, (len(commands) + page_size - 1) // page_size)
        page = max(0, min(int(page), pages - 1))
        start = page * page_size
        selected = commands[start:start + page_size]
        lines = []
        for label, explanation, example in selected:
            lines.append(f"• **{label}** — {explanation}\n  Example: `{example}`")
        command_text = "\n\n".join(lines) if lines else "Is section mein abhi koi command listed nahi hai."
        nav = []
        if page > 0:
            nav.append(Button.inline("⬅️ Prev", f"shpanel:{category}:{page-1}".encode()))
        if page + 1 < pages:
            nav.append(Button.inline("Next ➡️", f"shpanel:{category}:{page+1}".encode()))
        rows = [nav] if nav else []
        rows.append([Button.inline("🏠 Main Panel", b"shpanel:home")])
        message = body + f"\n\n**COMMAND LIST — page {page+1}/{pages}**\n\n" + command_text
        await event.edit(message[:3900], buttons=rows, parse_mode="markdown")

    @client.on(events.CallbackQuery(pattern=rb"^shpanel:"))
    async def panel_callback(event):
        if not is_authorized(event.sender_id):
            await event.answer("Access denied", alert=True)
            return
        parts = event.data.decode().split(":")
        key = parts[1]
        if key == "home":
            await event.answer()
            await event.edit(
                "⚡ **SHAHNAWAZ BOT — MAIN CONTROL PANEL**",
                buttons=panel_markup(),
                parse_mode="markdown"
            )
            return
        page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        await event.answer()
        await show_category(event, key, page)

    @client.on(events.CallbackQuery(pattern=rb"^shcmd:"))
    async def command_detail(event):
        if not is_authorized(event.sender_id):
            await event.answer("Access denied", alert=True)
            return
        parts = event.data.decode().split(":")
        if len(parts) != 3:
            await event.answer("Invalid command detail", alert=True)
            return
        category, index_text = parts[1], parts[2]
        try:
            index = int(index_text)
            commands = commands_for(category)
            label, explanation, example = commands[index]
        except Exception:
            await event.answer("Command not found", alert=True)
            return
        await event.answer()
        await event.edit(
            f"**{label}**\\n\\n{explanation}\\n\\n**Example:** `{example}`",
            buttons=[
                [Button.inline("⬅️ Back to category", f"shpanel:{category}:{index//18}".encode())],
                [Button.inline("🏠 Main Panel", b"shpanel:home")]
            ],
            parse_mode="markdown"
        )

    async def bot_is_admin(chat_id):
        now = time.time()
        cached = monitor["admin_cache"].get(str(chat_id))
        if cached and now - cached.get("checked", 0) < 300:
            return bool(cached.get("admin"))
        ok = False
        try:
            permissions = await client.get_permissions(chat_id, "me")
            ok = bool(
                getattr(permissions, "is_admin", False)
                or getattr(permissions, "is_creator", False)
                or getattr(permissions, "admin_rights", None)
            )
        except Exception:
            ok = False
        monitor["admin_cache"][str(chat_id)] = {"admin": ok, "checked": now}
        return ok

    async def send_owner_alert(text):
        try:
            await client.send_message(owner_id, text)
        except Exception:
            # A userbot can still surface an alert in Saved Messages if a private self-chat is available.
            try:
                await client.send_message("me", text)
            except Exception:
                pass

    async def abuse_alert(event):
        key = f"abuse:{event.chat_id}:{event.sender_id}"
        now = time.time()
        if now - float(monitor["last_alert"].get(key, 0)) < 300:
            return
        monitor["last_alert"][key] = now
        chat = await event.get_chat()
        sender = await event.get_sender()
        chat_name = getattr(chat, "title", None) or str(event.chat_id)
        sender_name = " ".join(filter(None, [
            getattr(sender, "first_name", ""), getattr(sender, "last_name", "")
        ])) or str(event.sender_id)
        await send_owner_alert(
            f"🛡️ **Abuse alert**\nGroup: {chat_name}\n"
            f"Sender: {sender_name} (`{event.sender_id}`)\n"
            f"Message: {(event.raw_text or '')[:500]}"
        )
        await save()

    ABUSE_TERMS = (
        "madarchod", "bhenchod", "behenchod", "chutiya", "gaand", "gandu",
        "harami", "bsdk", "mc ", "bc ", "fuck", "fucking", "bitch", "asshole"
    )

    @client.on(events.NewMessage(incoming=True))
    async def monitor_incoming(event):
        if not event.is_group or not event.raw_text:
            return
        if not monitor.get("abuse_enabled", True):
            return
        if monitor.get("group_only", True) and not event.is_group:
            return
        # Do not run group monitoring unless the connected account has admin rights there.
        if not await bot_is_admin(event.chat_id):
            return
        low = f" {(event.raw_text or '').lower()} "
        if any(term in low for term in ABUSE_TERMS):
            await abuse_alert(event)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jmonitor(?:\s+(.*))?$"))
    async def monitor_settings(event):
        if not is_owner(event.sender_id):
            return
        arg = (event.pattern_match.group(1) or "status").strip().lower()
        if arg == "status":
            await event.reply(
                "**Abuse Monitor**\n"
                f"Enabled: {monitor['abuse_enabled']}\n"
                "Admin groups only: True\n"
                "Commands: `.jmonitor abuse on/off`"
            )
            return
        parts = arg.split()
        if len(parts) == 2 and parts[0] == "abuse" and parts[1] in ("on", "off"):
            if parts[1] == "on" and event.is_group and not await bot_is_admin(event.chat_id):
                await event.reply("⚠️ Is group mein connected account admin nahi hai; abuse monitor enable nahi hua.")
                return
            monitor["abuse_enabled"] = parts[1] == "on"
            await save()
            await event.reply("✅ Abuse alerts " + parts[1].upper())
            return
        if len(parts) == 2 and parts[0] == "group-only" and parts[1] in ("on", "off"):
            monitor["group_only"] = parts[1] == "on"
            await save()
            await event.reply("✅ Group-only setting updated.")
            return
        await event.reply("Usage: `.jmonitor status|abuse on/off|group-only on/off`")

    @client.on(events.NewMessage(outgoing=True))
    async def natural_abuse_control(event):
        raw = (event.raw_text or "").strip().lower()
        if not is_owner(event.sender_id) or not raw.startswith("jarvis"):
            return
        if "abuse" not in raw or not ("alert" in raw or "monitor" in raw):
            return
        if not event.is_group:
            await event.reply("Abuse alerts ko us group ke andar se enable karo.")
            return
        if "enable" in raw or "on karo" in raw or "chalu" in raw:
            if not await bot_is_admin(event.chat_id):
                await event.reply("⚠️ Is group mein connected account admin nahi hai.")
                return
            monitor["abuse_enabled"] = True
            await save()
            await event.reply("✅ Is admin group mein abuse alerts enable ho gaye.")
            event.stop_propagation()
        elif "disable" in raw or "off karo" in raw or "band" in raw:
            monitor["abuse_enabled"] = False
            await save()
            await event.reply("✅ Abuse alerts disable ho gaye.")
            event.stop_propagation()

    # Giveaway records are separate from the member permission records.
    async def find_giveaway(identifier):
        return next((x for x in giveaway_state["items"] if str(x["id"]).startswith(identifier)), None)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.giveaway(?:\s+(.*))?$"))
    async def giveaway_command(event):
        if not is_owner(event.sender_id):
            return
        arg = (event.pattern_match.group(1) or "").strip()
        if not arg or arg == "help":
            await event.reply(
                "**Giveaway Manager**\n"
                "`.giveaway add LINK [title]`\n"
                "`.giveaway target ID VOTES`\n"
                "`.giveaway deadline ID YYYY-MM-DD HH:MM`\n"
                "`.giveaway progress ID CURRENT_VOTES`\n"
                "`.giveaway notify on/off`\n"
                "`.giveaway delete ID`\n"
                "`.giveaways`"
            )
            return
        parts = arg.split()
        action = parts[0].lower()
        if action == "add":
            if len(parts) < 2:
                await event.reply("Usage: `.giveaway add https://example.com/contest My contest`")
                return
            link = parts[1]
            parsed = urlparse(link)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                await event.reply("Valid http/https competition link do.")
                return
            title = " ".join(parts[2:])[:100] or parsed.netloc
            item = {
                "id": uuid.uuid4().hex[:8],
                "link": link,
                "title": title,
                "target": 0,
                "current": 0,
                "deadline_ts": None,
                "deadline_text": "Not set",
                "created_at": time.time(),
                "reminded": []
            }
            giveaway_state["items"].append(item)
            giveaway_state["items"] = giveaway_state["items"][-100:]
            await save()
            await event.reply(f"✅ Competition saved.\nID: `{item['id']}`\nTitle: {title}\nTarget/deadline ab set kar sakte ho.")
            return
        if action == "target":
            if len(parts) != 3 or not parts[2].isdigit():
                await event.reply("Usage: `.giveaway target ID 90`")
                return
            item = await find_giveaway(parts[1])
            if not item:
                await event.reply("Competition ID nahi mila.")
                return
            item["target"] = int(parts[2])
            await save()
            await event.reply(f"🎯 Target set: {item['target']} votes for `{item['id']}`.")
            return
        if action == "deadline":
            if len(parts) != 4:
                await event.reply("Usage: `.giveaway deadline ID 2026-12-05 10:00`")
                return
            item = await find_giveaway(parts[1])
            if not item:
                await event.reply("Competition ID nahi mila.")
                return
            try:
                due = datetime.strptime(parts[2] + " " + parts[3], "%Y-%m-%d %H:%M").replace(tzinfo=IST)
                if due.timestamp() <= time.time():
                    raise ValueError("Deadline future mein honi chahiye.")
            except Exception as exc:
                await event.reply(f"Date/time error: {str(exc)[:120]}")
                return
            item["deadline_ts"] = due.timestamp()
            item["deadline_text"] = due.strftime("%d %b %Y, %I:%M %p IST")
            await save()
            await event.reply(f"⏰ Deadline set: {item['deadline_text']}.")
            return
        if action == "progress":
            if len(parts) != 3 or not parts[2].isdigit():
                await event.reply("Usage: `.giveaway progress ID CURRENT_VOTES`")
                return
            item = await find_giveaway(parts[1])
            if not item:
                await event.reply("Competition ID nahi mila.")
                return
            item["current"] = int(parts[2])
            await save()
            progress = f"📊 {item['title']}: {item['current']}/{item['target'] or 'target not set'} votes"
            await event.reply(progress)
            if giveaway_state.get("notify", True):
                await send_owner_alert("🎁 Giveaway progress update\n" + progress + "\n" + item["link"])
            if item["target"] and item["current"] >= item["target"]:
                await send_owner_alert(f"🏁 Vote target reached for {item['title']} ({item['current']}/{item['target']}).")
            return
        if action == "notify":
            if len(parts) != 2 or parts[1] not in ("on", "off"):
                await event.reply("Usage: `.giveaway notify on/off`")
                return
            giveaway_state["notify"] = parts[1] == "on"
            await save()
            await event.reply("✅ Giveaway notifications " + parts[1].upper())
            return
        if action == "delete":
            if len(parts) != 2:
                await event.reply("Usage: `.giveaway delete ID`")
                return
            item = await find_giveaway(parts[1])
            if not item:
                await event.reply("Competition ID nahi mila.")
                return
            giveaway_state["items"].remove(item)
            await save()
            await event.reply("🗑️ Competition entry deleted.")
            return
        await event.reply("Unknown action. `.giveaway help` bhejo.")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.giveaways$"))
    async def giveaway_list(event):
        if not is_owner(event.sender_id):
            return
        items = giveaway_state["items"]
        if not items:
            await event.reply("🎁 Koi competition saved nahi hai.")
            return
        lines = []
        for item in items[-20:]:
            deadline = item.get("deadline_text", "Not set")
            target = item.get("target") or "Not set"
            lines.append(
                f"• `{item['id']}` {item['title']}\n"
                f"  Votes: {item.get('current', 0)}/{target} | Deadline: {deadline}\n"
                f"  {item['link']}"
            )
        await event.reply("🎁 **Saved competitions**\n" + "\n".join(lines))

    # Natural-language giveaway create/update. Every change is previewed and confirmed.
    @client.on(events.NewMessage(outgoing=True))
    async def natural_giveaway_update(event):
        raw = (event.raw_text or "").strip()
        low = raw.lower()
        if not is_owner(event.sender_id) or not low.startswith("jarvis"):
            return
        if not any(word in low for word in ("giveaway", "competition", "contest", "vote target")):
            return

        target_match = re.search(r"\b(?:target\s*)?(\d+)\s*votes?\b", low)
        link_match = re.search(r"https?://[^\s]+", raw)
        date_match = re.search(r"\b(\d{1,2})\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b", low)
        changes = {}
        is_new = bool(link_match)
        if is_new:
            link = link_match.group(0).rstrip('.,)')
            parsed = urlparse(link)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                await event.reply("Valid giveaway/competition link bhejo.")
                event.stop_propagation()
                return
            changes["new_item"] = {
                "id": uuid.uuid4().hex[:8], "link": link,
                "title": parsed.netloc, "target": 0, "current": 0,
                "deadline_ts": None, "deadline_text": "Not set",
                "created_at": time.time(), "reminded": []
            }
            # Optional title can be supplied after the link using 'title ...'.
            title_match = re.search(r"\btitle\s+(.+?)(?=\btarget\b|\bdeadline\b|$)", raw, re.I)
            if title_match:
                changes["new_item"]["title"] = title_match.group(1).strip(" .,:;")[:100]
        elif not giveaway_state["items"]:
            await event.reply("Pehle giveaway link bhejo, jaise: Jarvis, is giveaway ko save karo https://example.com/contest")
            event.stop_propagation()
            return

        if target_match:
            changes["target"] = int(target_match.group(1))
        if date_match:
            day = int(date_match.group(1))
            month_name = date_match.group(2)
            month = datetime.strptime(month_name, "%B").month
            now = datetime.now(IST)
            year = now.year
            due_date = datetime(year, month, day, tzinfo=IST)
            if due_date.date() < now.date():
                year += 1
                due_date = datetime(year, month, day, tzinfo=IST)
            tm = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b(\d{1,2})\s+baj(?:kar|e)?(?:\s+(\d{1,2})\s*(?:minute|min)?)?\b", low)
            if tm:
                hour_raw = int(tm.group(1) or tm.group(4))
                mi = int(tm.group(2) or tm.group(5) or 0)
                ap = (tm.group(3) or '').lower()
                if not ap:
                    if re.search(r"\b(raat|shaam|evening|night)\b", low): ap = "pm"
                    elif re.search(r"\b(subah|morning)\b", low): ap = "am"
                if ap:
                    h = hour_raw % 12 + (12 if ap == "pm" else 0)
                    due_date = due_date.replace(hour=h, minute=mi)
                else:
                    due_date = due_date.replace(hour=23, minute=59)
            else:
                due_date = due_date.replace(hour=23, minute=59)
            changes["deadline_ts"] = due_date.timestamp()
            changes["deadline_text"] = due_date.strftime("%d %b %Y, %I:%M %p IST")

        if not changes:
            await event.reply("Giveaway ke liye link, target votes, ya deadline batao.")
            event.stop_propagation()
            return
        if is_new and "new_item" in changes:
            item = changes["new_item"]
            if "target" in changes: item["target"] = changes.pop("target")
            if "deadline_ts" in changes:
                item["deadline_ts"] = changes.pop("deadline_ts")
                item["deadline_text"] = changes.pop("deadline_text")
            pending_data = {"create": True, "item": item}
        else:
            item = giveaway_state["items"][-1]
            pending_data = {"create": False, "item_id": item["id"], "changes": changes}

        token = uuid.uuid4().hex[:10]
        giveaway_state["pending_confirmations"][token] = pending_data
        await save()
        preview = "🔎 **Confirm giveaway setup**\n"
        if pending_data.get("create"):
            preview += f"New giveaway: {item['title']}\nLink: {item['link']}\n"
            if item.get("target"): preview += f"Target: {item['target']} votes\n"
            preview += f"Deadline: {item.get('deadline_text', 'Not set')}\n"
        else:
            preview += f"Competition: {item['title']}\n"
            if "target" in changes: preview += f"Target: {changes['target']} votes\n"
            if "deadline_text" in changes: preview += f"Deadline: {changes['deadline_text']}\n"
        await event.reply(
            preview + "\nConfirm karne par hi save hoga.",
            buttons=[[Button.inline("✅ Confirm", f"gvc:yes:{token}".encode()),
                      Button.inline("❌ Cancel", f"gvc:no:{token}".encode())]]
        )
        event.stop_propagation()

    @client.on(events.CallbackQuery(pattern=rb"^gvc:(yes|no):([0-9a-f]+)$"))
    async def confirm_giveaway_update(event):
        if not is_owner(event.sender_id):
            await event.answer("Owner only", alert=True)
            return
        action = event.pattern_match.group(1).decode()
        token = event.pattern_match.group(2).decode()
        pending = giveaway_state["pending_confirmations"].pop(token, None)
        if not pending:
            await event.answer("Confirmation expired", alert=True)
            return
        if action == "no":
            await save()
            await event.edit("❎ Giveaway setup/update cancelled.")
            return
        if pending.get("create"):
            giveaway_state["items"].append(pending["item"])
            giveaway_state["items"] = giveaway_state["items"][-100:]
            created = pending["item"]
            await save()
            await event.edit(f"✅ Giveaway saved! ID: `{created['id']}`\n{created['title']}\nTarget: {created['target']} votes\nDeadline: {created['deadline_text']}")
            return
        item = await find_giveaway(pending["item_id"])
        if not item:
            await event.answer("Competition no longer exists", alert=True)
            return
        item.update(pending["changes"])
        await save()
        await event.edit("✅ Giveaway target/deadline updated.")

    async def deadline_watch():
        while True:
            try:
                if giveaway_state.get("notify", True):
                    now = time.time()
                    for item in giveaway_state["items"]:
                        deadline = item.get("deadline_ts")
                        if not deadline:
                            continue
                        remaining = deadline - now
                        reminded = item.setdefault("reminded", [])
                        for seconds, label in ((24 * 3600, "24-hour"), (3600, "1-hour")):
                            if 0 < remaining <= seconds and label not in reminded:
                                await send_owner_alert(
                                    f"⏰ {label} giveaway deadline reminder\n"
                                    f"{item['title']}\nDeadline: {item.get('deadline_text')}\n{item['link']}"
                                )
                                reminded.append(label)
                    await save()
            except Exception:
                pass
            await asyncio.sleep(60)

    # Keep one background deadline watcher per registered account.
    watcher_key = "_giveaway_watcher_started"
    if not db.get(watcher_key):
        db[watcher_key] = True
        asyncio.create_task(deadline_watch())
