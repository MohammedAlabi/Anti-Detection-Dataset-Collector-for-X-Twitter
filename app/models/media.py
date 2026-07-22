"""
Pydantic model representing Media assets (images, videos, gifs).
"""
from pydantic import BaseModel


class Media(BaseModel):
    """Media asset metadata matching media.csv schema."""

    media_id: str
    tweet_id: str
    type: str  # image, video, animated_gif
    file_name: str
    original_url: str
    local_path: str

    def to_csv_dict(self) -> dict:
        """Converts media model to CSV-ready dictionary."""
        return self.model_dump()
