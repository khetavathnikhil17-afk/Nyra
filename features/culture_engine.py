"""
CULTURE ENGINE
Tracks inside jokes, shared moments, and relationship evolution.
"""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class CultureItem:
    id: str
    category: str  # "inside_joke", "milestone", "shared_belief", "nickname", "ritual"
    content: str
    context: str
    created_at: str
    times_referenced: int = 0
    last_referenced: Optional[str] = None


class CultureEngine:
    """Builds and maintains relationship culture over time."""
    
    def __init__(self, user_name: str):
        self.user_name = user_name
        self.path = Path("data/culture_data.json")
        self.items: List[CultureItem] = []
        self.load()

    def add(self, category: str, content: str, context: str = ""):
        """Add a new culture item"""
        item = CultureItem(
            id=str(len(self.items)),
            category=category,
            content=content,
            context=context,
            created_at=datetime.now().isoformat()
        )
        self.items.append(item)
        self.save()
        return item

    def reference(self, item_id: str):
        """Mark an item as referenced (strengthens it)"""
        for item in self.items:
            if item.id == item_id:
                item.times_referenced += 1
                item.last_referenced = datetime.now().isoformat()
                self.save()
                break

    def get_by_category(self, category: str) -> List[CultureItem]:
        """Get all items of a specific category"""
        return [item for item in self.items if item.category == category]

    def get_recent(self, limit: int = 10) -> List[CultureItem]:
        """Get most recently created items"""
        sorted_items = sorted(
            self.items, 
            key=lambda x: x.created_at, 
            reverse=True
        )
        return sorted_items[:limit]

    def get_most_referenced(self, limit: int = 10) -> List[CultureItem]:
        """Get most frequently referenced items"""
        sorted_items = sorted(
            self.items,
            key=lambda x: x.times_referenced,
            reverse=True
        )
        return sorted_items[:limit]

    def search(self, query: str) -> List[CultureItem]:
        """Search culture items by content"""
        query_lower = query.lower()
        return [
            item for item in self.items
            if query_lower in item.content.lower() or query_lower in item.context.lower()
        ]

    def get_summary(self) -> str:
        """Get a text summary of the culture"""
        if not self.items:
            return "No shared culture yet — we're building our story together."
        
        parts = []
        
        # Inside jokes
        jokes = self.get_by_category("inside_joke")
        if jokes:
            parts.append(f"Inside jokes: {len(jokes)}")
            parts.append("  - " + jokes[0].content if jokes else "")
        
        # Nicknames
        nicknames = self.get_by_category("nickname")
        if nicknames:
            parts.append(f"Nicknames: {', '.join(n.content for n in nicknames[:3])}")
        
        # Rituals
        rituals = self.get_by_category("ritual")
        if rituals:
            parts.append(f"Rituals: {len(rituals)} shared traditions")
        
        return "\n".join(parts)

    def save(self):
        """Save culture to JSON"""
        try:
            with open(self.path, "w") as f:
                json.dump([asdict(i) for i in self.items], f, indent=2)
        except Exception as e:
            print(f"❌ Culture save failed: {e}")

    def load(self):
        """Load culture from JSON"""
        if self.path.exists():
            try:
                with open(self.path, "r") as f:
                    data = json.load(f)
                    self.items = [CultureItem(**i) for i in data]
                print(f"🎭 Loaded {len(self.items)} culture items")
            except Exception as e:
                print(f"❌ Culture load failed: {e}")


# Global instance
_culture_instance: Optional[CultureEngine] = None


def get_culture_engine(user_name: str) -> CultureEngine:
    """Get or create global culture engine"""
    global _culture_instance
    if _culture_instance is None:
        _culture_instance = CultureEngine(user_name)
    return _culture_instance


# Voice command handler
class CultureVoiceHandler:
    """Handles voice commands for culture tracking"""
    
    def __init__(self, user_name: str):
        self.engine = get_culture_engine(user_name)
    
    async def process_command(self, text: str) -> Optional[str]:
        """Process voice commands related to culture"""
        text_lower = text.lower()
        
        # Add inside joke
        if "that's an inside joke" in text_lower or "inside joke" in text_lower:
            # Extract the joke from context (simplified)
            self.engine.add(
                category="inside_joke",
                content=text,
                context="User mentioned during conversation"
            )
            return "haha yes, I'll remember that one 😄"
        
        # Reference shared culture
        if "remember when" in text_lower or "like that time" in text_lower:
            results = self.engine.search(text_lower)
            if results:
                self.engine.reference(results[0].id)
                return f"yes! {results[0].content} — I love that memory 💕"
        
        # Show culture summary
        if "what's our culture" in text_lower or "our inside jokes" in text_lower:
            summary = self.engine.get_summary()
            return f"Let me think... {summary}"
        
        return None