"""
Dataset Summary Generator module.
Analyzes scraped CSV datasets and exports analytical reports to dataset_summary.json & dataset_summary.md.
"""
import json
import pandas as pd
from pathlib import Path
from typing import Dict, Any, Optional
from app.utils.config import settings
from app.utils.logger import logger


class DatasetSummaryGenerator:
    """Generates analytics summary reports for AI training datasets."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.data_dir = data_dir or (settings.BASE_DIR / settings.DATA_DIR)
        self.tweets_csv = self.data_dir / "tweets.csv"
        self.replies_csv = self.data_dir / "replies.csv"
        self.users_csv = self.data_dir / "users.csv"
        self.media_csv = self.data_dir / "media.csv"

        self.summary_json = self.data_dir / "dataset_summary.json"
        self.summary_md = self.data_dir / "dataset_summary.md"

    def generate_summary(self) -> Dict[str, Any]:
        """
        Analyzes CSV dataset files and outputs summary reports.
        Returns dictionary containing calculated summary stats.
        """
        stats: Dict[str, Any] = {
            "total_tweets": 0,
            "total_replies": 0,
            "total_users": 0,
            "total_media_records": 0,
            "engagement": {
                "total_likes": 0,
                "total_retweets": 0,
                "total_quotes": 0,
                "total_replies": 0,
            },
            "language_breakdown": {},
            "media_breakdown": {
                "photo": 0,
                "video": 0,
                "animated_gif": 0,
                "downloaded_files": 0,
                "links_only": 0,
            },
            "users_list": [],
            "top_hashtags": [],
            "file_sizes_kb": {},
        }

        # 1. Tweets Analysis
        if self.tweets_csv.exists() and self.tweets_csv.stat().st_size > 0:
            try:
                df_tweets = pd.read_csv(self.tweets_csv, dtype=str)
                stats["total_tweets"] = len(df_tweets)
                stats["file_sizes_kb"]["tweets.csv"] = round(self.tweets_csv.stat().st_size / 1024, 2)

                # Engagement totals
                for col in ["likes", "retweets", "quotes", "replies"]:
                    if col in df_tweets.columns:
                        numeric_vals = pd.to_numeric(df_tweets[col], errors="coerce").fillna(0)
                        stats["engagement"][f"total_{col}"] = int(numeric_vals.sum())

                # Languages
                if "language" in df_tweets.columns:
                    lang_counts = df_tweets["language"].replace("", "unknown").value_counts().to_dict()
                    stats["language_breakdown"]["tweets"] = {str(k): int(v) for k, v in lang_counts.items()}

                # Hashtags
                if "hashtags" in df_tweets.columns:
                    all_tags = []
                    for tags_str in df_tweets["hashtags"].dropna():
                        if tags_str:
                            all_tags.extend([t.strip() for t in tags_str.split(",") if t.strip()])
                    if all_tags:
                        top_tags = pd.Series(all_tags).value_counts().head(10).to_dict()
                        stats["top_hashtags"] = [{ "tag": str(k), "count": int(v)} for k, v in top_tags.items()]

            except Exception as e:
                logger.error(f"Error parsing tweets.csv for summary: {e}")

        # 2. Replies Analysis
        if self.replies_csv.exists() and self.replies_csv.stat().st_size > 0:
            try:
                df_replies = pd.read_csv(self.replies_csv, dtype=str)
                stats["total_replies"] = len(df_replies)
                stats["file_sizes_kb"]["replies.csv"] = round(self.replies_csv.stat().st_size / 1024, 2)

                if "language" in df_replies.columns:
                    lang_counts = df_replies["language"].replace("", "unknown").value_counts().to_dict()
                    stats["language_breakdown"]["replies"] = {str(k): int(v) for k, v in lang_counts.items()}
            except Exception as e:
                logger.error(f"Error parsing replies.csv for summary: {e}")

        # 3. Users Analysis
        if self.users_csv.exists() and self.users_csv.stat().st_size > 0:
            try:
                df_users = pd.read_csv(self.users_csv, dtype=str)
                stats["total_users"] = len(df_users)
                stats["file_sizes_kb"]["users.csv"] = round(self.users_csv.stat().st_size / 1024, 2)
                if "username" in df_users.columns:
                    stats["users_list"] = df_users["username"].tolist()
            except Exception as e:
                logger.error(f"Error parsing users.csv for summary: {e}")

        # 4. Media Analysis
        if self.media_csv.exists() and self.media_csv.stat().st_size > 0:
            try:
                df_media = pd.read_csv(self.media_csv, dtype=str)
                stats["total_media_records"] = len(df_media)
                stats["file_sizes_kb"]["media.csv"] = round(self.media_csv.stat().st_size / 1024, 2)

                if "type" in df_media.columns:
                    type_counts = df_media["type"].value_counts().to_dict()
                    for k, v in type_counts.items():
                        stats["media_breakdown"][str(k)] = int(v)

                if "local_path" in df_media.columns:
                    downloaded_count = 0
                    links_only_count = 0
                    for path_str in df_media["local_path"].dropna():
                        if path_str and path_str.strip() != "not_downloaded":
                            p = Path(path_str.strip())
                            if p.exists() and p.is_file():
                                downloaded_count += 1
                            else:
                                links_only_count += 1
                        else:
                            links_only_count += 1

                    stats["media_breakdown"]["downloaded_files"] = downloaded_count
                    stats["media_breakdown"]["links_only"] = links_only_count

            except Exception as e:
                logger.error(f"Error parsing media.csv for summary: {e}")

        # Save dataset_summary.json
        with open(self.summary_json, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)

        # Save dataset_summary.md
        md_content = self._format_markdown_report(stats)
        with open(self.summary_md, "w", encoding="utf-8") as f:
            f.write(md_content)

        logger.debug(f"Generated summary reports: {self.summary_json.name} & {self.summary_md.name}")
        return stats

    def _format_markdown_report(self, stats: Dict[str, Any]) -> str:
        """Formats summary statistics dictionary into a clean GitHub Flavored Markdown report."""
        users_str = ", ".join([f"@{u}" for u in stats.get("users_list", [])]) or "None"
        eng = stats.get("engagement", {})
        mb = stats.get("media_breakdown", {})
        langs = stats.get("language_breakdown", {})

        md = []
        md.append("# 📊 X (Twitter) Dataset Analytics Summary")
        md.append("")
        md.append("## 📈 Overall Dataset Metrics")
        md.append("")
        md.append(f"- **Total Tweets Extracted**: `{stats['total_tweets']}`")
        md.append(f"- **Total Replies Extracted**: `{stats['total_replies']}`")
        md.append(f"- **Target Accounts Collected**: `{stats['total_users']}` ({users_str})")
        md.append(f"- **Total Media Records**: `{stats['total_media_records']}`")
        md.append("")
        md.append("## 💬 Engagement Metrics")
        md.append("")
        md.append(f"- **Total Likes**: `{eng.get('total_likes', 0):,}`")
        md.append(f"- **Total Retweets**: `{eng.get('total_retweets', 0):,}`")
        md.append(f"- **Total Quotes**: `{eng.get('total_quotes', 0):,}`")
        md.append(f"- **Total Replies**: `{eng.get('total_replies', 0):,}`")
        md.append("")
        md.append("## 🌐 Content Language Breakdown")
        md.append("")
        if "tweets" in langs:
            md.append("### Tweets Language:")
            for l, count in langs["tweets"].items():
                md.append(f"- `{l}`: {count} tweets")
        if "replies" in langs:
            md.append("### Replies Language:")
            for l, count in langs["replies"].items():
                md.append(f"- `{l}`: {count} replies")
        md.append("")
        md.append("## 🖼️ Media Breakdown")
        md.append("")
        md.append(f"- **Photos**: `{mb.get('photo', 0)}`")
        md.append(f"- **Videos**: `{mb.get('video', 0)}`")
        md.append(f"- **GIFs**: `{mb.get('animated_gif', 0)}`")
        md.append(f"- **Downloaded Files**: `{mb.get('downloaded_files', 0)}`")
        md.append(f"- **Logged Links Only**: `{mb.get('links_only', 0)}`")
        md.append("")

        if stats.get("top_hashtags"):
            md.append("## 🏷️ Top Hashtags")
            md.append("")
            for item in stats["top_hashtags"]:
                md.append(f"- `{item['tag']}`: {item['count']} occurrences")
            md.append("")

        md.append("## 📁 File Storage Sizes")
        md.append("")
        for fname, size_kb in stats.get("file_sizes_kb", {}).items():
            md.append(f"- `{fname}`: `{size_kb} KB`")
        md.append("")

        return "\n".join(md)
