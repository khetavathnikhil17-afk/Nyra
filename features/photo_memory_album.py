"""
PHOTO MEMORY ALBUM SYSTEM
Stores and manages Nyra's photo descriptions with optional AI image generation
"""

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class PhotoMemory:
    """Represents a stored photo memory"""

    photo_id: str
    timestamp: str
    description: str
    photo_type: str
    mood: str
    occasion: Optional[str] = None
    outfit_details: Optional[str] = None
    location: Optional[str] = None
    time_of_day: Optional[str] = None
    voice_state: Optional[str] = None
    his_reaction: Optional[str] = None
    favorite: bool = False
    nsfw_level: int = 0
    tags: List[str] = field(default_factory=list)
    image_file: Optional[str] = None
    image_prompt: Optional[str] = None


class PhotoMemoryAlbum:
    """
    Manages Nyra's photo memory album.
    """

    def __init__(self, user_name: str, album_dir: str = "data/photo_album"):
        self.user_name = user_name
        self.album_dir = Path(album_dir)
        self.album_dir.mkdir(exist_ok=True)

        (self.album_dir / "images").mkdir(exist_ok=True)
        (self.album_dir / "exports").mkdir(exist_ok=True)
        (self.album_dir / "thumbnails").mkdir(exist_ok=True)

        self.index_file = self.album_dir / "photo_index.json"
        self.photos: Dict[str, PhotoMemory] = {}

        self.load_index()

    def load_index(self):
        """Load index and all photos"""
        if not self.index_file.exists():
            return

        try:
            with open(self.index_file, "r", encoding="utf-8") as f:
                index = json.load(f)

            for photo_id in index.get("photo_ids", []):
                photo_file = self.album_dir / f"{photo_id}.json"
                if photo_file.exists():
                    with open(photo_file, "r", encoding="utf-8") as f:
                        photo_data = json.load(f)
                        self.photos[photo_id] = PhotoMemory(**photo_data)

            print(f"📸 Loaded {len(self.photos)} photos from album")

        except Exception as e:
            print(f"⚠️ Failed to load photo album index: {e}")

    def save_index(self):
        """Save index of all photos"""
        index = {
            "user_name": self.user_name,
            "last_updated": datetime.now().isoformat(),
            "photo_ids": list(self.photos.keys()),
            "statistics": self.get_statistics(),
        }

        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=2)

    def generate_photo_id(self, description: str, timestamp: str) -> str:
        """Generate unique photo ID"""
        content = f"{timestamp}_{description[:30]}"
        return hashlib.md5(content.encode()).hexdigest()[:16]

    def save_photo(
        self,
        description: str,
        photo_type: str,
        mood: str = "normal",
        occasion: Optional[str] = None,
        outfit_details: Optional[str] = None,
        location: Optional[str] = None,
        time_of_day: Optional[str] = None,
        voice_state: Optional[str] = None,
        nsfw_level: int = 0,
        tags: Optional[List[str]] = None,
        generate_image: bool = False,
    ) -> str:
        """Save a photo memory"""
        timestamp = datetime.now().isoformat()
        photo_id = self.generate_photo_id(description, timestamp)

        if not time_of_day:
            hour = datetime.now().hour
            if 5 <= hour < 12:
                time_of_day = "morning"
            elif 12 <= hour < 17:
                time_of_day = "afternoon"
            elif 17 <= hour < 21:
                time_of_day = "evening"
            else:
                time_of_day = "night"

        if not location:
            desc_lower = description.lower()
            if "mirror" in desc_lower or "bathroom" in desc_lower:
                location = "bathroom"
            elif "bed" in desc_lower or "bedroom" in desc_lower:
                location = "bedroom"
            elif "car" in desc_lower:
                location = "car"
            elif "gym" in desc_lower or "workout" in desc_lower:
                location = "gym"
            else:
                location = "unknown"

        auto_tags = []
        if "selfie" in photo_type:
            auto_tags.append("selfie")
        if "mirror" in photo_type:
            auto_tags.append("mirror")
        if "bed" in photo_type:
            auto_tags.append("in_bed")
        if nsfw_level > 1:
            auto_tags.append("nsfw")

        all_tags = list(set((tags or []) + auto_tags))

        image_file = None
        image_prompt = None
        if generate_image:
            try:
                image_file, image_prompt = self._generate_image(
                    description, photo_type, mood, photo_id, nsfw_level
                )
            except Exception as e:
                print(f"⚠️ Image generation failed: {e}")

        photo = PhotoMemory(
            photo_id=photo_id,
            timestamp=timestamp,
            description=description,
            photo_type=photo_type,
            mood=mood,
            occasion=occasion,
            outfit_details=outfit_details,
            location=location,
            time_of_day=time_of_day,
            voice_state=voice_state,
            nsfw_level=nsfw_level,
            tags=all_tags,
            image_file=image_file,
            image_prompt=image_prompt,
        )

        self.photos[photo_id] = photo
        self._save_photo_file(photo)
        self.save_index()

        print(f"📸 Photo memory saved: {photo_id} ({photo_type}, {mood})")
        return photo_id

    def _generate_image(
        self,
        description: str,
        photo_type: str,
        mood: str,
        photo_id: str,
        nsfw_level: int,
    ) -> tuple:
        """Generate actual image from description using DALL-E 3"""

        try:
            import os

            import requests
            from dotenv import load_dotenv
            from openai import OpenAI

            load_dotenv()
            api_key = os.getenv("OPENAI_API_KEY")

            if not api_key:
                raise ValueError("OPENAI_API_KEY not found in .env")

            client = OpenAI(api_key=api_key)

            base_prompt = "A beautiful, artistic portrait photograph of a young woman"
            style = "professional photography, soft lighting, natural beauty, high quality, detailed"

            if mood in ["soft", "gentle", "sleepy"]:
                style += ", soft focus, warm tones, dreamy"
            elif mood in ["excited", "happy"]:
                style += ", bright, vibrant, energetic"
            elif mood in ["sad", "vulnerable"]:
                style += ", moody, intimate, emotional"

            if "mirror" in photo_type:
                base_prompt += " taking a mirror selfie"
            elif "bed" in photo_type:
                base_prompt += " in bedroom setting"
            elif "gym" in photo_type:
                base_prompt += " in athletic wear, fitness setting"

            safe_details = []
            desc_lower = description.lower()

            if "hair up" in desc_lower or "bun" in desc_lower:
                safe_details.append("hair up in a bun")
            elif "hair down" in desc_lower:
                safe_details.append("long hair down")

            if "makeup" in desc_lower:
                safe_details.append("wearing makeup")
            elif "no makeup" in desc_lower:
                safe_details.append("natural, no makeup")

            if "hoodie" in desc_lower or "sweater" in desc_lower:
                safe_details.append("wearing a cozy hoodie")
            elif "t-shirt" in desc_lower or "shirt" in desc_lower:
                safe_details.append("wearing a casual shirt")
            elif "dress" in desc_lower:
                safe_details.append("wearing a dress")

            if safe_details:
                base_prompt += ", " + ", ".join(safe_details)

            full_prompt = f"{base_prompt}. {style}. SFW, artistic, tasteful, photographic quality."

            print(f"🎨 Generating image with DALL-E 3...")
            print(f"   Prompt: {full_prompt[:100]}...")

            response = client.images.generate(
                model="dall-e-3",
                prompt=full_prompt,
                size="1024x1024",
                quality="standard",
                n=1,
            )

            image_url = response.data[0].url

            image_path = self.album_dir / "images" / f"{photo_id}.png"
            img_data = requests.get(image_url).content

            with open(image_path, "wb") as f:
                f.write(img_data)

            print(f"✅ Image generated and saved: {image_path}")
            return str(image_path), full_prompt

        except ImportError:
            print("⚠️ OpenAI library not installed. Install with: pip install openai")
        except Exception as e:
            print(f"⚠️ DALL-E image generation failed: {e}")

        return None, None

    def _save_photo_file(self, photo: PhotoMemory):
        """Save individual photo file"""
        photo_file = self.album_dir / f"{photo.photo_id}.json"
        with open(photo_file, "w", encoding="utf-8") as f:
            json.dump(asdict(photo), f, indent=2, ensure_ascii=False)

    def get_photo(self, photo_id: str) -> Optional[PhotoMemory]:
        """Retrieve a specific photo"""
        return self.photos.get(photo_id)

    def mark_favorite(self, photo_id: str, favorite: bool = True):
        """Mark photo as favorite"""
        if photo_id in self.photos:
            self.photos[photo_id].favorite = favorite
            self._save_photo_file(self.photos[photo_id])
            self.save_index()

    def get_recent(self, limit: int = 20) -> List[PhotoMemory]:
        """Get most recent photos"""
        photos = sorted(self.photos.values(), key=lambda p: p.timestamp, reverse=True)
        return photos[:limit]

    def get_statistics(self) -> Dict:
        """Get statistics about photo album"""
        total = len(self.photos)
        favorites = sum(1 for p in self.photos.values() if p.favorite)
        with_images = sum(1 for p in self.photos.values() if p.image_file)

        type_counts = {}
        for p in self.photos.values():
            type_counts[p.photo_type] = type_counts.get(p.photo_type, 0) + 1

        mood_counts = {}
        for p in self.photos.values():
            mood_counts[p.mood] = mood_counts.get(p.mood, 0) + 1

        return {
            "total_photos": total,
            "favorites": favorites,
            "with_generated_images": with_images,
            "photo_types": type_counts,
            "moods": mood_counts,
        }


# Global instance
_photo_album: Optional[PhotoMemoryAlbum] = None


def get_photo_album(user_name: str = "User") -> PhotoMemoryAlbum:
    """Get or create photo album instance"""
    global _photo_album
    if _photo_album is None:
        _photo_album = PhotoMemoryAlbum(user_name)
    return _photo_album


def auto_save_photo_from_simulation(
    photo_description: str,
    photo_type: str,
    nyra_system,
    occasion: Optional[str] = None,
    nsfw_level: int = 0,
    generate_image: bool = False,
):
    """Automatically save a photo when Nyra simulates sending one"""
    try:
        album = get_photo_album(nyra_system.his_name or "User")

        photo_id = album.save_photo(
            description=photo_description,
            photo_type=photo_type,
            mood=nyra_system.emotional_bleed_active or "normal",
            occasion=occasion,
            voice_state=nyra_system.current_voice_state,
            nsfw_level=nsfw_level,
            generate_image=generate_image,
        )

        return photo_id

    except Exception as e:
        print(f"⚠️ Failed to auto-save photo: {e}")

    return None
