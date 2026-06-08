"""
Local Memory System for Nyra — Powered by ChromaDB
Provides ultra-fast, local vector search for long-term memory.
"""

import math
import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("chromadb not installed. Local memory will be disabled.")

class ChromaMemorySystem:
    """Manages local vector memory using ChromaDB."""
    
    def __init__(self, user_name: str, persist_directory: Optional[str] = None):
        self.user_name = user_name
        self.client = None
        self.collection = None
        self.is_ready = False
        
        if not CHROMADB_AVAILABLE:
            return

        # Default persist directory in the project data folder
        if not persist_directory:
            base_dir = Path(__file__).parent.parent
            persist_directory = str(base_dir / "data" / "chroma_db")
        
        os.makedirs(persist_directory, exist_ok=True)
        
        try:
            self.client = chromadb.PersistentClient(path=persist_directory)
            # Create or get the collection for the specific user
            collection_name = f"nyra_memories_{user_name.lower().replace(' ', '_')}"
            self.collection = self.client.get_or_create_collection(name=collection_name)
            self.is_ready = True
            logger.info(f"✅ ChromaDB initialized at {persist_directory}")
        except Exception as e:
            logger.error(f"❌ ChromaDB initialization failed: {e}")

    def save_memory(self, text: str, metadata: Optional[Dict[str, Any]] = None):
        """Save a new memory to the vector database with emotional metadata."""
        if not self.is_ready or not self.collection:
            return False
        
        try:
            timestamp = datetime.now().isoformat()
            mem_id = f"mem_{int(datetime.now().timestamp() * 1000)}"
            
            meta = metadata or {}
            meta["timestamp"] = timestamp
            meta["user"] = self.user_name
            
            # Tier 3: Voice Fingerprinting
            meta["voice_id"] = meta.get("voice_id", "default_user") # In real app, from audio embedding
            
            # Tier 1: Emotional Valence & Forgetting Curves
            meta["mood_nyra"] = meta.get("mood_nyra", "neutral")
            meta["mood_user"] = meta.get("mood_user", "neutral")
            meta["salience"] = meta.get("salience", 0.5)  # 0.0 to 1.0
            meta["decay_rate"] = meta.get("decay_rate", 0.1)
            meta["last_accessed"] = timestamp
            
            self.collection.add(
                documents=[text],
                metadatas=[meta],
                ids=[mem_id]
            )
            logger.debug(f"💾 Saved emotional memory: {text[:50]}... (Salience: {meta['salience']})")
            return True
        except Exception as e:
            logger.error(f"Failed to save emotional memory: {e}")
            return False

    def search_memory(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """Search for relevant memories based on a query."""
        if not self.is_ready or not self.collection:
            return []
        
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results
            )
            
            # Format results into a cleaner list
            memories = []
            if results and 'documents' in results and results['documents']:
                for i in range(len(results['documents'][0])):
                    memories.append({
                        "text": results['documents'][0][i],
                        "metadata": results['metadatas'][0][i] if 'metadatas' in results else {},
                        "distance": results['distances'][0][i] if 'distances' in results else 0
                    })
            return memories
        except Exception as e:
            logger.error(f"ChromaDB search failed: {e}")
            return []

    def apply_forgetting_curve(self):
        """
        Apply Ebbinghaus-style decay to all memories.
        Reduces salience based on time elapsed since last access.
        """
        if not self.is_ready or not self.collection:
            return
        
        try:
            results = self.collection.get()
            if not results or not results['ids']:
                return

            updated_metadatas = []
            ids_to_update = []
            
            now = datetime.now()
            
            for i, meta in enumerate(results['metadatas']):
                last_accessed = datetime.fromisoformat(meta.get("last_accessed", meta.get("timestamp")))
                hours_passed = (now - last_accessed).total_seconds() / 3600
                
                # Decay formula: S = S0 * e^(-decay_rate * t)
                old_salience = meta.get("salience", 0.5)
                decay_rate = meta.get("decay_rate", 0.1)
                new_salience = old_salience * math.exp(-decay_rate * (hours_passed / 24))  # Decay over days
                
                if new_salience != old_salience:
                    meta["salience"] = round(new_salience, 3)
                    updated_metadatas.append(meta)
                    ids_to_update.append(results['ids'][i])
            
            if ids_to_update:
                self.collection.update(
                    ids=ids_to_update,
                    metadatas=updated_metadatas
                )
                logger.info(f"📉 Applied forgetting curve to {len(ids_to_update)} memories.")
                
        except Exception as e:
            logger.error(f"Failed to apply forgetting curve: {e}")

    def get_active_memories(self, threshold: float = 0.1, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieve memories with salience above a certain threshold."""
        if not self.is_ready or not self.collection:
            return []
            
        try:
            # ChromaDB doesn't support complex filtering on metadata values in all versions easily, 
            # so we'll fetch and filter if needed or use where clause if supported.
            results = self.collection.get(
                where={"salience": {"$gt": threshold}},
                limit=limit
            )
            
            memories = []
            for i in range(len(results['documents'])):
                memories.append({
                    "text": results['documents'][i],
                    "metadata": results['metadatas'][i]
                })
            return memories
        except Exception as e:
            # Fallback to fetching all and filtering
            logger.warning(f"ChromaDB filtered get failed, falling back: {e}")
            all_mems = self.collection.get(limit=limit)
            filtered = []
            for i in range(len(all_mems['documents'])):
                if all_mems['metadatas'][i].get("salience", 1.0) > threshold:
                    filtered.append({
                        "text": all_mems['documents'][i],
                        "metadata": all_mems['metadatas'][i]
                    })
            return filtered

    def prune_memories(self, threshold: float = 0.05):
        """
        Tier 4: Autonomous Memory Pruning.
        Deletes memories that have decayed below a certain threshold.
        """
        if not self.is_ready or not self.collection:
            return
            
        try:
            results = self.collection.get(where={"salience": {"$lt": threshold}})
            if results and results['ids']:
                self.collection.delete(ids=results['ids'])
                logger.info(f"🧹 Pruned {len(results['ids'])} low-salience memories.")
        except Exception as e:
            logger.error(f"Failed to prune memories: {e}")

    def get_all_memories(self, limit: int = 100) -> List[str]:
        """Retrieve the most recent memories."""
        if not self.is_ready or not self.collection:
            return []
        
        try:
            results = self.collection.get(limit=limit)
            return results.get('documents', [])
        except Exception as e:
            logger.error(f"Failed to retrieve all memories: {e}")
            return []

def get_chroma_system(user_name: str, **kwargs) -> ChromaMemorySystem:
    """Helper for coordinator initialization."""
    return ChromaMemorySystem(user_name=user_name)
