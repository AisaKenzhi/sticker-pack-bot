# sticker-pack-bot

Telegram bot: send it images, GIFs or videos, get a sticker pack.

## Features

- Background removal (rembg), on by default: `/nobg on|off`
- Group packs: add the bot to a chat, `/grouppack Name`, everyone sends photos, `/done`
- GIF / video to animated WEBM stickers (needs `ffmpeg` installed)
- Text on stickers: `/text Words`, `/text off`
- Gift link: `/gift` after `/done`
- Free limit: 5 stickers, +10 per invited friend (`/invite`)

## Run

1. Create a bot in @BotFather, copy the token. For group packs also run `/setprivacy` -> Disable.
2. `cp .env.example .env` and paste the token.
3. `python -m venv .venv && source .venv/bin/activate`
4. `pip install -r requirements.txt` and install `ffmpeg`
5. `python bot.py`

A pack is either all static or all video (Telegram rule). Limit: 120 stickers per pack.
rembg downloads a model (~170 MB) on first use; use a server with 1 GB+ RAM.
