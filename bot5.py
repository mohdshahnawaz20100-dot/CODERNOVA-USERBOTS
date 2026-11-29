"""Platform search helper: returns official/public search pages, not unauthorized downloads."""
from telethon import events
from urllib.parse import quote_plus

def register_media_search(client, account_id, db, save_callback):
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jforward$"))
    async def forward_media(event):
        if not event.is_reply:
            await event.reply('Telegram video/media par reply karke `.jforward` bhejo.')
            return
        msg = await event.get_reply_message()
        if not msg or not msg.media:
            await event.reply('Replied message mein media nahi mila.')
            return
        try:
            await client.send_file(event.chat_id, msg.media, caption='📹 Shared media', reply_to=event.id)
        except Exception as exc:
            await event.reply('Media share nahi ho saka: ' + str(exc)[:160])

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jsearch\s+(.+)$"))
    async def search(event):
        q=event.pattern_match.group(1).strip()
        enc=quote_plus(q)
        text=(f"🔎 **Search results for:** {q}\n\n"
              f"▶️ YouTube: https://www.youtube.com/results?search_query={enc}\n"
              f"📸 Instagram: https://www.instagram.com/explore/search/keyword/?q={enc}\n"
              f"✈️ Telegram public search: https://t.me/s/{enc}\n\n"
              "Platform access and indexing vary. Only public/accessible results appear. Jarvis does not bypass platform restrictions or download protected videos. Reply to an already available Telegram video with `.jforward` to send it onward.")
        await event.reply(text, link_preview=True)
