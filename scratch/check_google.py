import os
from livekit.plugins import google
from livekit.agents import llm
import asyncio

async def main():
    try:
        model = google.LLM()
        # In livekit plugins google, there is no direct list_models but we can check what's available
        print("Google LLM initialized")
    except Exception as e:
        print(f"Failed to initialize Google LLM: {e}")

if __name__ == "__main__":
    asyncio.run(main())
