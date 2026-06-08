import os
from livekit.plugins import google
from livekit.agents import llm
import asyncio

async def main():
    try:
        model = google.LLM()
        chat_ctx = llm.ChatContext()
        chat_ctx.add_message(role="user", content="hi")
        stream = model.chat(chat_ctx=chat_ctx)
        async for chunk in stream:
            print(f"Chunk: {chunk}")
            break
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    # Ensure API key is set if possible, but here we just want to see the type
    asyncio.run(main())
