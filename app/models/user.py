"""
Pydantic model representing a User profile.
"""
from typing import Optional
from pydantic import BaseModel


class User(BaseModel):
    """User profile data structure matching users.csv schema."""

    username: str
    display_name: str
    followers: int = 0
    following: int = 0
    verified: bool = False
    bio: Optional[str] = ""
    location: Optional[str] = ""
    joined_date: Optional[str] = ""
    profile_image: Optional[str] = ""

    def to_csv_dict(self) -> dict:
        """Converts user model to CSV-ready dictionary."""
        return self.model_dump()
