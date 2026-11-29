"""Simple persistent notes and AI summaries."""
from telethon import events
import time

def register_personal_tools(client, account_id, db, save_callback, ask_ai):
    data=db.setdefault("jarvis_personal",{})
    data.setdefault("notes",[])
    async def save():
        try:
            r=save_callback()
            if hasattr(r,"__await__"): await r
        except Exception: pass

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jnote\s+(.+)$"))
    async def note_add(event):
        text=event.pattern_match.group(1).strip()
        data["notes"].append({"text":text[:1000],"time":int(time.time())})
        data["notes"]=data["notes"][-100:]
        await save(); await event.reply("📝 Note saved.")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jnotes$"))
    async def notes(event):
        items=data.get("notes",[])
        await event.reply("📝 **Your notes**\n"+("\n".join(f"{i+1}. {x['text']}" for i,x in enumerate(items[-20:])) or "No notes saved."))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jsummary$"))
    async def summary(event):
        if not event.is_reply:
            await event.reply("Kisi message par reply karke `.jsummary` bhejo."); return
        msg=await event.get_reply_message()
        text=msg.raw_text or ""
        if not text: await event.reply("Replied message mein readable text nahi."); return
        try: await event.reply(await ask_ai("Summarize this in Hinglish, preserving key facts:\n"+text[:12000]))
        except Exception as e: await event.reply("Summary failed: "+str(e)[:180])
