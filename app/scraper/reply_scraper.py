"""
Scraper module for deep Tweet replies extraction using Infinite Scroll.
"""
import asyncio
from typing import List
from playwright.async_api import Page
from app.parser.reply_parser import ReplyParser
from app.exporter.csv_exporter import CSVExporter
from app.exporter.media_downloader import MediaDownloader
from app.scraper.browser import BrowserManager
from app.utils.logger import logger
from app.models.reply import Reply


class ReplyScraper:
    """Scrapes deep tweet replies from tweet detail pages."""

    def __init__(self, exporter: CSVExporter, media_downloader: MediaDownloader) -> None:
        self.exporter = exporter
        self.media_downloader = media_downloader

    async def scrape_tweet_replies(
        self, page: Page, username: str, tweet_id: str, tweet_url: str, max_replies: int = 100, save_media: bool = True
    ) -> List[Reply]:
        """
        Navigates to tweet detail page and extracts replies using infinite scroll.
        """
        logger.info(f"Opening tweet detail page to scrape replies: {tweet_url}")
        collected_replies: List[Reply] = []
        seen_reply_ids = set()

        try:
            await page.goto(tweet_url, wait_until="domcontentloaded", timeout=40000)
            await asyncio.sleep(3)

            last_height = await page.evaluate("document.body.scrollHeight")
            no_new_replies_count = 0

            while len(collected_replies) < max_replies and no_new_replies_count < 3:
                # Query all tweet/reply article elements
                articles = await page.query_selector_all('article[data-testid="tweet"]')
                found_in_scroll = 0

                for article in articles:
                    reply, media_urls = await ReplyParser.parse_reply_element(article, tweet_id)
                    if reply and reply.reply_id not in seen_reply_ids and reply.reply_id not in self.exporter.existing_reply_ids:
                        seen_reply_ids.add(reply.reply_id)
                        collected_replies.append(reply)
                        found_in_scroll += 1

                        # Download reply media if any
                        if media_urls:
                            formatted_media = [{"url": u, "type": "photo"} for u in media_urls]
                            media_records = await self.media_downloader.download_media(
                                username=username, tweet_id=reply.reply_id, media_items=formatted_media, save_media=save_media
                            )
                            self.exporter.append_media(media_records)

                if found_in_scroll > 0:
                    self.exporter.append_replies(collected_replies)
                    no_new_replies_count = 0
                else:
                    no_new_replies_count += 1

                # Scroll down
                await page.evaluate("window.scrollBy(0, 1000)")
                await BrowserManager.random_delay(1.5, 3.0)

                new_height = await page.evaluate("document.body.scrollHeight")
                if new_height == last_height:
                    no_new_replies_count += 1
                last_height = new_height

            logger.info(f"Collected {len(collected_replies)} replies for Tweet ID {tweet_id}")
            return collected_replies

        except Exception as e:
            logger.error(f"Error scraping replies for tweet {tweet_id}: {e}")
            return collected_replies
