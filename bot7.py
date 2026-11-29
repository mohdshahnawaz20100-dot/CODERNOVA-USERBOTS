"""Giveaway and group-safety alerts for the same connected Telethon userbot.
Alerts are private to OWNER_ID. This is keyword-based triage, not perfect moderation.
"""
import os, re, time, logging
from telethon import events
log = logging.getLogger('JARVIS.MONITOR')
OWNER_ID = int(os.getenv('OWNER_ID', '0') or 0)

GIVEAWAY_TERMS = (
    'giveaway', 'give away', 'give-away', 'win a', 'winner', 'lucky draw',
    'contest', 'free gift', 'free iphone', 'join to win', 'participate to win',
    'airdrop', 'giveaway alert', 'share and win'
)
# Basic detection only; maintain this list carefully to reduce false positives.
ABUSE_TERMS = (
    'madarchod', 'bhenchod', 'behenchod', 'chutiya', 'gaand', 'gandu',
    'harami', 'bsdk', 'mc ', 'bc ', 'fuck', 'fucking', 'bitch', 'asshole'
)

def register_monitor(client, account_id, db, save_callback):
    cfg = db.setdefault('jarvis_monitor', {})
    cfg.setdefault('giveaway_enabled', True)
    cfg.setdefault('abuse_enabled', True)
    cfg.setdefault('group_only', True)
    cfg.setdefault('last_alert', {})

    async def alert(event, kind, snippet):
        if not OWNER_ID:
            return
        key = f"{kind}:{event.chat_id}:{event.sender_id}"
        now = time.time()
        if now - float(cfg['last_alert'].get(key, 0)) < 300:
            return
        cfg['last_alert'][key] = now
        try:
            chat = await event.get_chat()
            sender = await event.get_sender()
            chat_name = getattr(chat, 'title', None) or getattr(chat, 'username', None) or str(event.chat_id)
            sender_name = ' '.join(filter(None, [getattr(sender, 'first_name', ''), getattr(sender, 'last_name', '')])) or str(event.sender_id)
            link = ''
            username = getattr(chat, 'username', None)
            if username:
                link = f"\nMessage: https://t.me/{username}/{event.id}"
            elif event.is_group:
                # Telegram private supergroup links require the chat's internal ID format.
                raw = str(event.chat_id)
                if raw.startswith('-100'):
                    link = f"\nMessage: https://t.me/c/{raw[4:]}/{event.id}"
            await client.send_message(OWNER_ID,
                f"🔔 **Jarvis {kind} alert**\nGroup: {chat_name}\nSender: {sender_name} (`{event.sender_id}`)\n"
                f"Time: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))}\n"
                f"Message: {snippet[:500]}{link}")
        except Exception:
            log.exception('Could not send monitor alert')

    @client.on(events.NewMessage(incoming=True))
    async def monitor_message(event):
        if event.sender_id == account_id or not event.raw_text:
            return
        if cfg.get('group_only', True) and not event.is_group:
            return
        text = event.raw_text.lower()
        if cfg.get('giveaway_enabled'):
            has_term = any(term in text for term in GIVEAWAY_TERMS)
            has_link = bool(re.search(r'https?://|t\.me/', text))
            if has_term and has_link:
                await alert(event, 'GIVEAWAY / CONTEST', event.raw_text)
        if cfg.get('abuse_enabled'):
            padded = f' {text} '
            hit = next((term for term in ABUSE_TERMS if term in padded), None)
            if hit:
                await alert(event, 'ABUSE / PROFANITY', event.raw_text)

    @client.on(events.NewMessage(outgoing=True, pattern=r'^\.jmonitor(?:\s+(.*))?$'))
    async def monitor_settings(event):
        if OWNER_ID and event.sender_id != OWNER_ID:
            return
        arg = (event.pattern_match.group(1) or 'status').strip().lower()
        if arg == 'status':
            await event.reply('**Jarvis Monitor**\n'
                f"Giveaway alerts: {cfg['giveaway_enabled']}\nAbuse alerts: {cfg['abuse_enabled']}\n"
                f"Group only: {cfg['group_only']}\n\n"
                'Use `.jmonitor giveaway on/off`, `.jmonitor abuse on/off`, `.jmonitor group-only on/off`.')
            return
        parts = arg.split()
        if len(parts) == 2 and parts[0] in ('giveaway', 'abuse') and parts[1] in ('on', 'off'):
            cfg[parts[0] + '_enabled'] = parts[1] == 'on'
        elif len(parts) == 2 and parts[0] == 'group-only' and parts[1] in ('on', 'off'):
            cfg['group_only'] = parts[1] == 'on'
        else:
            await event.reply('Usage: `.jmonitor status|giveaway on/off|abuse on/off|group-only on/off`'); return
        try:
            result = save_callback()
            if hasattr(result, '__await__'): await result
        except Exception: log.exception('Monitor settings save failed')
        await event.reply('✅ Monitor settings updated.')
