import os
import asyncio
from telethon import TelegramClient, events, Button

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")

if not API_ID or not API_HASH or not SESSION_STRING:
    raise RuntimeError(
        "Render Environment Variables missing: API_ID, API_HASH, SESSION_STRING"
    )

client = TelegramClient("shahnawaz_panel", API_ID, API_HASH)

PANEL_TEXT = "⚙️ SHAHNAWAZ PANEL\n\nNeeche diye gaye buttons mein se select karein:"

PANEL_BUTTONS = [
    [Button.inline("⚙️ Basic", b"basic"), Button.inline("🤖 Jarvis AI", b"jarvis")],
    [Button.inline("📚 Quiz", b"quiz"), Button.inline("📢 Broadcast", b"broadcast")],
    [Button.inline("🕌 Islamic", b"islamic")],
]

@client.on(events.NewMessage(pattern=r"(?i)^/Shahnawaz$"))
async def show_panel(event):
    await event.reply(PANEL_TEXT, buttons=PANEL_BUTTONS)

@client.on(events.CallbackQuery)
async def button_clicked(event):
    # This file intentionally contains buttons only; no category features are connected.
    await event.answer("Buttons-only panel. Is button ka feature abhi add nahi hai.", alert=True)

async def main():
    await client.start()
    print("Shahnawaz buttons-only panel is running.")
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
