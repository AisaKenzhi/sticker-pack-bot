"""Telegram sticker pack bot.

Private chat or group: /newpack Name (or /grouppack Name), send photos / GIFs / videos,
/done for the link. Extras: background removal, text overlay, gift link, invite bonus.
"""
import logging
import os
import re
import secrets

from dotenv import load_dotenv
from telegram import InputSticker, Update
from telegram.constants import StickerFormat
from telegram.error import TelegramError
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

import db
import imaging
import video

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sticker-bot")

DEFAULT_EMOJI = "🙂"
MAX_STICKERS = 120


def make_pack_name(title: str, bot_username: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:12] or "pack"
    if not base[0].isalpha():
        base = "p" + base
    return f"{base}_{secrets.token_hex(3)}_by_{bot_username}"


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg, user = update.message, update.effective_user
    db.ensure_user(user.id)
    arg = ctx.args[0] if ctx.args else ""

    if arg.startswith("ref_") and arg[4:].isdigit():
        if db.register_referral(user.id, int(arg[4:])):
            try:
                await ctx.bot.send_message(int(arg[4:]), f"По твоей ссылке пришёл друг. Тебе +{db.BONUS_PER_INVITE} стикеров 🎉")
            except TelegramError:
                pass
    elif arg.startswith("gift_"):
        pack = db.get_gift(arg[5:])
        if pack:
            await msg.reply_text(
                f"Тебе подарили стикерпак 🎁\nhttps://t.me/addstickers/{pack}\n\n"
                "Хочешь сделать свой? /newpack Название, потом присылай фото."
            )
            return

    await msg.reply_text(
        "Привет! Я делаю стикерпаки из картинок, GIF и видео.\n\n"
        "/newpack Название — свой пак\n"
        "/grouppack Название — общий пак в группе\n"
        "/text Слова — подпись на следующих стикерах (/text off — убрать)\n"
        "/nobg on|off — вырезание фона\n"
        "/done — получить ссылку\n"
        "/gift — ссылка-подарок на последний пак\n"
        "/invite — пригласить друга и получить +стикеры\n"
        "/cancel — сбросить\n\n"
        f"Осталось стикеров: {db.remaining(user.id)}"
    )


