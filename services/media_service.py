"""
Media Service — Image and media processing.

Handles image resizing, format conversion, thumbnail generation,
and media metadata extraction.
"""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("nyra.services.media")


class MediaService:
    """
    Processes uploaded media files.

    In production, integrate with Pillow for images,
    ffmpeg-python for audio/video, and cloud services
    for heavy processing.
    """

    def __init__(self) -> None:
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize media processing capabilities."""
        try:
            from PIL import Image
            self._has_pillow = True
        except ImportError:
            self._has_pillow = False
            logger.warning(
                "Pillow not installed — image processing disabled",
            )
        self._initialized = True

    async def shutdown(self) -> None:
        """Cleanup resources."""
        self._initialized = False

    async def get_image_metadata(
        self,
        data: bytes,
    ) -> Dict[str, Any]:
        """Extract metadata from an image."""
        if not self._has_pillow:
            return {"error": "Pillow not available"}

        try:
            from PIL import Image
            from PIL.ExifTags import TAGS

            img = Image.open(io.BytesIO(data))
            metadata: Dict[str, Any] = {
                "format": img.format,
                "mode": img.mode,
                "width": img.width,
                "height": img.height,
                "size_bytes": len(data),
            }

            # Extract EXIF if available
            exif_data = {}
            if hasattr(img, "_getexif") and img._getexif():
                for tag_id, value in img._getexif().items():
                    tag = TAGS.get(tag_id, tag_id)
                    exif_data[str(tag)] = str(value)
            if exif_data:
                metadata["exif"] = exif_data

            return metadata
        except Exception as exc:
            logger.warning("Image metadata extraction failed: %s", exc)
            return {"error": str(exc)}

    async def resize_image(
        self,
        data: bytes,
        max_width: int = 1024,
        max_height: int = 1024,
        *,
        quality: int = 85,
    ) -> bytes:
        """Resize an image to fit within max dimensions."""
        if not self._has_pillow:
            return data

        try:
            from PIL import Image

            img = Image.open(io.BytesIO(data))

            # Calculate new size maintaining aspect ratio
            ratio = min(max_width / img.width, max_height / img.height)
            if ratio >= 1:
                return data  # Already small enough

            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

            output = io.BytesIO()
            img_format = img.format or "JPEG"
            save_kwargs: Dict[str, Any] = {"format": img_format}
            if img_format in ("JPEG", "WEBP"):
                save_kwargs["quality"] = quality
                save_kwargs["optimize"] = True

            img.save(output, **save_kwargs)
            return output.getvalue()
        except Exception as exc:
            logger.warning("Image resize failed: %s", exc)
            return data

    async def create_thumbnail(
        self,
        data: bytes,
        size: Tuple[int, int] = (128, 128),
    ) -> bytes:
        """Create a square thumbnail from an image."""
        if not self._has_pillow:
            return data

        try:
            from PIL import Image

            img = Image.open(io.BytesIO(data))

            # Center-crop to square
            min_dim = min(img.width, img.height)
            left = (img.width - min_dim) // 2
            top = (img.height - min_dim) // 2
            img = img.crop((left, top, left + min_dim, top + min_dim))

            # Resize to thumbnail size
            img = img.resize(size, Image.Resampling.LANCZOS)

            output = io.BytesIO()
            img_format = img.format or "JPEG"
            save_kwargs: Dict[str, Any] = {"format": img_format}
            if img_format in ("JPEG", "WEBP"):
                save_kwargs["quality"] = 80
                save_kwargs["optimize"] = True

            img.save(output, **save_kwargs)
            return output.getvalue()
        except Exception as exc:
            logger.warning("Thumbnail creation failed: %s", exc)
            return data

    async def get_media_info(
        self,
        content_type: str,
        data: bytes,
    ) -> Dict[str, Any]:
        """Get general media information."""
        info: Dict[str, Any] = {
            "content_type": content_type,
            "size_bytes": len(data),
        }

        if content_type.startswith("image/"):
            info.update(await self.get_image_metadata(data))
        elif content_type.startswith("audio/"):
            info["type"] = "audio"
        elif content_type.startswith("video/"):
            info["type"] = "video"
        else:
            info["type"] = "document"

        return info
