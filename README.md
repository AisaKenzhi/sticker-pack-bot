# sticker-pack-bot

Telegram bot: send it images, get a sticker pack.

## Run

1. Create a bot in @BotFather, copy the token.
2. `cp .env.example .env` and paste the token.
3. `python -m venv .venv && source .venv/bin/activate`
4. `pip install -r requirements.txt`
5. `python bot.py`

## Use

- `/newpack Pack name` starts a pack
- send photos (a caption with an emoji sets that sticker's emoji)
- `/done` returns the pack link

Static stickers only (PNG, 512px). Limit: 120 per pack.
