SHAHNAWAZ USERBOT / JARVIS PATCH

Upload/replace these three Python files together in the repository root:
- bot.py
- jarvis.py
- modules.py

What changed:
1. Natural-language scheduled DM: ask Jarvis to send one message to @username or the person whose private chat you are currently in. It asks for the exact message, shows a preview, and requires confirmation.
2. Natural-language scheduled Telegram post comment: give an accessible Telegram post link and time. Jarvis verifies the post, asks for the exact comment, previews it, and requires confirmation. It uses the existing scheduler's comment_to field; it does not create a new channel post.
3. Natural-language giveaway creation: provide a competition link, optional title, target votes, and deadline in one Jarvis message. It previews and requires confirmation.
4. Natural-language giveaway target/deadline updates for the latest saved competition also require confirmation.
5. Existing manual progress updates and deadline notifications remain in place.
6. Existing command panel still uses category/navigation buttons and text command lists.

Examples:
Jarvis, @username ko kal raat 8 baje DM karna
[send exact text in next message, then press Confirm]

Jarvis, https://t.me/channel/123 par kal raat 8 baje comment karna
[send exact comment in next message, then press Confirm]

Jarvis, giveaway save karo https://example.com/contest target 90 votes deadline 5 December
[press Confirm after preview]

Notes:
- All natural-language schedules use Asia/Kolkata (IST).
- DM/comment actions are single-target only; no bulk sending was added.
- A scheduled DM/comment is not sent until you press Confirm.
- Telegram account must have access/permission to the target chat/post. Private channel links work only if the connected account can access the channel.
- Giveaway vote counts are manual; the bot does not cast or manipulate votes.
- Syntax validation passed with python -m py_compile. A live Telegram/Render test was not possible in this environment; test on a private chat/channel first.
- Keep the existing environment variables and Render start command unchanged unless your current deployment already requires otherwise.

Natural-language scheduling update:
- Accepts exact 12-hour times with seconds, e.g. 8:24:00 PM or 8:24:35 AM.
- Accepts relative delays such as 5 min baad, 30 seconds later, and 2 ghante baad.
- Accepts abhi/turant/now; the action starts only after the preview is confirmed.
- Scheduled timestamps are interpreted and displayed in India Standard Time (IST).
- Always review the target and message/comment preview before confirming.
