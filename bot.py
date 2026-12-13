import os
import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import yt_dlp

# Logging setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Telegram Bot Token
TOKEN = "9050720518:AAHgwG5y7tz5NVH31bugh5rNxpWU7uxinQc"

# Temporary URL store karne ke liye dictionary
user_urls = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Namaste! Mujhe kisi bhi video ka public link bhejein, "
        "main aapko audio aur alag-alag video quality/FPS ke options dunga."
    )

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        await update.message.reply_text("Kripya ek sahi URL (http/https link) bhejein.")
        return

    msg = await update.message.reply_text("Link mil gaya hai! Quality options select karein...")
    user_id = update.effective_user.id
    user_urls[user_id] = url

    # Quality aur FPS ke options (Buttons)
    keyboard = [
        [InlineKeyboardButton("🎵 Audio Only (MP3 - 192kbps)", callback_data="audio")],
        [InlineKeyboardButton("📹 Low Quality (360p)", callback_data="360")],
        [InlineKeyboardButton("📹 Medium Quality (720p)", callback_data="720")],
        [InlineKeyboardButton("🔥 High Quality / High FPS (1080p+)", callback_data="best")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await msg.edit_text("Aap kis format mein download karna chahte hain?", reply_markup=reply_markup)

def download_media(ydl_opts, url):
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    url = user_urls.get(user_id)
    choice = query.data

    if not url:
        await query.edit_message_text("Link expire ho gaya hai. Kripya dobara link bhejein.")
        return

    await query.edit_message_text("Download shuru ho raha hai... Kripya intezar karein.")

    output_filename = f"download_{user_id}_{choice}"
    final_file = ""

    # yt-dlp options quality ke hisab se
    if choice == "audio":
        final_file = f"{output_filename}.mp3"
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': f'{output_filename}.%(ext)s',
            'noplaylist': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        }
    elif choice == "360":
        final_file = f"{output_filename}.mp4"
        ydl_opts = {
            'format': 'bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[height<=360][ext=mp4]/best[height<=360]',
            'outtmpl': final_file,
            'noplaylist': True,
            'merge_output_format': 'mp4'
        }
    elif choice == "720":
        final_file = f"{output_filename}.mp4"
        ydl_opts = {
            'format': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]',
            'outtmpl': final_file,
            'noplaylist': True,
            'merge_output_format': 'mp4'
        }
    else:  # best (High resolution + High FPS jaise 60fps agar available ho)
        final_file = f"{output_filename}.mp4"
        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best',
            'outtmpl': final_file,
            'noplaylist': True,
            'merge_output_format': 'mp4'
        }

    try:
        # Async event loop block na ho isliye thread mein download chalayein
        await asyncio.to_thread(download_media, ydl_opts, url)

        if not os.path.exists(final_file):
            await query.edit_message_text("File download nahi ho payi. Ho sakta hai link unsupported ya private ho.")
            return

        # File size check (Telegram standard Bot API limit 50MB hoti hai)
        file_size_mb = os.path.getsize(final_file) / (1024 * 1024)
        if file_size_mb > 49.5:
            await query.edit_message_text(
                f"File size ({file_size_mb:.1f} MB) Telegram Bot ki 50MB limit se zyada hai. "
                "Kripya low quality (360p ya 720p) try karein."
            )
            return

        await query.edit_message_text("Upload kiya ja raha hai...")

        # Telegram par file bhejein
        with open(final_file, 'rb') as f:
            if choice == "audio":
                await context.bot.send_audio(chat_id=query.message.chat_id, audio=f)
            else:
                await context.bot.send_video(chat_id=query.message.chat_id, video=f, supports_streaming=True)

        await query.delete_message()

    except Exception as e:
        await query.edit_message_text(f"Error aaya hai: {str(e)}")

    finally:
        # Server/PC se temporary file delete karein
        if final_file and os.path.exists(final_file):
            try:
                os.remove(final_file)
            except Exception:
                pass

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    app.add_handler(CallbackQueryHandler(button_callback))

    print("Bot successfully start ho gaya hai! Telegram par jakar test karein...")
    app.run_polling()

if __name__ == "__main__":
    main()
