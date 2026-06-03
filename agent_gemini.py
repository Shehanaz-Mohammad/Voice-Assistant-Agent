import asyncio
from datetime import datetime
from dotenv import load_dotenv
import os

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    WorkerOptions,
    cli,
    function_tool,
    AutoSubscribe,
)

# Plugins: Using Google for LLM, Deepgram for STT/TTS, Silero for VAD
from livekit.plugins import google, deepgram, silero

# MCP Integration
from mcp import ClientSession
from mcp.client.sse import sse_client

load_dotenv()

print("URL:", os.getenv("LIVEKIT_URL"))
print("KEY:", os.getenv("LIVEKIT_API_KEY"))

# ---------------------------------------------------
# SYSTEM PROMPT
# ---------------------------------------------------

SYSTEM_PROMPT = """
You are a realtime AI voice assistant.

Rules:
- Speak naturally
- Keep responses short
- Support multilingual users
- Use tools when needed
"""

# ---------------------------------------------------
# MCP MANAGER
# ---------------------------------------------------

class MCPManager:
    def __init__(self, server_url):
        self.server_url = server_url

    async def call_tool(self, tool_name, arguments=None):
        async with sse_client(self.server_url) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                result = await session.call_tool(
                    tool_name,
                    arguments or {}
                )
                return result.content

mcp_manager = MCPManager("http://localhost:8000/sse")

# ---------------------------------------------------
# TOOLS / FUNCTION CALLING
# ---------------------------------------------------

@function_tool
async def get_time():
    """Get current date and time"""
    return f"The current time is {datetime.now()}"


@function_tool
async def add_numbers(a: int, b: int):
    """Add two numbers"""
    return str(a + b)


@function_tool
async def weather(city: str):
    """Get weather using MCP server"""
    try:
        result = await mcp_manager.call_tool(
            "weather",
            {"city": city}
        )
        print(str(result))
        return str(result)
    except Exception as e:
        return f"MCP error: {e}"

# ---------------------------------------------------
# AGENT DEFINITION
# ---------------------------------------------------

class MyAssistant(Agent):
    def __init__(self):
        super().__init__(
            instructions=SYSTEM_PROMPT,
            tools=[
                get_time,
                add_numbers,
                weather,
            ],
        )

# ---------------------------------------------------
# APPLICATION ENTRYPOINT
# ---------------------------------------------------

async def entrypoint(ctx: JobContext):
    print("Connecting to room...")
    await ctx.connect(
        auto_subscribe=AutoSubscribe.AUDIO_ONLY
    )
    print("Connected!")

    # Unified Agent Session using a mix of Gemini and Deepgram
    session = AgentSession(
        vad=silero.VAD.load(),

        # Deepgram handles voice-to-text input
        stt=deepgram.STT(
            model="nova-2",
            language="multi",
        ),

        # Gemini 2.5 Flash acts as the orchestrator and executes your tools
        llm=google.LLM(
            model="gemini-2.5-flash"
        ),

        # Deepgram handles text-to-voice output (Bypasses Google Cloud credential errors)
        tts=deepgram.TTS(
            model="aura-asteria-en"
        ),
    )

    await session.start(
        room=ctx.room,
        agent=MyAssistant(),
    )

    print("Assistant started!")

    # Initial greeting trigger
    await session.generate_reply(
        instructions="Say hello to the user."
    )

# ---------------------------------------------------
# MAIN EXECUTION
# ---------------------------------------------------

if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint
        )
    )