"""
Main CLI Application entry point for X (Twitter) Dataset Collector.

Commands:
    python main.py login
    python main.py --user username
    python main.py --resume
    python main.py --export csv
"""
import sys
import argparse
import asyncio
from typing import Optional
from app.scraper.browser import BrowserManager
from app.scraper.tweet_scraper import TweetScraper
from app.exporter.csv_exporter import CSVExporter
from app.exporter.summary_generator import DatasetSummaryGenerator
from app.exporter.media_downloader import MediaDownloader
from app.utils.logger import logger
from app.utils.config import settings, load_user_config


async def handle_login() -> None:
    """Launches interactive browser login session."""
    manager = BrowserManager()
    await manager.interactive_login()


async def handle_scrape(
    username: str,
    resume: bool = False,
    lang: str = "ar",
    limit: Optional[int] = None,
    save_media: bool = True,
) -> None:
    """Runs scraper pipeline for target username."""
    exporter = CSVExporter()
    media_downloader = MediaDownloader()
    scraper = TweetScraper(exporter, media_downloader)
    await scraper.run(username, resume=resume, lang=lang, limit=limit, save_media=save_media)

    # Auto-generate summary files after scrape
    try:
        summary_gen = DatasetSummaryGenerator()
        summary_gen.generate_summary()
    except Exception as e:
        logger.warning(f"Could not auto-generate dataset summary: {e}")


def handle_export_summary() -> None:
    """Displays dataset statistics summary and generates dataset_summary files."""
    summary_gen = DatasetSummaryGenerator()
    stats = summary_gen.generate_summary()

    print("\n" + "=" * 60)
    print("           X (Twitter) Dataset Storage Summary           ")
    print("=" * 60)
    print(f" - Total Tweets Extracted: {stats.get('total_tweets', 0)}")
    print(f" - Total Replies Extracted: {stats.get('total_replies', 0)}")
    print(f" - Total Accounts        : {stats.get('total_users', 0)}")
    print(f" - Total Media Records   : {stats.get('total_media_records', 0)}")
    print("-" * 60)

    for fname, size_kb in stats.get("file_sizes_kb", {}).items():
        print(f" - {fname:<15}: {size_kb:>8.2f} KB")

    print("-" * 60)
    print("Generated summary files in data/:")
    print(" - data/dataset_summary.json")
    print(" - data/dataset_summary.md")
    print("=" * 60 + "\n")


async def ensure_valid_session() -> bool:
    """Ensures valid login session exists, triggering interactive login if missing."""
    session_file = settings.BASE_DIR / settings.STORAGE_STATE_PATH
    if not session_file.exists():
        print("\n" + "=" * 60)
        print("Login session not found (storage_state.json missing).")
        print("Launching interactive browser login...")
        print("=" * 60 + "\n")
        await handle_login()
        if not session_file.exists():
            print("Login failed or cancelled. Cannot proceed with scraping.")
            return False
    return True


