"""Jarvis chat-scope controls. Owner commands are sent from the connected account."""
import re, logging
from telethon import events
log=logging.getLogger("JARVIS.CHAT")

def register_chat_control(client, account_id, db, save_callback, ask_ai):
    state=db.setdefault("jarvis_chat_control", {})
    state.setdefault("global", True)
    state.setdefault("all_dm", False)
    state.setdefault("all_groups", False)
    state.setdefault("paused", False)
    state.setdefault("chats", {})  # chat_id -> {"enabled": bool, "kind": "dm|group"}
    owner=int(account_id)

    async def save():
        try:
            result=save_callback()
            if hasattr(result,"__await__"): await result
        except Exception: log.exception("Could not persist chat settings")

    def owner_event(e):
        return bool(e.out and (e.sender_id==owner or e.chat_id==owner))

    def active_for(chat_id, is_group):
        jarvis_state = db.get("jarvis", {})
        if not jarvis_state.get("active", True): return False
        if state.get("paused") or not state.get("global", True): return False
        item=state.get("chats",{}).get(str(chat_id))
        if item is not None: return bool(item.get("enabled"))
        return bool(state.get("all_groups" if is_group else "all_dm"))

    @client.on(events.NewMessage(outgoing=True))
    async def natural_controls(event):
        if not owner_event(event): return
        raw=(event.raw_text or "").strip()
        low=raw.lower()
        chat_id=str(event.chat_id)
        if not low.startswith("jarvis"): return
        # Commands operate on current chat, except explicit global/all scopes.
        target=chat_id  # Per-chat overrides must use the same key as incoming chat_id.
        try:
            if re.search(r"\b(sab jagah|everywhere)\b.*\b(chup|band|pause)\b|\b(chup|band)\b.*\b(sab jagah|everywhere)\b",low):
                state["paused"]=True; await save(); await event.reply("🔇 Jarvis sab chats mein pause ho gaya."); return
            if re.search(r"\b(active|resume|wapas chalu)\b",low):
                state["paused"]=False; state["global"]=True; await save(); await event.reply("🟢 Jarvis resume ho gaya."); return
            if "sabke dm" in low or "sabhi dm" in low or "sab dm" in low:
                state["all_dm"]=not any(x in low for x in ("mat ","band","chup","off"))
                await save(); await event.reply("DM auto-reply "+("ON" if state["all_dm"] else "OFF")); return
            if "sab gc" in low or "sabhi gc" in low or "sab groups" in low:
                state["all_groups"]=not any(x in low for x in ("mat ","band","chup","off"))
                await save(); await event.reply("Group auto-reply "+("ON" if state["all_groups"] else "OFF")); return
            if "is gc" in low or "is group" in low or "is chat" in low or "iske dm" in low or "is dm" in low:
                enabled=not any(x in low for x in ("mat ","band","chup","off"))
                state["chats"][target]={"enabled":enabled,"kind":"group" if event.is_group else "dm"}
                await save(); await event.reply(f"Is chat/contact ke liye Jarvis {'ON' if enabled else 'OFF'}."); return
            if "chup" in low or "band" in low:
                state["paused"]=True; await save(); await event.reply("🔇 Jarvis pause hai."); return
        except Exception as exc:
            log.exception("Natural control failed"); await event.reply("Control error: "+str(exc)[:150])

    @client.on(events.NewMessage(incoming=True))
    async def scoped_auto_reply(event):
        if not event.raw_text or event.raw_text.startswith("."): return
        if event.sender_id==owner: return
        if re.match(r"(?i)^jarvis\b", event.raw_text.strip()): return  # handled by the main wake-phrase handler
        if not active_for(event.chat_id, event.is_group): return
        # In groups only answer when explicitly addressed or replied to by the user.
        if event.is_group:
            me=await client.get_me()
            mentioned=bool(me and me.username and ("@"+me.username.lower()) in event.raw_text.lower())
            replied=False
            if event.is_reply:
                try:
                    msg=await event.get_reply_message()
                    replied=bool(msg and msg.out)
                except Exception: pass
            if not (mentioned or replied or re.match(r"(?i)^jarvis\b",event.raw_text.strip())): return
        prompt=event.raw_text.strip()
        if re.match(r"(?i)^jarvis\b",prompt): prompt=re.sub(r"(?i)^jarvis\s*[:,]?\s*","",prompt)
        try:
            answer=await ask_ai(prompt)
            await event.reply(answer[:3900], link_preview=False)
        except Exception as exc: log.warning("Auto reply failed: %s",exc)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jchat(?:\s+(.*))?$"))
    async def jchat_cmd(event):
        if not owner_event(event): return
        arg=(event.pattern_match.group(1) or "status").strip().lower()
        if arg=="pause": state["paused"]=True
        elif arg=="resume": state["paused"]=False; state["global"]=True
        elif arg=="global on": state["global"]=True
        elif arg=="global off": state["global"]=False
        elif arg in ("all-dm on","all-dm off"): state["all_dm"]=arg.endswith("on")
        elif arg in ("all-groups on","all-groups off"): state["all_groups"]=arg.endswith("on")
        elif arg in ("this on","this off"):
            state["chats"][str(event.chat_id)]={"enabled":arg.endswith("on"),"kind":"group" if event.is_group else "dm"}
        elif arg=="status":
            await event.reply("**Jarvis Chat Status**\n"+f"Global: {state['global']}\nPaused: {state['paused']}\nAll DMs: {state['all_dm']}\nAll groups: {state['all_groups']}\nOverrides: {len(state['chats'])}")
            return
        else:
            await event.reply("Usage: `.jchat status|pause|resume|global on/off|all-dm on/off|all-groups on/off|this on/off`"); return
        await save(); await event.reply("✅ Chat settings updated.")
