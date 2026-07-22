"""
DOM & Media Parser module for X Tweets.
Extracts tweet attributes, metrics, links, hashtags, mentions, and media URLs.
"""
import re
from typing import Dict, List, Tuple, Optional
from playwright.async_api import ElementHandle
from app.models.tweet import Tweet
from app.utils.logger import logger


class TweetParser:
    """Parses individual Tweet DOM elements (`article[data-testid="tweet"]`)."""

    @staticmethod
    async def parse_tweet_element(tweet_elem: ElementHandle) -> Tuple[Optional[Tweet], List[Dict[str, str]]]:
        """
        Parses a single tweet article element.
        Returns a tuple of (Tweet model, list of raw media items).
        """
        try:
            # Tweet Link & ID
            time_elem = await tweet_elem.query_selector('time')
            if not time_elem:
                return None, []

            created_at = await time_elem.get_attribute('datetime') or ""
            link_elem = await time_elem.query_selector('xpath=ancestor::a[1]')
            href = await link_elem.get_attribute('href') if link_elem else ""

            if not href or '/status/' not in href:
                return None, []

            tweet_id = href.split('/status/')[1].split('?')[0].split('/')[0]
            tweet_url = f"https://x.com{href.split('?')[0]}"
            username = href.split('/')[1]

            # Display Name
            user_elem = await tweet_elem.query_selector('[data-testid="User-Name"]')
            display_name = username
            if user_elem:
                user_text = await user_elem.inner_text()
                display_name = user_text.split('\n')[0]

            # Tweet Text & Language
            text_elem = await tweet_elem.query_selector('[data-testid="tweetText"]')
            text = await text_elem.inner_text() if text_elem else ""
            language = (await text_elem.get_attribute('lang')) if text_elem else ""

            # Extract hashtags, mentions, links
            hashtags = re.findall(r'#\w+', text)
            mentions = re.findall(r'@\w+', text)

            links: List[str] = []
            if text_elem:
                anchor_elems = await text_elem.query_selector_all('a[href]')
                for a in anchor_elems:
                    url = await a.get_attribute('href')
                    if url and not url.startswith('/') and not url.startswith('#'):
                        links.append(url)

            # Metrics (Reply, Retweet, Like, View)
            replies = await TweetParser._extract_metric(tweet_elem, '[data-testid="reply"]')
            retweets = await TweetParser._extract_metric(tweet_elem, '[data-testid="retweet"]')
            likes = await TweetParser._extract_metric(tweet_elem, '[data-testid="like"]')
            views_str = await TweetParser._extract_metric_raw(tweet_elem, 'a[href*="/analytics"]')

            # Media items extraction
            media_items: List[Dict[str, str]] = []

            # Images
            img_elems = await tweet_elem.query_selector_all('[data-testid="tweetPhoto"] img')
            for img in img_elems:
                src = await img.get_attribute('src')
                if src and 'media' in src:
                    # Upgrade format to high quality if possible
                    clean_src = re.sub(r'name=\w+', 'name=large', src)
                    media_items.append({'url': clean_src, 'type': 'photo'})

            # Videos / GIFs
            video_elems = await tweet_elem.query_selector_all('video')
            for vid in video_elems:
                src = await vid.get_attribute('src')
                poster = await vid.get_attribute('poster')
                video_url = src or poster or ""
                if video_url:
                    m_type = 'animated_gif' if 'tweet_video_thumb' in video_url else 'video'
                    media_items.append({'url': video_url, 'type': m_type})

            tweet = Tweet(
                tweet_id=tweet_id,
                username=username,
                display_name=display_name,
                text=text,
                language=language or "",
                created_at=created_at,
                likes=likes,
                retweets=retweets,
                quotes=0,
                replies=replies,
                views=views_str or "0",
                hashtags=hashtags,
                mentions=mentions,
                links=links,
                tweet_url=tweet_url,
            )

            return tweet, media_items

        except Exception as e:
            logger.debug(f"Error parsing tweet DOM element: {e}")
            return None, []

    @staticmethod
    async def _extract_metric(tweet_elem: ElementHandle, selector: str) -> int:
        """Helper to parse numeric metrics from tweet buttons."""
        elem = await tweet_elem.query_selector(selector)
        if not elem:
            return 0
        text = await elem.inner_text()
        return TweetParser._parse_metric_text(text)

    @staticmethod
    async def _extract_metric_raw(tweet_elem: ElementHandle, selector: str) -> str:
        """Helper to parse raw metric text strings (like views)."""
        elem = await tweet_elem.query_selector(selector)
        if not elem:
            return "0"
        return (await elem.inner_text()).strip() or "0"

    @staticmethod
    def _parse_metric_text(text: str) -> int:
        """Converts strings like '1.5K', '2M' to int."""
        if not text:
            return 0
        match = re.search(r'([\d.,]+)\s*([KkMmBb]?)', text)
        if not match:
            return 0
        num_str, multiplier = match.groups()
        num_str = num_str.replace(',', '')
        try:
            val = float(num_str)
            mult = multiplier.upper()
            if mult == 'K':
                val *= 1_000
            elif mult == 'M':
                val *= 1_000_000
            elif mult == 'B':
                val *= 1_000_000_000
            return int(val)
        except ValueError:
            return 0
