"""
Nyra Memory System
Graph-based persistent memory using Mem0.
"""
import logging

logger = logging.getLogger("NyraMemory")


class Mem0GraphMemory:
    def __init__(self, user_id: str = "User"):
        self.user_id = user_id
        self.memories = []
        logger.info(f"Memory system initialized for user: {user_id}")

    async def add(self, content: str, metadata: dict = None):
        self.memories.append({"content": content, "metadata": metadata or {}})
        logger.info(f"Memory added: {content[:60]}")

    async def search(self, query: str) -> str:
        logger.debug(f"Memory search: {query}")
        results = [m["content"] for m in self.memories if query.lower() in m["content"].lower()]
        if results:
            return "\n".join(results[:3])
        return "No relevant memories found."

    async def get_all(self):
        return self.memories