async def newpack(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    title = " ".join(ctx.args).strip()
    if not title:
        await update.message.reply_text("Напиши название: /newpack Мой пак")
        return
    ctx.chat_data["pack"] = {"title": title[:64], "name": None, "count": 0, "fmt": None,
                             "owner": update.effective_user.id}
    group = update.effective_chat.type in ("group", "supergroup")
    extra = " Каждый в чате может кидать фото." if group else ""
    await update.message.reply_text(f"Пак «{title}» начат.{extra} Присылай картинки, GIF или видео.")


async def text_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    value = " ".join(ctx.args).strip()
    if not value or value.lower() == "off":
        ctx.user_data.pop("text", None)
        await update.message.reply_text("Подпись выключена.")
    else:
        ctx.user_data["text"] = value[:60]
        await update.message.reply_text(f"Подпись: «{value[:60]}». Применю к следующим картинкам.")


async def nobg_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    arg = (ctx.args[0].lower() if ctx.args else "")
    if arg in ("on", "off"):
        db.set_nobg(uid, arg == "on")
    await update.message.reply_text("Вырезание фона: " + ("включено" if db.get_nobg(uid) else "выключено"))


async def invite(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    bot_username = (await ctx.bot.get_me()).username
    await update.message.reply_text(
        f"Твоя ссылка: https://t.me/{bot_username}?start=ref_{uid}\n"
        f"За каждого друга +{db.BONUS_PER_INVITE} стикеров. Осталось: {db.remaining(uid)}"
    )


async def gift(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pack = ctx.user_data.get("last_pack")
    if not pack:
        await update.message.reply_text("Сначала сделай пак и нажми /done.")
        return
    code = secrets.token_hex(4)
    db.save_gift(code, pack)
    bot_username = (await ctx.bot.get_me()).username
    await update.message.reply_text(
        f"Отправь другу эту ссылку, он получит твой пак: https://t.me/{bot_username}?start=gift_{code}"
    )


async def add_media(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg, user = update.message, update.effective_user
    pack = ctx.chat_data.get("pack")
    if not pack:
        await msg.reply_text("Сначала начни пак: /newpack Название")
        return
    if pack["count"] >= MAX_STICKERS:
        await msg.reply_text("В паке максимум стикеров. Нажми /done.")
        return

    if msg.photo:
        file, kind = await msg.photo[-1].get_file(), "image"
    elif msg.document and (msg.document.mime_type or "").startswith("image/"):
        file, kind = await msg.document.get_file(), "image"
    elif msg.animation:
        file, kind = await msg.animation.get_file(), "video"
    elif msg.video:
        file, kind = await msg.video.get_file(), "video"
    elif msg.video_note:
        file, kind = await msg.video_note.get_file(), "video"
    else:
        return

    fmt = StickerFormat.STATIC if kind == "image" else StickerFormat.VIDEO
    if pack["fmt"] is not None and pack["fmt"] != fmt:
        await msg.reply_text("В одном паке нельзя мешать картинки и видео. Начни новый: /newpack")
        return
    if not db.consume(user.id):
        await msg.reply_text(
            "Бесплатные стикеры закончились. Пригласи друга: /invite "
            f"(+{db.BONUS_PER_INVITE} за каждого)."
        )
        return

    raw = bytes(await file.download_as_bytearray())
    try:
        if kind == "image":
            data = imaging.build_sticker(raw, nobg=db.get_nobg(user.id), text=ctx.user_data.get("text", ""))
        else:
            data = video.to_webm(raw)
    except Exception as e:
        log.warning("convert failed: %s", e)
        await msg.reply_text("Не смог обработать файл, попробуй другой.")
        return

    emoji = (msg.caption or "").strip()[:2] or DEFAULT_EMOJI
    sticker = InputSticker(sticker=data, emoji_list=[emoji], format=fmt)
    owner = pack["owner"]
    try:
        if pack["name"] is None:
            name = make_pack_name(pack["title"], (await ctx.bot.get_me()).username)
            await ctx.bot.create_new_sticker_set(user_id=owner, name=name, title=pack["title"], stickers=[sticker])
            pack["name"], pack["fmt"] = name, fmt
        else:
            await ctx.bot.add_sticker_to_set(user_id=owner, name=pack["name"], sticker=sticker)
    except TelegramError as e:
        log.warning("sticker error: %s", e)
        await msg.reply_text(f"Telegram не принял стикер: {e.message}")
        return

    pack["count"] += 1
    await msg.reply_text(f"Добавлено ✅ В паке: {pack['count']} · осталось у тебя: {db.remaining(user.id)}")


async def done(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pack = ctx.chat_data.pop("pack", None)
    if not pack or not pack["name"]:
        await update.message.reply_text("Пак пока пустой. Пришли хотя бы одну картинку.")
        return
    ctx.user_data["last_pack"] = pack["name"]
    await update.message.reply_text(
        f"Готово! Пак: https://t.me/addstickers/{pack['name']}\nПодарить другу: /gift"
    )


async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.chat_data.pop("pack", None)
    await update.message.reply_text("Сбросил. Начать заново: /newpack Название")


def main():
    db.init()
    app = Application.builder().token(os.environ["BOT_TOKEN"]).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler(["newpack", "grouppack"], newpack))
    app.add_handler(CommandHandler("text", text_cmd))
    app.add_handler(CommandHandler("nobg", nobg_cmd))
    app.add_handler(CommandHandler("invite", invite))
    app.add_handler(CommandHandler("gift", gift))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("cancel", cancel))
    media = (filters.PHOTO | filters.Document.IMAGE | filters.ANIMATION
             | filters.VIDEO | filters.VIDEO_NOTE)
    app.add_handler(MessageHandler(media, add_media))
    app.run_polling()


if __name__ == "__main__":
    main()
