"""
Browser & Playwright Session Manager.
Handles interactive login (storage_state export), session validation, anti-detection context initialization, and random delays.
"""
import random
import asyncio
from pathlib import Path
from typing import Optional
from playwright.async_api import async_playwright, BrowserContext, Playwright
from app.utils.config import settings
from app.utils.logger import logger


class BrowserManager:
    """Manages Playwright browser lifecycle, authenticated sessions, and stealth context."""

    def __init__(self, storage_state_path: Optional[Path] = None) -> None:
        self.storage_state_path = storage_state_path or (
            settings.BASE_DIR / settings.STORAGE_STATE_PATH
        )

    async def interactive_login(self) -> bool:
        """
        Launches headful browser for manual user login to X (Twitter) and saves storage_state.json.
        """
        logger.info("Opening Playwright browser for manual login to X (Twitter)...")
        logger.info("Please log in to your X account in the browser window.")

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--start-maximized",
                ],
            )
            context = await browser.new_context(
                viewport=None,
                locale="ar-SA",
                extra_http_headers={"Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7"},
            )
            page = await context.new_page()

            try:
                await page.goto("https://x.com/i/flow/login", wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                logger.warning(f"Navigation note: {e}")

            logger.info("Waiting for login completion in the browser...")
            logger.info("Log in to your X account. The session will be saved automatically once logged in.")

            # Wait for user confirmation or home page navigation
            max_wait_seconds = 300  # 5 minutes timeout
            start_time = asyncio.get_event_loop().time()

            while (asyncio.get_event_loop().time() - start_time) < max_wait_seconds:
                if page.is_closed():
                    logger.info("Browser window closed by user.")
                    break
                try:
                    current_url = page.url
                    if "home" in current_url or "explore" in current_url:
                        logger.info("Login detected via page navigation!")
                        await asyncio.sleep(3)  # Give time for cookies to populate
                        break
                except Exception:
                    break
                await asyncio.sleep(2)

            # Save state
            self.storage_state_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                await context.storage_state(path=str(self.storage_state_path))
                logger.info(f"Session saved successfully to {self.storage_state_path.name}")
            except Exception as e:
                logger.warning(f"Could not export storage state: {e}")

            try:
                await browser.close()
            except Exception:
                pass

            return True

    async def validate_session(self) -> bool:
        """
        Verifies if storage_state.json exists and contains a valid active X session.
        """
        if not self.storage_state_path.exists():
            logger.error("Login session not found.")
            print("\n" + "=" * 50)
            print("Login session not found.")
            print("Please run:\n")
            print("python main.py login")
            print("=" * 50 + "\n")
            return False

        logger.info(f"Validating existing session state from {self.storage_state_path.name}...")

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=settings.HEADLESS,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                context = await browser.new_context(
                    storage_state=str(self.storage_state_path),
                    locale="ar-SA",
                    extra_http_headers={"Accept-Language": "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7"},
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/122.0.0.0 Safari/537.36"
                    ),
                )
                page = await context.new_page()
                await page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(3)

                current_url = page.url
                is_logged_in = "login" not in current_url and "flow" not in current_url

                await browser.close()

                if is_logged_in:
                    logger.info("Session state validated successfully!")
                    return True
                else:
                    logger.warning(
                        "Session authentication cookies are missing or expired. "
                        "Re-login is required."
                    )
                    print("\n" + "=" * 60)
                    print("  تحذير: انتهت صلاحية جلسة التوثيق!")
                    print("  ملف storage_state.json موجود لكن بيانات التوثيق غير صالحة.")
                    print("")
                    print("  الحل: قم بتجديد الجلسة عبر:")
                    print("    CLI  → python main.py login")
                    print("    GUI  → اضغط زر 'تجديد الجلسة الآن' في لوحة التحكم")
                    print("=" * 60 + "\n")
                    return False
        except Exception as e:
            logger.error(f"Error validating session: {e}")
            print("\n" + "=" * 50)
            print("Login session validation failed.")
            print("Please run:\n")
            print("python main.py login")
            print("=" * 50 + "\n")
            return False

    async def get_authenticated_context(self, p: Playwright, headless: bool = True, lang: str = "ar") -> BrowserContext:
        """
        Creates an authenticated Playwright BrowserContext with storage_state.json and anti-detection flags.
        """
        if not self.storage_state_path.exists():
            raise FileNotFoundError(f"Storage state file {self.storage_state_path} missing.")

        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        locale_str = "ar-SA" if lang == "ar" else "en-US"
        accept_lang_str = (
            "ar-SA,ar;q=0.9,en-US;q=0.8,en;q=0.7"
            if lang == "ar"
            else "en-US,en;q=0.9,ar;q=0.7"
        )

        context = await browser.new_context(
            storage_state=str(self.storage_state_path),
            viewport={"width": 1280, "height": 800},
            locale=locale_str,
            extra_http_headers={"Accept-Language": accept_lang_str},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
        )
        return context

    @staticmethod
    async def random_delay(min_sec: Optional[float] = None, max_sec: Optional[float] = None) -> None:
        """Applies a random human-like sleep delay between min_sec and max_sec."""
        min_d = min_sec or settings.MIN_DELAY
        max_d = max_sec or settings.MAX_DELAY
        delay = random.uniform(min_d, max_d)
        logger.debug(f"Applying delay of {delay:.2f} seconds...")
        await asyncio.sleep(delay)
