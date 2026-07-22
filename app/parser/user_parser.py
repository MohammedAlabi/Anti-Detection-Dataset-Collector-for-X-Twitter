"""
Parser module for X (Twitter) User Profile pages.
Extracts user metadata, follower counts, bio, verification status, and profile images.
"""
import re
from typing import Optional
from playwright.async_api import Page
from app.models.user import User
from app.utils.logger import logger


class UserParser:
    """Parses X user profile DOM elements."""

    @staticmethod
    async def parse_profile_page(page: Page, username: str) -> Optional[User]:
        """
        Parses profile page elements for the given username.
        """
        clean_username = username.lstrip("@").strip()
        try:
            # Wait for profile header elements
            await page.wait_for_selector('[data-testid="UserName"]', timeout=15000)

            # Display Name
            display_name_elem = page.locator('[data-testid="UserName"]')
            display_name_text = await display_name_elem.inner_text() if await display_name_elem.count() > 0 else clean_username
            display_name = display_name_text.split("\n")[0] if display_name_text else clean_username

            # Bio
            bio_elem = page.locator('[data-testid="UserDescription"]')
            bio = await bio_elem.inner_text() if await bio_elem.count() > 0 else ""

            # Location
            location_elem = page.locator('[data-testid="UserLocation"]')
            location = await location_elem.inner_text() if await location_elem.count() > 0 else ""

            # Joined Date
            joined_elem = page.locator('[data-testid="UserJoinDate"]')
            joined_date = await joined_elem.inner_text() if await joined_elem.count() > 0 else ""

            # Verified Status
            verified_elem = page.locator('[data-testid="UserName"] svg[aria-label*="Verified"]')
            verified = (await verified_elem.count()) > 0

            # Following & Followers
            following_count = 0
            followers_count = 0

            following_elem = page.locator(f'a[href="/{clean_username}/following"]')
            if await following_elem.count() > 0:
                following_text = await following_elem.inner_text()
                following_count = UserParser._parse_stat_number(following_text)

            followers_elem = page.locator(f'a[href="/{clean_username}/verified_followers"], a[href="/{clean_username}/followers"]')
            if await followers_elem.count() > 0:
                followers_text = await followers_elem.inner_text()
                followers_count = UserParser._parse_stat_number(followers_text)

            # Profile Image URL
            avatar_elem = page.locator('img[src*="profile_images"]')
            profile_image = ""
            if await avatar_elem.count() > 0:
                profile_image = await avatar_elem.first.get_attribute("src") or ""

            user = User(
                username=clean_username,
                display_name=display_name,
                followers=followers_count,
                following=following_count,
                verified=verified,
                bio=bio,
                location=location,
                joined_date=joined_date,
                profile_image=profile_image,
            )
            logger.info(f"Successfully parsed profile for @{clean_username}")
            return user

        except Exception as e:
            logger.error(f"Error parsing user profile for @{clean_username}: {e}")
            return User(
                username=clean_username,
                display_name=clean_username,
            )

    @staticmethod
    def _parse_stat_number(text: str) -> int:
        """Parses counts like '1.2K', '5M', '10,500' into integers."""
        if not text:
            return 0
        match = re.search(r"([\d.,]+)\s*([KkMmBb]?)", text)
        if not match:
            return 0
        num_str, multiplier = match.groups()
        num_str = num_str.replace(",", "")
        try:
            val = float(num_str)
            mult = multiplier.upper()
            if mult == "K":
                val *= 1_000
            elif mult == "M":
                val *= 1_000_000
            elif mult == "B":
                val *= 1_000_000_000
            return int(val)
        except ValueError:
            return 0
