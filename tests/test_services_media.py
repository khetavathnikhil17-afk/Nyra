"""Tests for services/media_service.py."""

import pytest
from unittest.mock import patch, MagicMock


class TestMediaServiceInit:
    @pytest.mark.asyncio
    async def test_initialize_sets_flag(self):
        from services.media_service import MediaService

        ms = MediaService()
        await ms.initialize()
        assert ms._initialized is True

    @pytest.mark.asyncio
    async def test_initialize_without_pillow(self):
        from services.media_service import MediaService

        ms = MediaService()
        with patch.dict("sys.modules", {"PIL": None, "PIL.Image": None}):
            await ms.initialize()
        assert ms._initialized is True

    @pytest.mark.asyncio
    async def test_shutdown_clears_flag(self):
        from services.media_service import MediaService

        ms = MediaService()
        await ms.initialize()
        await ms.shutdown()
        assert ms._initialized is False


class TestMediaServiceMetadata:
    @pytest.mark.asyncio
    async def test_get_image_metadata_without_pillow(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = False
        result = await ms.get_image_metadata(b"fake-data")
        assert result == {"error": "Pillow not available"}

    @pytest.mark.asyncio
    async def test_get_image_metadata_with_pillow(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = True

        mock_img = MagicMock()
        mock_img.format = "PNG"
        mock_img.mode = "RGB"
        mock_img.width = 100
        mock_img.height = 200
        mock_img._getexif.return_value = None

        mock_pil = MagicMock()
        mock_pil.Image.open.return_value = mock_img

        with patch("builtins.__import__", return_value=mock_pil):
            result = await ms.get_image_metadata(b"fake-png-data")

        assert result["format"] == "PNG"
        assert result["mode"] == "RGB"
        assert result["width"] == 100
        assert result["height"] == 200
        assert result["size_bytes"] == len(b"fake-png-data")

    @pytest.mark.asyncio
    async def test_get_image_metadata_exception(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = True

        with patch("builtins.__import__", side_effect=RuntimeError("bad image")):
            result = await ms.get_image_metadata(b"\x00")
        assert "error" in result


class TestMediaServiceResize:
    @pytest.mark.asyncio
    async def test_resize_returns_data_without_pillow(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = False
        data = b"fake-image"
        result = await ms.resize_image(data)
        assert result is data

    @pytest.mark.asyncio
    async def test_resize_returns_original_if_already_small(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = True

        mock_img = MagicMock()
        mock_img.width = 100
        mock_img.height = 100

        with patch("builtins.__import__", side_effect=_mock_pil_import(mock_img)):
            result = await ms.resize_image(b"data", max_width=1024, max_height=1024)
        assert result == b"data"

    @pytest.mark.asyncio
    async def test_resize_returns_data_on_exception(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = True

        with patch("builtins.__import__", side_effect=RuntimeError("resize fail")):
            result = await ms.resize_image(b"data")
        assert result == b"data"


class TestMediaServiceThumbnail:
    @pytest.mark.asyncio
    async def test_thumbnail_returns_data_without_pillow(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = False
        data = b"thumb-data"
        result = await ms.create_thumbnail(data)
        assert result is data

    @pytest.mark.asyncio
    async def test_thumbnail_exception_returns_data(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = True

        with patch("builtins.__import__", side_effect=RuntimeError("thumb fail")):
            result = await ms.create_thumbnail(b"data")
        assert result == b"data"


class TestMediaServiceMediaInfo:
    @pytest.mark.asyncio
    async def test_get_media_info_image(self):
        from services.media_service import MediaService

        ms = MediaService()
        ms._has_pillow = False
        info = await ms.get_media_info("image/png", b"data")
        assert info["content_type"] == "image/png"
        assert info["size_bytes"] == 4
        assert info["error"] == "Pillow not available"

    @pytest.mark.asyncio
    async def test_get_media_info_audio(self):
        from services.media_service import MediaService

        ms = MediaService()
        info = await ms.get_media_info("audio/mp3", b"data")
        assert info["type"] == "audio"

    @pytest.mark.asyncio
    async def test_get_media_info_video(self):
        from services.media_service import MediaService

        ms = MediaService()
        info = await ms.get_media_info("video/mp4", b"data")
        assert info["type"] == "video"

    @pytest.mark.asyncio
    async def test_get_media_info_document(self):
        from services.media_service import MediaService

        ms = MediaService()
        info = await ms.get_media_info("application/pdf", b"data")
        assert info["type"] == "document"


def _mock_pil_import(mock_img):
    """Return a side_effect for __import__ that returns mock_img for PIL.Image."""
    _import_count = [0]

    def _import(name, *args, **kwargs):
        if name == "PIL":
            mod = MagicMock()
            return mod
        if name == "PIL.Image":
            mod = MagicMock()
            mod.Image.open.return_value = mock_img
            return mod
        if name == "PIL.ExifTags":
            mod = MagicMock()
            mod.TAGS = {}
            return mod
        return __builtins__.__import__(name, *args, **kwargs) if hasattr(__builtins__, "__import__") else MagicMock()

    return _import
