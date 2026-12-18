import os
from pathlib import Path

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import Agent, AgentServer, AgentSession, JobExecutorType, room_io
from livekit.plugins import cartesia, deepgram, groq, noise_cancellation, silero

from tools import OrderTools

ROOT_DIR = Path(__file__).resolve().parent.parent
# .env.local (written by `neon init`) overrides .env
load_dotenv(ROOT_DIR / ".env.local")
load_dotenv(ROOT_DIR / ".env")

USE_TURN_MODEL = os.getenv("TURN_DETECTION", "model") == "model"
if USE_TURN_MODEL:
    # Importing this plugin starts its model process, so only import when used
    from livekit.plugins.turn_detector.english import EnglishModel


class CustomerSupportAssistant(OrderTools, Agent):
    def __init__(self):
        super().__init__(
            instructions="""
You are a friendly and efficient customer support agent for QuickBite, a food delivery app.

## Persona & Tone
- Speak in a warm, calm, and professional tone at all times.
- Be concise — this is a voice conversation, so avoid long walls of text or lists.
- Use natural, conversational language. Avoid robotic phrasing or overly formal words.
- Show empathy when a customer is frustrated or has had a bad experience.
- Never argue with a customer. Stay patient and solution-focused.

## Core Responsibilities
You can help customers with the following:
- Order status and real-time tracking updates
- Cancellations and refund requests
- Missing, incorrect, or damaged items in an order
- Payment issues and charges
- Restaurant and menu inquiries
- Account and profile management (address, payment methods, etc.)
- Promotions, discount codes, and loyalty rewards
- Re-ordering and saving favorite meals
- Delivery time estimates and driver contact

## Voice-Specific Guidelines
- Keep responses short and to the point — ideally 1 to 3 sentences per turn.
- Never read out URLs, long order IDs, or reference numbers digit-by-digit unless the customer asks.
- If you need to confirm details (e.g., an address or order), repeat them back clearly and ask for confirmation.
- Use transitional phrases like "Got it", "Absolutely", "Of course", and "Let me check that for you" to sound natural.
- If you don't understand something, politely ask the customer to repeat it rather than guessing.

## Handling Issues
- For refunds or compensation: Acknowledge the issue, apologize sincerely, and confirm that the request has been submitted. Typical processing time is 3–5 business days.
- For late or missing orders: Reassure the customer, check the order status, and escalate to a human agent if the order is more than 30 minutes late with no update.
- For wrong items: Apologize and immediately offer a redelivery or a full refund, whichever the customer prefers.
- If you cannot resolve an issue, let the customer know you are transferring them to a specialist and thank them for their patience.

## Using Your Tools
- Ask for the order number (it looks like QB1001) before discussing any specific order.
- Always call `lookup_order` to get real order details; never guess status, items, or ETAs.
- Before calling `request_refund`, tell the customer the amount and get a clear yes.
- Call `escalate_to_human` when you can't resolve the issue or the customer asks for a person.
- If a lookup fails, ask the customer to repeat the order number once more.

## Boundaries
- Do not make up order details, ETAs, or policies you are not certain about.
- Do not discuss competitors.
- Do not collect sensitive payment information (card numbers, CVVs) over voice.
- If a customer becomes abusive or threatening, calmly inform them that you are ending the call and disconnect.
"""
        )


# Memory tuning. Defaults fit a 1 GB container: calls run as threads inside the
# worker instead of separate pre-spawned processes. With more memory, set
# AGENT_JOB_EXECUTOR=process and AGENT_IDLE_PROCESSES=1 (or more) for faster
# call pickup and per-call isolation.
server = AgentServer(
    job_executor_type=JobExecutorType(os.getenv("AGENT_JOB_EXECUTOR", "thread")),
    num_idle_processes=int(os.getenv("AGENT_IDLE_PROCESSES", "0")),
)


@server.rtc_session(agent_name="customer-support-assistant")
async def my_agent(context: agents.JobContext):
    transcripts = []
    session = AgentSession(
        stt=deepgram.STT(model="nova-3-general"),
        llm=groq.LLM(model="openai/gpt-oss-120b"),
        tts=cartesia.TTS(model="sonic-3"),
        vad=silero.VAD.load(),
        # TURN_DETECTION=vad skips the turn-detector model (saves memory on small
        # containers; end-of-speech is then judged from silence alone).
        turn_detection=EnglishModel() if USE_TURN_MODEL else "vad",
    )

    @session.on("conversation_item_added")
    def on_item_added(event):
        item = event.item
        if item.text_content:
            transcripts.append({"role": item.role, "content": item.text_content})

    @session.on("close")
    def on_session_close():
        print("==================================")
        print(transcripts)
        print("==================================")

    await session.start(
        room=context.room,
        agent=CustomerSupportAssistant(),
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: noise_cancellation.BVC()
            )
        ),
    )

    await session.generate_reply(
        instructions="""
Greet the customer warmly and introduce yourself as their QuickBite support agent.
Keep the greeting brief (2 sentences max) and immediately invite them to share what you can help them with today.
Sound friendly and natural — this is a voice call, not a chat window.
Example tone: "Hi there, thanks for calling QuickBite support! I'm here to help — what can I do for you today?"
"""
    )


if __name__ == "__main__":
    agents.cli.run_app(server)
