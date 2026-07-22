"""
Main Tweet & Profile Scraper module.
Handles user profile feed extraction, infinite scroll, media download, checkpointing, and resume pipeline.
"""
import asyncio
from typing import Optional
from playwright.async_api import async_playwright
from app.parser.user_parser import UserParser
from app.parser.tweet_parser import TweetParser
from app.scraper.reply_scraper import ReplyScraper
from app.scraper.browser import BrowserManager
from app.exporter.csv_exporter import CSVExporter
from app.exporter.media_downloader import MediaDownloader
from app.models.state import ScraperState
from app.utils.config import settings
from app.utils.logger import logger


class TweetScraper:
    """Orchestrates tweet timeline scraping, user profile parsing, reply collection, and checkpointing."""

    def __init__(self, exporter: CSVExporter, media_downloader: MediaDownloader) -> None:
        self.exporter = exporter
        self.media_downloader = media_downloader
        self.reply_scraper = ReplyScraper(exporter, media_downloader)
        self.browser_manager = BrowserManager()

    async def run(self, username: str, resume: bool = False, lang: str = "ar", limit: Optional[int] = None, save_media: bool = True) -> None:
        """
        Executes full scraping process for specified user.
        """
        clean_username = username.lstrip("@").strip()
        limit_str = f"Limit={limit}" if limit else "Un-limited"
        logger.info(f"Starting X dataset collection for @{clean_username} (Resume={resume}, Lang={lang}, {limit_str}, SaveMedia={save_media})...")

        # Load state if resuming
        state: ScraperState
        if resume:
            loaded_state = self.exporter.load_state()
            if loaded_state and loaded_state.target_username == clean_username:
                state = loaded_state
                logger.info(
                    f"Resuming task for @{clean_username}. Already processed {len(state.processed_tweet_ids)} tweets."
                )
            else:
                logger.warning(f"No existing resume state found for @{clean_username}. Starting fresh.")
                state = ScraperState(target_username=clean_username)
        else:
            state = ScraperState(target_username=clean_username)

        # Validate authentication session state
        is_valid = await self.browser_manager.validate_session()
        if not is_valid:
            return

        async with async_playwright() as p:
            context = await self.browser_manager.get_authenticated_context(p, headless=settings.HEADLESS, lang=lang)
            page = await context.new_page()

            # 1. Parse & Save User Profile
            profile_url = f"https://x.com/{clean_username}?lang={lang}"
            logger.info(f"Navigating to user profile: {profile_url}")
            await page.goto(profile_url, wait_until="domcontentloaded", timeout=40000)
            await asyncio.sleep(3)
            try:
                await page.wait_for_selector('article[data-testid="tweet"]', timeout=20000)
            except Exception as e:
                logger.warning(f"Wait for tweets selector note: {e}")

            user_model = await UserParser.parse_profile_page(page, clean_username)
            if user_model:
                self.exporter.save_user(user_model)

            # 2. Infinite Scroll Feed Scraping
            logger.info("Beginning feed infinite scroll for tweets...")
            last_height = await page.evaluate("document.body.scrollHeight")
            unprocessed_buffer = 0
            scroll_attempts_without_new = 0

            while scroll_attempts_without_new < 5:
                if limit and state.scraped_tweets_count >= limit:
                    logger.info(f"Reached requested limit of {limit} tweets. Stopping scrape smoothly.")
                    break

                articles = await page.query_selector_all('article[data-testid="tweet"]')
                new_tweets_found = 0

                for article in articles:
                    if limit and state.scraped_tweets_count >= limit:
                        break

                    tweet, raw_media = await TweetParser.parse_tweet_element(article)
                    if not tweet or tweet.username.lower() != clean_username.lower():
                        continue

                    if tweet.tweet_id in state.processed_tweet_ids:
                        continue

                    # New unique tweet found
                    state.processed_tweet_ids.add(tweet.tweet_id)
                    new_tweets_found += 1
                    unprocessed_buffer += 1

                    # Save Tweet to CSV
                    self.exporter.append_tweets([tweet])
                    state.scraped_tweets_count += 1

                    # Download Tweet Media
                    if raw_media:
                        media_records = await self.media_downloader.download_media(
                            username=clean_username, tweet_id=tweet.tweet_id, media_items=raw_media, save_media=save_media
                        )
                        self.exporter.append_media(media_records)

                    # Deep Scrape Tweet Replies on a separate page session
                    reply_page = await context.new_page()
                    target_tweet_url = f"{tweet.tweet_url}?lang={lang}" if "?lang=" not in tweet.tweet_url else tweet.tweet_url
                    replies = await self.reply_scraper.scrape_tweet_replies(
                        page=reply_page,
                        username=clean_username,
                        tweet_id=tweet.tweet_id,
                        tweet_url=target_tweet_url,
                        save_media=save_media,
                    )
                    await reply_page.close()
                    state.scraped_replies_count += len(replies)

                    # Save Progress State every CHECKPOINT_INTERVAL tweets
                    if unprocessed_buffer >= settings.CHECKPOINT_INTERVAL:
                        self.exporter.save_state(state)
                        unprocessed_buffer = 0
                        logger.info(
                            f"[Checkpoint] Progress saved: {state.scraped_tweets_count} tweets, "
                            f"{state.scraped_replies_count} replies."
                        )

                    if limit and state.scraped_tweets_count >= limit:
                        break

                if limit and state.scraped_tweets_count >= limit:
                    logger.info(f"Reached requested limit of {limit} tweets. Stopping scrape smoothly.")
                    break

                if new_tweets_found > 0:
                    scroll_attempts_without_new = 0
                else:
                    scroll_attempts_without_new += 1

                # Scroll down
                await page.evaluate("window.scrollBy(0, 1200)")
                await BrowserManager.random_delay(settings.MIN_DELAY, settings.MAX_DELAY)

                new_height = await page.evaluate("document.body.scrollHeight")
                if new_height == last_height and new_tweets_found == 0:
                    scroll_attempts_without_new += 1
                last_height = new_height

            # Mark state completed
            state.is_completed = True
            self.exporter.save_state(state)
            await context.close()

            logger.info("=" * 60)
            logger.info(f"Dataset collection for @{clean_username} completed successfully!")
            logger.info(f"Total Tweets Extracted: {state.scraped_tweets_count}")
            logger.info(f"Total Replies Extracted: {state.scraped_replies_count}")
            logger.info("=" * 60)
