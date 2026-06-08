from livekit.plugins import google
try:
    llm = google.LLM()
    print("google.LLM available")
except Exception as e:
    print(f"google.LLM not available: {e}")
