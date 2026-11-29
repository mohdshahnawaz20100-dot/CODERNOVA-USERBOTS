CODERNOVA USERBOT - SQLITE BUILD

FILES
- bot.py: updated application
- requirements.txt: Python dependencies

RENDER SETTINGS
Build Command:
  pip install -r requirements.txt
Start Command:
  python bot.py

REQUIRED ENVIRONMENT VARIABLES
- API_ID
- API_HASH
- BOT_TOKEN
- OWNER_ID

OPTIONAL ENVIRONMENT VARIABLES
- OWNER_USERNAME
- DATA_DIR
- SQLITE_DB_PATH
- WEATHER_API_KEY
- NEWS_API_KEY
- GROQ_API_KEY

PERSISTENT SQLITE STORAGE (IMPORTANT)
Create/attach a Render Persistent Disk mounted at:
  /var/data
Then set:
  DATA_DIR=/var/data
  SQLITE_DB_PATH=/var/data/bot_data.db

The SQLite database and Telethon bot session are stored under DATA_DIR.
Without a Persistent Disk, Render's filesystem may be reset on redeploy/restart.

NOTES
- MongoDB/Motor/BSON dependencies have been removed; SQLite is used instead.
- Some optional commands need their respective API keys.
- Telegram FloodWaits, permissions, invalid sessions, API outages, and Telegram-side limits
  cannot be fixed by code and may affect individual commands.
- Mass-mention, raid, and repeated/bulk messaging commands are intentionally disabled
  to prevent spam and unwanted contact.
- Run on Python 3.10 or newer.
