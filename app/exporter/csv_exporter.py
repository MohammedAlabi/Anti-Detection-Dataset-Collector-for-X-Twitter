"""
CSV Exporter & State Checkpointing module.
Handles atomic append operations, deduplication, and progress saving to CSV files.
"""
import json
import pandas as pd
from pathlib import Path
from typing import List, Set, Optional
from app.utils.config import settings
from app.utils.logger import logger
from app.models.tweet import Tweet
from app.models.reply import Reply
from app.models.user import User
from app.models.media import Media
from app.models.state import ScraperState


class CSVExporter:
    """Handles thread-safe CSV dataset storage, deduplication, and checkpointing."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.data_dir = data_dir or (settings.BASE_DIR / settings.DATA_DIR)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.tweets_csv = self.data_dir / "tweets.csv"
        self.replies_csv = self.data_dir / "replies.csv"
        self.users_csv = self.data_dir / "users.csv"
        self.media_csv = self.data_dir / "media.csv"
        self.state_json = self.data_dir / "state.json"

        self._init_csv_files()

        # Deduplication sets loaded from existing CSV files
        self.existing_tweet_ids: Set[str] = self._load_existing_ids(self.tweets_csv, "tweet_id")
        self.existing_reply_ids: Set[str] = self._load_existing_ids(self.replies_csv, "reply_id")
        self.existing_usernames: Set[str] = self._load_existing_ids(self.users_csv, "username")
        self.existing_media_ids: Set[str] = self._load_existing_ids(self.media_csv, "media_id")

    def _init_csv_files(self) -> None:
        """Initializes empty CSV files with header columns if not present."""
        headers = {
            self.tweets_csv: [
                "tweet_id", "username", "display_name", "text", "language", "created_at",
                "likes", "retweets", "quotes", "replies", "views",
                "hashtags", "mentions", "links", "tweet_url"
            ],
            self.replies_csv: [
                "reply_id", "tweet_id", "username", "display_name", "text", "language",
                "created_at", "likes", "media"
            ],
            self.users_csv: [
                "username", "display_name", "followers", "following",
                "verified", "bio", "location", "joined_date", "profile_image"
            ],
            self.media_csv: [
                "media_id", "tweet_id", "type", "file_name", "original_url", "local_path"
            ],
        }
        for file_path, cols in headers.items():
            if not file_path.exists() or file_path.stat().st_size == 0:
                df = pd.DataFrame(columns=cols)
                df.to_csv(file_path, index=False, encoding="utf-8-sig")

    def _load_existing_ids(self, csv_file: Path, id_column: str) -> Set[str]:
        """Loads unique IDs from existing CSV file for deduplication."""
        if csv_file.exists() and csv_file.stat().st_size > 0:
            try:
                df = pd.read_csv(csv_file, usecols=[id_column], dtype=str)
                return set(df[id_column].dropna().unique())
            except Exception as e:
                logger.warning(f"Could not load IDs from {csv_file.name}: {e}")
        return set()

    def append_tweets(self, tweets: List[Tweet]) -> int:
        """Appends new unique tweets to tweets.csv."""
        new_tweets = [t.to_csv_dict() for t in tweets if t.tweet_id not in self.existing_tweet_ids]
        if not new_tweets:
            return 0

        df = pd.DataFrame(new_tweets)
        df.to_csv(self.tweets_csv, mode="a", header=False, index=False, encoding="utf-8-sig")

        for t in tweets:
            self.existing_tweet_ids.add(t.tweet_id)

        logger.info(f"Saved {len(new_tweets)} new tweets to {self.tweets_csv.name}")
        return len(new_tweets)

    def append_replies(self, replies: List[Reply]) -> int:
        """Appends new unique replies to replies.csv."""
        new_replies = [r.to_csv_dict() for r in replies if r.reply_id not in self.existing_reply_ids]
        if not new_replies:
            return 0

        df = pd.DataFrame(new_replies)
        df.to_csv(self.replies_csv, mode="a", header=False, index=False, encoding="utf-8-sig")

        for r in replies:
            self.existing_reply_ids.add(r.reply_id)

        logger.info(f"Saved {len(new_replies)} new replies to {self.replies_csv.name}")
        return len(new_replies)

    def save_user(self, user: User) -> bool:
        """Saves user profile to users.csv if not existing, or updates existing row."""
        user_dict = user.to_csv_dict()
        if user.username in self.existing_usernames:
            try:
                df = pd.read_csv(self.users_csv, dtype=str)
                df = df[df["username"] != user.username]
                df = pd.concat([df, pd.DataFrame([user_dict])], ignore_index=True)
                df.to_csv(self.users_csv, index=False, encoding="utf-8-sig")
                return True
            except Exception as e:
                logger.error(f"Error updating user {user.username} in CSV: {e}")
                return False
        else:
            df = pd.DataFrame([user_dict])
            df.to_csv(self.users_csv, mode="a", header=False, index=False, encoding="utf-8-sig")
            self.existing_usernames.add(user.username)
            logger.info(f"Saved user profile @{user.username} to {self.users_csv.name}")
            return True

    def append_media(self, media_items: List[Media]) -> int:
        """Appends new media metadata items to media.csv."""
        new_media = [m.to_csv_dict() for m in media_items if m.media_id not in self.existing_media_ids]
        if not new_media:
            return 0

        df = pd.DataFrame(new_media)
        df.to_csv(self.media_csv, mode="a", header=False, index=False, encoding="utf-8-sig")

        for m in media_items:
            self.existing_media_ids.add(m.media_id)

        logger.info(f"Saved {len(new_media)} media records to {self.media_csv.name}")
        return len(new_media)

    def save_state(self, state: ScraperState) -> None:
        """Saves checkpoint state to data/state.json."""
        state.update_timestamp()
        data = state.model_dump()
        data["processed_tweet_ids"] = list(data["processed_tweet_ids"])
        with open(self.state_json, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.debug(f"Saved checkpoint state to {self.state_json.name}")

    def load_state(self) -> Optional[ScraperState]:
        """Loads checkpoint state from data/state.json if available."""
        if not self.state_json.exists():
            return None
        try:
            with open(self.state_json, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["processed_tweet_ids"] = set(data.get("processed_tweet_ids", []))
            return ScraperState(**data)
        except Exception as e:
            logger.error(f"Error loading state from {self.state_json.name}: {e}")
            return None

    def clean_dataset(
        self,
        username: Optional[str] = None,
        clean_data: bool = False,
        clean_media: bool = False,
        clean_user_session: bool = False,
        clean_all: bool = False,
    ) -> None:
        """
        Cleans dataset CSVs, media directories, or login session state.
        Supports targeting a specific username.
        """
        import shutil

        # If no specific flags set, default behavior depends on parameters
        if not clean_data and not clean_media and not clean_user_session and not clean_all:
            if username:
                clean_data = True
                clean_media = True
            else:
                clean_all = True

        if clean_all:
            logger.info("Performing total dataset & media cleanup...")
            for f in self.data_dir.glob("*"):
                if f.is_file():
                    f.unlink()
            media_dir = settings.BASE_DIR / settings.MEDIA_DIR
            if media_dir.exists():
                shutil.rmtree(media_dir)
                media_dir.mkdir(parents=True, exist_ok=True)
            self._init_csv_files()
            try:
                from app.exporter.summary_generator import DatasetSummaryGenerator
                summary_gen = DatasetSummaryGenerator(self.data_dir)
                summary_gen.generate_summary()
            except Exception as e:
                logger.warning(f"Could not update summary reports after clean_all: {e}")
            print("Successfully cleaned ALL datasets, checkpoints, and media files.")
            return

        if clean_user_session:
            session_file = settings.BASE_DIR / settings.STORAGE_STATE_PATH
            if session_file.exists():
                session_file.unlink()
                print("Successfully removed active login session (storage_state.json).")

        clean_user = username.lstrip("@").strip() if username else None

        if clean_user:
            logger.info(f"Performing targeted cleanup for user @{clean_user}...")
            # 1. Clean Data CSVs
            if clean_data:
                target_tweet_ids = set()

                # Collect target user's tweet IDs and remove from tweets.csv
                if self.tweets_csv.exists() and self.tweets_csv.stat().st_size > 0:
                    df_tweets = pd.read_csv(self.tweets_csv, dtype=str)
                    user_tweets = df_tweets[df_tweets["username"].str.lower() == clean_user.lower()]
                    target_tweet_ids = set(user_tweets["tweet_id"].dropna().tolist())

                    df_tweets = df_tweets[df_tweets["username"].str.lower() != clean_user.lower()]
                    df_tweets.to_csv(self.tweets_csv, index=False, encoding="utf-8-sig")

                # Remove from replies.csv (where author is target user OR parent tweet belongs to target user)
                if self.replies_csv.exists() and self.replies_csv.stat().st_size > 0:
                    df_replies = pd.read_csv(self.replies_csv, dtype=str)
                    mask_user = df_replies["username"].str.lower() == clean_user.lower()
                    mask_parent = df_replies["tweet_id"].isin(target_tweet_ids)
                    df_replies = df_replies[~(mask_user | mask_parent)]
                    df_replies.to_csv(self.replies_csv, index=False, encoding="utf-8-sig")

                # Remove from users.csv
                if self.users_csv.exists() and self.users_csv.stat().st_size > 0:
                    df_users = pd.read_csv(self.users_csv, dtype=str)
                    df_users = df_users[df_users["username"].str.lower() != clean_user.lower()]
                    df_users.to_csv(self.users_csv, index=False, encoding="utf-8-sig")

                # Remove from media.csv
                if self.media_csv.exists() and self.media_csv.stat().st_size > 0:
                    df_media = pd.read_csv(self.media_csv, dtype=str)
                    mask_media_path = df_media["local_path"].str.contains(rf"media[\\/]{clean_user}[\\/]", case=False, regex=True)
                    mask_media_tweet = df_media["tweet_id"].isin(target_tweet_ids)
                    df_media = df_media[~(mask_media_path | mask_media_tweet)]
                    df_media.to_csv(self.media_csv, index=False, encoding="utf-8-sig")

                # Clear state if matching
                state = self.load_state()
                if state and state.target_username.lower() == clean_user.lower():
                    if self.state_json.exists():
                        self.state_json.unlink()

                print(f"Successfully cleaned CSV dataset records for @{clean_user}.")

            # 2. Clean User Media Directory
            if clean_media:
                user_media_dir = settings.BASE_DIR / settings.MEDIA_DIR / clean_user
                if user_media_dir.exists():
                    shutil.rmtree(user_media_dir)
                    print(f"Successfully removed media folder for @{clean_user}.")

        # Regenerate summary files after clean operation
        try:
            from app.exporter.summary_generator import DatasetSummaryGenerator
            summary_gen = DatasetSummaryGenerator(self.data_dir)
            summary_gen.generate_summary()
        except Exception as e:
            logger.warning(f"Could not update summary reports after clean: {e}")
