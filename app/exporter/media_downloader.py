"""
Async Media Downloader module.
Downloads images, videos, and GIFs, organizing them in media/{username}/ directories.
"""
import uuid
import httpx
from pathlib import Path
from typing import List, Dict, Optional
from app.utils.config import settings
from app.utils.logger import logger
from app.models.media import Media


class MediaDownloader:
    """Async downloader for tweet images, videos, and GIFs."""

    def __init__(self, media_dir: Optional[Path] = None) -> None:
        self.base_media_dir = media_dir or (settings.BASE_DIR / settings.MEDIA_DIR)
        self.base_media_dir.mkdir(parents=True, exist_ok=True)

    async def download_media(
        self, username: str, tweet_id: str, media_items: List[Dict[str, str]], save_media: bool = True
    ) -> List[Media]:
        """
        Downloads media items for a given tweet.
        media_items expected structure: [{'url': '...', 'type': 'photo|video|animated_gif'}]
        """
        user_img_dir = self.base_media_dir / username / "images"
        user_vid_dir = self.base_media_dir / username / "videos"
        if save_media:
            user_img_dir.mkdir(parents=True, exist_ok=True)
            user_vid_dir.mkdir(parents=True, exist_ok=True)

        downloaded_records: List[Media] = []

        if not save_media:
            # Metadata only mode
            for item in media_items:
                original_url = item.get("url")
                media_type = item.get("type", "photo")
                if not original_url:
                    continue
                clean_url = original_url.split("?")[0]
                ext = clean_url.split(".")[-1].lower()
                if ext not in ["jpg", "jpeg", "png", "webp", "mp4", "gif"]:
                    ext = "mp4" if media_type in ["video", "animated_gif"] else "jpg"
                media_id = f"{tweet_id}_{uuid.uuid4().hex[:8]}"
                file_name = f"{media_id}.{ext}"
                record = Media(
                    media_id=media_id,
                    tweet_id=tweet_id,
                    type=media_type,
                    file_name=file_name,
                    original_url=original_url,
                    local_path="not_downloaded",
                )
                downloaded_records.append(record)
            return downloaded_records

        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for item in media_items:
                original_url = item.get("url")
                media_type = item.get("type", "photo")
                if not original_url:
                    continue

                # Clean file extension
                clean_url = original_url.split("?")[0]
                ext = clean_url.split(".")[-1].lower()
                if ext not in ["jpg", "jpeg", "png", "webp", "mp4", "gif"]:
                    ext = "mp4" if media_type in ["video", "animated_gif"] else "jpg"

                media_id = f"{tweet_id}_{uuid.uuid4().hex[:8]}"
                file_name = f"{media_id}.{ext}"

                target_dir = user_vid_dir if media_type in ["video", "animated_gif"] else user_img_dir
                local_file_path = target_dir / file_name

                try:
                    response = await client.get(original_url)
                    if response.status_code == 200:
                        with open(local_file_path, "wb") as f:
                            f.write(response.content)

                        try:
                            relative_path = str(local_file_path.relative_to(settings.BASE_DIR))
                        except ValueError:
                            relative_path = str(local_file_path)

                        record = Media(
                            media_id=media_id,
                            tweet_id=tweet_id,
                            type=media_type,
                            file_name=file_name,
                            original_url=original_url,
                            local_path=relative_path,
                        )
                        downloaded_records.append(record)
                        logger.debug(f"Downloaded {media_type} to {relative_path}")
                    else:
                        logger.warning(
                            f"Failed downloading media from {original_url}: Status {response.status_code}"
                        )
                except Exception as e:
                    logger.error(f"Error downloading media {original_url}: {e}")

        return downloaded_records
