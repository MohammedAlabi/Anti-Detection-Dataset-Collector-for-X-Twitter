"""
Pydantic model representing a Tweet.
"""
from typing import List
from pydantic import BaseModel, Field


class Tweet(BaseModel):
    """Tweet data structure matching tweets.csv schema."""

    tweet_id: str
    username: str
    display_name: str
    text: str
    language: str = ""
    created_at: str
    likes: int = 0
    retweets: int = 0
    quotes: int = 0
    replies: int = 0
    views: str = "0"
    hashtags: List[str] = Field(default_factory=list)
    mentions: List[str] = Field(default_factory=list)
    links: List[str] = Field(default_factory=list)
    tweet_url: str

    def to_csv_dict(self) -> dict:
        """Converts model to dictionary with stringified list fields for CSV compatibility."""
        data = self.model_dump()
        data["hashtags"] = ",".join(self.hashtags) if self.hashtags else ""
        data["mentions"] = ",".join(self.mentions) if self.mentions else ""
        data["links"] = ";".join(self.links) if self.links else ""
        return data
