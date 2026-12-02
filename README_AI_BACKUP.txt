SHAHNAWAZ JARVIS — UNIVERSAL AI BACKUP UPDATE

Replace jarvis.py and modules.py in the same project folder as your existing bot.py.
This package does not include bot.py; it is not required for these two-file changes.

Render Environment variables (add only providers you have keys for):
GROQ_API_KEY=...
GROQ_MODEL=llama-3.3-70b-versatile

OPENROUTER_API_KEY=...
OPENROUTER_MODEL=openai/gpt-oss-120b:free

GEMINI_API_KEY=...
GEMINI_MODEL=gemini-2.5-flash

OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o-mini

TOGETHER_API_KEY=...
TOGETHER_MODEL=meta-llama/Llama-3.3-70B-Instruct-Turbo

CEREBRAS_API_KEY=...
CEREBRAS_MODEL=llama-3.3-70b

Optional custom OpenAI-compatible API:
CUSTOM_AI_API_KEY=...
CUSTOM_AI_MODEL=...
CUSTOM_AI_BASE_URL=https://your-provider.example/v1/chat/completions

Commands:
.aiset auto
.aiset manual groq
.aiset manual openrouter
.aiset manual gemini
.aiset primary openrouter
.aistatus

Automatic mode tries configured providers in this order, moving the chosen primary to the front:
Groq, OpenRouter, Gemini, OpenAI, Together, Cerebras, Custom.
Manual mode tries only the selected provider.
API keys are read from environment variables and are never printed.

Gemini uses its native generateContent API. The other listed providers use OpenAI-compatible chat completions.
Speech transcription (.jtranscribe) still uses Groq STT; text-chat fallback does not automatically cover transcription.
Provider model names, availability, account access, and free quotas can change. Check each provider's current dashboard/docs.
Python syntax checks are not a live Telegram/Render test.