def prompt_config_confirmation(cfg: dict) -> dict:
    """Displays current settings from config.json and asks user for confirmation [Y/n]."""
    username = cfg.get("target_username") or "Yemen_PM"
    limit = cfg.get("limit")
    lang = cfg.get("lang", "ar")
    save_media = cfg.get("save_media", True)

    limit_str = str(limit) if limit else "Un-limited"
    media_str = "true" if save_media else "false"

    print("\n" + "=" * 60)
    print("             Current Scraper Configurations (config.json)      ")
    print("=" * 60)
    print(f" - Target Username : {username}")
    print(f" - Tweet Limit     : {limit_str}")
    print(f" - Content Language: {lang}")
    print(f" - Save Media Files: {media_str}")
    print("=" * 60)

    try:
        choice = input("Do you want to proceed with these configurations? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        choice = "y"

    if choice in ["", "y", "yes"]:
        return {
            "target_username": username,
            "limit": limit,
            "lang": lang,
            "save_media": save_media,
        }

    # User chose 'n' - Prompt interactively for new settings
    print("\n--- Enter Custom Configurations ---")
    try:
        new_user = input(f"Target Username [{username}]: ").strip() or username

        limit_input = input(f"Tweet Limit [{limit_str}] (number or Enter for unlimited): ").strip()
        if limit_input:
            try:
                new_limit = int(limit_input)
            except ValueError:
                new_limit = None
        else:
            new_limit = limit

        new_lang = input(f"Content Language [ar/en] [{lang}]: ").strip().lower() or lang
        if new_lang not in ["ar", "en"]:
            new_lang = "ar"

        media_input = input(f"Save Media? [y/n] [{media_str}]: ").strip().lower()
        if media_input:
            new_save_media = media_input in ["y", "yes", "true", "1"]
        else:
            new_save_media = save_media
    except (EOFError, KeyboardInterrupt):
        new_user, new_limit, new_lang, new_save_media = username, limit, lang, save_media

    updated_cfg = {
        "target_username": new_user,
        "limit": new_limit,
        "lang": new_lang,
        "save_media": new_save_media,
        "headless": True,
    }

    try:
        import json
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(updated_cfg, f, indent=2)
        print("Updated config.json successfully!")
    except Exception as e:
        logger.warning(f"Could not update config.json: {e}")

    return updated_cfg


def parse_bool_arg(val: str) -> bool:
    """Helper to convert string arguments like 'true'/'false' to boolean."""
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ["true", "1", "t", "yes", "y"]:
        return True
    elif s in ["false", "0", "f", "no", "n"]:
        return False
    raise argparse.ArgumentTypeError(f"Invalid boolean value: {val} (expected true/false)")


def handle_gui(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Launches FastAPI Web Dashboard GUI server and opens browser."""
    import uvicorn
    import webbrowser
    url = f"http://{host}:{port}"
    print("\n" + "=" * 60)
    print("       Launching X Dataset Collector Web Dashboard GUI       ")
    print(f"       Opening browser at: {url}       ")
    print("=" * 60 + "\n")
    webbrowser.open(url)
    uvicorn.run("app.gui.server:app", host=host, port=port, reload=False, log_level="warning")


def main() -> None:
    """CLI argument parser and dispatcher."""
    user_cfg = load_user_config()

    parser = argparse.ArgumentParser(
        description="X (Twitter) Dataset Collector for AI Model Training"
    )

    parser.add_argument(
        "command",
        nargs="?",
        choices=["login", "clean", "gui"],
        help="Command to execute: login (browser auth), clean (reset datasets/media), or gui (web dashboard)",
    )

    parser.add_argument(
        "--user",
        "-u",
        type=str,
        default=None,
        help="Target X username to collect tweets or clean (e.g. OpenAI)",
    )

    parser.add_argument(
        "--lang",
        "-l",
        type=str,
        default=None,
        choices=["ar", "en"],
        help="Preferred language for X content (default: ar)",
    )

    parser.add_argument(
        "--limit",
        "-n",
        type=int,
        default=None,
        help="Maximum number of tweets to collect (default: un-limited)",
    )

    parser.add_argument(
        "--save-media",
        type=parse_bool_arg,
        default=None,
        help="Whether to download media files to disk (default: true)",
    )

    parser.add_argument(
        "--resume",
        "-r",
        action="store_true",
        help="Resume scraping session from last saved checkpoint in data/state.json",
    )

    parser.add_argument(
        "--export",
        "-e",
        choices=["csv"],
        help="Display dataset export summary and statistics",
    )

    # Clean subcommand specific flags
    parser.add_argument(
        "--data",
        action="store_true",
        help="When used with 'clean': removes CSV dataset records and state.json for target user or overall",
    )

    parser.add_argument(
        "--media",
        action="store_true",
        help="When used with 'clean': removes downloaded media files/folders for target user or overall",
    )

    parser.add_argument(
        "--session",
        action="store_true",
        help="When used with 'clean': removes active storage_state.json login session",
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="When used with 'clean': performs complete wipe of all data, media, and sessions",
    )

    args = parser.parse_args()

    if args.command == "login":
        asyncio.run(handle_login())
    elif args.command == "gui":
        handle_gui()
    elif args.command == "clean":
        exporter = CSVExporter()
        exporter.clean_dataset(
            username=args.user or user_cfg.get("target_username"),
            clean_data=args.data,
            clean_media=args.media,
            clean_user_session=args.session,
            clean_all=args.all,
        )
    elif args.export == "csv":
        handle_export_summary()
    else:
        # Checking if user specified any explicit scraping flags
        explicit_user = len(sys.argv) > 1 and not args.command and not args.export

        if not explicit_user:
            # Direct 'python main.py' run -> Interactive Config & Session Check
            valid = asyncio.run(ensure_valid_session())
            if not valid:
                return

            active_cfg = prompt_config_confirmation(user_cfg)
            asyncio.run(
                handle_scrape(
                    username=active_cfg["target_username"],
                    resume=args.resume,
                    lang=active_cfg["lang"],
                    limit=active_cfg["limit"],
                    save_media=active_cfg["save_media"],
                )
            )
        else:
            # Command line args passed explicitly
            valid = asyncio.run(ensure_valid_session())
            if not valid:
                return

            target_user = args.user or user_cfg.get("target_username", "Yemen_PM")
            target_lang = args.lang or user_cfg.get("lang", "ar")
            target_limit = args.limit if args.limit is not None else user_cfg.get("limit")
            target_save_media = args.save_media if args.save_media is not None else user_cfg.get("save_media", True)

            asyncio.run(
                handle_scrape(
                    username=target_user,
                    resume=args.resume,
                    lang=target_lang,
                    limit=target_limit,
                    save_media=target_save_media,
                )
            )


if __name__ == "__main__":
    main()
