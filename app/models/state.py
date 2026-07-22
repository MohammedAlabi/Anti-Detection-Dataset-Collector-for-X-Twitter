"""
Pydantic model for tracking scraping progress state to enable resume capability.
"""
from typing import Set, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class ScraperState(BaseModel):
    """Scraper progress state model stored in data/state.json."""

    target_username: str = ""
    processed_tweet_ids: Set[str] = Field(default_factory=set)
    last_scraped_at: Optional[str] = None
    scraped_tweets_count: int = 0
    scraped_replies_count: int = 0
    is_completed: bool = False

    def update_timestamp(self) -> None:
        """Updates last_scraped_at timestamp to current UTC string."""
        self.last_scraped_at = datetime.utcnow().isoformat()
