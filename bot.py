"""Telegram bot that builds sticker packs from the photos you send.

/newpack Name -> start a pack; send photos -> stickers; /done -> pack link.
"""
import io
import logging
import os
import re

from dotenv import load_dotenv
from PIL import Image
from telegram import InputSticker, Update
from telegram.constants import StickerFormat
from telegram.error import TelegramError
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sticker-bot")

DEFAULT_EMOJI = "🙂"
MAX_STICKERS = 120


def to_sticker_png(raw: bytes) -> bytes:
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    w, h = img.size
    scale = 512 / max(w, h)
    img = img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def pack_name(title: str, user_id: int, bot_username: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "pack"
    base = f"{base[:20]}_{user_id}"
    if not base[0].isalpha():
        base = "p" + base
    return f"{base}_by_{bot_username}"


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я делаю стикерпаки из твоих картинок.\n\n"
        "/newpack Название — начать новый пак\n"
        "Потом присылай фото (эмодзи в подписи задаст эмодзи стикера).\n"
        "/done — готово, пришлю ссылку\n"
        "/cancel — сбросить"
    )


async def newpack(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    title = " ".join(ctx.args).strip()
    if not title:
        await update.message.reply_text("Напиши название: /newpack Мой пак")
        return
    ctx.user_data["pack"] = {"title": title[:64], "name": None, "count": 0}
    await update.message.reply_text(f"Пак «{title}» начат. Присылай картинки.")


async def add_image(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pack = ctx.user_data.get("pack")
    msg = update.message
    if not pack:
        await msg.reply_text("Сначала начни пак: /newpack Название")
        return
    if pack["count"] >= MAX_STICKERS:
        await msg.reply_text("В паке уже максимум стикеров. Нажми /done.")
        return

    if msg.photo:
        file = await msg.photo[-1].get_file()
    elif msg.document and (msg.document.mime_type or "").startswith("image/"):
        file = await msg.document.get_file()
    else:
        return

    raw = bytes(await file.download_as_bytearray())
    try:
        png = to_sticker_png(raw)
    except Exception:
        await msg.reply_text("Не смог прочитать картинку, попробуй другую.")
        return

    emoji = (msg.caption or "").strip()[:2] or DEFAULT_EMOJI
    sticker = InputSticker(sticker=png, emoji_list=[emoji], format=StickerFormat.STATIC)
    user_id = update.effective_user.id
    bot_username = (await ctx.bot.get_me()).username

    try:
        if pack["name"] is None:
            name = pack_name(pack["title"], user_id, bot_username)
            await ctx.bot.create_new_sticker_set(
                user_id=user_id, name=name, title=pack["title"], stickers=[sticker]
            )
            pack["name"] = name
        else:
            await ctx.bot.add_sticker_to_set(
                user_id=user_id, name=pack["name"], sticker=sticker
            )
    except TelegramError as e:
        log.warning("sticker error: %s", e)
        await msg.reply_text(f"Telegram не принял стикер: {e.message}")
        return

    pack["count"] += 1
    await msg.reply_text(f"Добавлено ✅ Стикеров в паке: {pack['count']}")


async def done(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pack = ctx.user_data.pop("pack", None)
    if not pack or not pack["name"]:
        await update.message.reply_text("Пак пока пустой. Пришли хотя бы одну картинку.")
        return
    await update.message.reply_text(
        f"Готово! Твой пак: https://t.me/addstickers/{pack['name']}"
    )


async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("pack", None)
    await update.message.reply_text("Сбросил. Начать заново: /newpack Название")


def main():
    app = Application.builder().token(os.environ["BOT_TOKEN"]).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("newpack", newpack))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, add_image))
    app.run_polling()


if __name__ == "__main__":
    main()
