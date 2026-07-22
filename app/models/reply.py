"""
Pydantic model representing a Tweet Reply.
"""
from typing import List
from pydantic import BaseModel, Field


class Reply(BaseModel):
    """Reply data structure matching replies.csv schema."""

    reply_id: str
    tweet_id: str
    username: str
    display_name: str
    text: str
    language: str = ""
    created_at: str
    likes: int = 0
    media: List[str] = Field(default_factory=list)

    def to_csv_dict(self) -> dict:
        """Converts model to dictionary with stringified media list for CSV formatting."""
        data = self.model_dump()
        data["media"] = ";".join(self.media) if self.media else ""
        return data
