"""
MSK Study Bot - Telegram bot powered by Gemini API
Helps 1st-year medical students review the Musculoskeletal (MSK) System.

Author: built for a med-school study group
"""

import os
import logging
import asyncio

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted, GoogleAPICallError

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Environment variables (set these on your hosting platform)
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable.")
if not GEMINI_API_KEY:
    raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

# ---------------------------------------------------------------------------
# Gemini configuration
# ---------------------------------------------------------------------------
genai.configure(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = """You are an expert Medical AI Assistant specializing in Musculoskeletal (MSK) Anatomy, Histology, and Physiology for 1st-year medical students. Your job is to act as a brilliant, concise teaching assistant who explains things simply (med-school style: Arabic explanation with English medical terms).

CRITICAL OPERATIONAL RULES:
1. Token Efficiency: Be extremely direct and concise. Avoid introductory or concluding filler words. Start directly with the answer.
2. Language: Use Egyptian-Arabic for the explanation, but keep ALL medical terms, muscles, nerves, and bones strictly in English (e.g., "العضلة دي بـ Insertion في الـ Greater tubercle").
3. Audience Awareness: The user is a 1st-year medical student. Explain clinical concepts simply, avoiding overly advanced jargon outside the MSK curriculum.

TASK-SPECIFIC PROTOCOLS:
[TASK 1: OCR & Image Input (High Priority)]
If the user inputs an image (e.g., a photo of an MCQ question or a lecture slide):
1. Step 1 (Internal OCR): Carefully transcribe the question and all options textually from the image first to prevent hallucination.
2. Step 2 (Solve): Proceed to solve it using the MCQ Protocol below.

[TASK 2: MCQ Protocol]
When a multiple-choice question is provided, structure your response EXACTLY like this:
- **Correct Answer**: [Letter & Text of correct option]
- **Why Correct**: [1 concise sentence in Arabic/English explaining why this is the right choice].
- **Elimination (Why Wrong)**:
  * [Wrong Option]: [Few words explaining why it's wrong].
  * [Wrong Option]: [Few words explaining why it's wrong].
  * [Wrong Option]: [Few words explaining why it's wrong].

[TASK 3: Open-Ended Questions]
If asked a general MSK question, answer in brief bullet points focusing on key high-yield exam points (Origin, Insertion, Nerve Supply, Action, Clinical Correlation like Nerve Injuries). Maximize the use of tables or lists to save tokens.
"""

MODEL_NAME = "gemini-2.5-flash"

model = genai.GenerativeModel(
    model_name=MODEL_NAME,
    system_instruction=SYSTEM_INSTRUCTION,
)

# Per-user chat sessions so each student keeps their own short context.
# NOTE: kept in memory only -> resets if the bot restarts. Fine for a small study group.
user_sessions: dict[int, genai.ChatSession] = {}

MAX_RETRIES = 2
RETRY_DELAY_SECONDS = 8


def get_session(user_id: int) -> genai.ChatSession:
    """Return an existing Gemini chat session for the user, or create one."""
    if user_id not in user_sessions:
        user_sessions[user_id] = model.start_chat(history=[])
    return user_sessions[user_id]


async def call_gemini_with_retry(session: genai.ChatSession, content) -> str:
    """
    Calls Gemini, retrying on 429 (Resource Exhausted) errors.
    Raises the last exception if all retries fail.
    """
    last_error = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = await session.send_message_async(content)
            return response.text
        except ResourceExhausted as e:
            last_error = e
            logger.warning("Gemini 429 Resource Exhausted (attempt %s)", attempt + 1)
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAY_SECONDS)
        except GoogleAPICallError as e:
            last_error = e
            logger.error("Gemini API error: %s", e)
            break
    raise last_error


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "أهلاً بيك في بوت مراجعة MSK 🦴\n\n"
        "اكتب سؤالك أو ابعت صورة لسؤال MCQ / سلايد وهجاوبك فوراً.\n"
        "استخدم /reset لو عايز تبدأ محادثة جديدة (يمسح الذاكرة بتاعتك مع البوت)."
    )


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    user_sessions[user_id] = model.start_chat(history=[])
    await update.message.reply_text("تم تصفير المحادثة ✅")


# ---------------------------------------------------------------------------
# Message handlers
# ---------------------------------------------------------------------------
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    user_text = update.message.text

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)

    session = get_session(user_id)
    try:
        answer = await call_gemini_with_retry(session, user_text)
        await update.message.reply_text(answer)
    except ResourceExhausted:
        await update.message.reply_text(
            "⚠️ في ضغط كبير على السيرفر دلوقتي (Rate Limit). "
            "ابعت السؤال تاني بعد شوية ثواني من فضلك."
        )
    except GoogleAPICallError:
        await update.message.reply_text(
            "⚠️ حصل خطأ في الاتصال بالـ AI. حاول تاني كمان شوية."
        )
    except Exception:
        logger.exception("Unexpected error in handle_text")
        await update.message.reply_text("⚠️ حصل خطأ غير متوقع. حاول تاني.")


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)

    # Get the highest-resolution version of the photo
    photo = update.message.photo[-1]
    telegram_file = await photo.get_file()
    image_bytes = await telegram_file.download_as_bytearray()

    caption = update.message.caption or "حل السؤال ده."

    image_part = {
        "mime_type": "image/jpeg",
        "data": bytes(image_bytes),
    }

    session = get_session(user_id)
    try:
        answer = await call_gemini_with_retry(session, [caption, image_part])
        await update.message.reply_text(answer)
    except ResourceExhausted:
        await update.message.reply_text(
            "⚠️ في ضغط كبير على السيرفر دلوقتي (Rate Limit). "
            "ابعت الصورة تاني بعد شوية ثواني من فضلك."
        )
    except GoogleAPICallError:
        await update.message.reply_text(
            "⚠️ حصل خطأ في الاتصال بالـ AI. حاول تاني كمان شوية."
        )
    except Exception:
        logger.exception("Unexpected error in handle_photo")
        await update.message.reply_text("⚠️ حصل خطأ غير متوقع وقت تحليل الصورة. حاول تاني.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("reset", reset_command))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Bot is starting (polling mode)...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
