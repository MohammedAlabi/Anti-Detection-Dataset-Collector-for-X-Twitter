"""
DOM & Media Parser module for Tweet Replies.
Extracts reply attributes, parent tweet ID, metrics, and reply media.
"""
from typing import List, Tuple, Optional
from playwright.async_api import ElementHandle
from app.models.reply import Reply
from app.utils.logger import logger


class ReplyParser:
    """Parses reply elements in Tweet detail threads."""

    @staticmethod
    async def parse_reply_element(
        reply_elem: ElementHandle, parent_tweet_id: str
    ) -> Tuple[Optional[Reply], List[str]]:
        """
        Parses a single reply element from tweet conversation thread.
        Returns a tuple of (Reply model, list of raw media URLs).
        """
        try:
            # Time & Link
            time_elem = await reply_elem.query_selector('time')
            if not time_elem:
                return None, []

            created_at = await time_elem.get_attribute('datetime') or ""
            link_elem = await time_elem.query_selector('xpath=ancestor::a[1]')
            href = await link_elem.get_attribute('href') if link_elem else ""

            if not href or '/status/' not in href:
                return None, []

            reply_id = href.split('/status/')[1].split('?')[0].split('/')[0]

            # Ignore if this is the main parent tweet itself
            if reply_id == parent_tweet_id:
                return None, []

            username = href.split('/')[1]

            # Display Name
            user_elem = await reply_elem.query_selector('[data-testid="User-Name"]')
            display_name = username
            if user_elem:
                user_text = await user_elem.inner_text()
                display_name = user_text.split('\n')[0]

            # Reply Text & Language
            text_elem = await reply_elem.query_selector('[data-testid="tweetText"]')
            text = await text_elem.inner_text() if text_elem else ""
            language = (await text_elem.get_attribute('lang')) if text_elem else ""

            # Likes Count
            like_elem = await reply_elem.query_selector('[data-testid="like"]')
            likes = 0
            if like_elem:
                like_text = await like_elem.inner_text()
                likes = ReplyParser._parse_int(like_text)

            # Media URLs
            media_urls: List[str] = []
            img_elems = await reply_elem.query_selector_all('[data-testid="tweetPhoto"] img')
            for img in img_elems:
                src = await img.get_attribute('src')
                if src:
                    media_urls.append(src)

            reply = Reply(
                reply_id=reply_id,
                tweet_id=parent_tweet_id,
                username=username,
                display_name=display_name,
                text=text,
                language=language or "",
                created_at=created_at,
                likes=likes,
                media=media_urls,
            )

            return reply, media_urls

        except Exception as e:
            logger.debug(f"Error parsing reply element: {e}")
            return None, []

    @staticmethod
    def _parse_int(text: str) -> int:
        """Parses metric count string into integer."""
        if not text:
            return 0
        try:
            return int(text.replace(',', '').strip())
        except ValueError:
            return 0
