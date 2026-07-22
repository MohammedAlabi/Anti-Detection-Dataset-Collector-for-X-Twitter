# X (Twitter) Dataset Collector for AI Training

A production-ready, modular, and scalable dataset scraper built with **Python 3.12+**, **Playwright**, **asyncio**, **Pydantic**, **pandas**, and **Loguru**. Specially designed to extract tweets, replies, user profiles, and media from X (Twitter) for AI/LLM model fine-tuning and training datasets without using SQL databases. All data is persisted strictly in CSV files.

---

##  Key Features
-  **Playwright Storage State Authentication**: Secure login flow via `python main.py login`. No plaintext credentials stored.
-  **Strict CSV Storage Policy**: No external database required (`tweets.csv`, `replies.csv`, `users.csv`, `media.csv`).
-  **Infinite Scroll Support**: Extracts deep tweet feeds and reply threads dynamically.
-  **Modern Web Dashboard GUI**: Interactive Glassmorphism Dark Mode Dashboard (`python main.py gui`) with live metrics cards, live log streaming, multi-user inputs, and an interactive CSV dataset table viewer.
-  **Smart Interactive Login & Session Checking**: Automatic session check on `python main.py`. Triggers interactive login if `storage_state.json` is missing or expired, followed by a configuration confirmation prompt (`[Y/n]`).
-  **Central Configuration (`config.json`)**: Pre-configure target username, tweet limit, language, and media settings for 1-click execution (`python main.py`).
-  **Multi-Language & Native Auto-Detection**: Supports `--lang ar` / `--lang en` and extracts the actual `language` attribute for every tweet and reply.
-  **Tweet Limit & Smooth Graceful Exit**: Set max tweet count using `--limit 50` or `-n 50`. Exits cleanly when limit is reached or when feed ends.
-  **Media Downloader Toggling**: Toggle physical media downloads on/off via `--save-media true/false` while continuing to log media URLs.
-  **Targeted User Clean Command**: Wipe data for a specific user using `python main.py clean --user Username` or clean `--data`, `--media`, `--session`, or `--all`.
-  **Progress Checkpointing & Resume**: Auto-saves state every 20 tweets (`data/state.json`) and supports `python main.py --resume`.
-  **Anti-Detection & Retry Logic**: Human-like random delays, stealth browser context settings, and exponential backoff retry.
-  **Clean Architecture & Type Safety**: SOLID principles, modular structure, and Pydantic schema validation.
-  **Anti-Detection & Stealth**: Human-like random delays, stealth browser context settings (`locale="ar-SA"`, `Accept-Language`), and exponential backoff retry.

---

##  Directory Structure

```text
twitter_ai_collector/
├── app/
│   ├── scraper/
│   │   ├── browser.py          # Playwright browser manager & session validator
│   │   ├── tweet_scraper.py    # User profile feed scraper & limit handler
│   │   └── reply_scraper.py    # Tweet thread detail reply scraper
│   ├── parser/
│   │   ├── tweet_parser.py    # Tweet DOM, language & media parser
│   │   ├── user_parser.py     # User metadata parser
│   │   └── reply_parser.py    # Reply DOM & language parser
│   ├── exporter/
│   │   ├── csv_exporter.py    # CSV writer, targeted cleaner & checkpoint manager
│   │   └── media_downloader.py# Async media downloader
│   ├── models/
│   │   ├── tweet.py           # Pydantic schema for Tweet (with language)
│   │   ├── reply.py           # Pydantic schema for Reply (with language)
│   │   ├── user.py            # Pydantic schema for User
│   │   ├── media.py           # Pydantic schema for Media
│   │   └── state.py           # Scraping state checkpoint model
│   └── utils/
│       ├── logger.py          # Loguru configuration
│       └── config.py          # Settings & config.json loader
├── data/                      # Saved CSV datasets, state checkpoint & summary reports
│   ├── dataset_summary.json   # Machine-readable analytics report
│   └── dataset_summary.md     # Markdown formatted analytics report
├── media/                     # Downloaded images & videos by username
├── logs/                      # Persistent application logs
├── config.json                # User settings (username, limit, lang, save_media)
├── config/                    # Environment settings
├── main.py                    # CLI entry point & interactive launcher
├── requirements.txt           # Python dependencies
└── README.md                  # Project documentation
```

---

##  Quick Start Guide

### 1. Installation

Clone the repository and install the dependencies:

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

### 2. Launching the Web Dashboard GUI (Recommended)

Launch the interactive Glassmorphism Dark Mode Web Dashboard:

```bash
python main.py gui
```

Your browser will automatically open to `http://127.0.0.1:8000`, allowing you to:
- Monitor total tweets, replies, users, and media in live animated metric cards.
- Configure target account(s), limits, language, and media downloads visually.
- Stream live terminal scraping logs step-by-step.
- Browse and search your scraped `tweets.csv`, `replies.csv`, `users.csv`, and `media.csv` datasets directly inside an interactive data viewer table.

### 3. Quick Execution (CLI Run)

Edit `config.json` with your desired target username and limits, then simply run:

```bash
python main.py
```

- If `storage_state.json` is missing, a browser window will open automatically for interactive login.
- Once logged in, the terminal will display your `config.json` settings and prompt:
  ```text
  Do you want to proceed with these configurations? [Y/n]:
  ```
- Pressing `Enter` or typing `y` starts scraping immediately. Typing `n` allows interactive input for custom settings.

---

##  CLI Commands & Usage Options

### Collecting Tweets for a Specific Account

```bash
python main.py --user target_username --limit 50 --lang ar
```

Options:
- `--user`, `-u`: Target X username (e.g. `target_username`, `OpenAI`).
- `--lang`, `-l`: Content language (`ar` or `en`, default: `ar`).
- `--limit`, `-n`: Maximum number of tweets to collect (e.g. `50`).
- `--save-media`: Download media files to disk (`true` or `false`, default: `true`).

### Toggling Media Downloads

```bash
# Collect tweets and download physical image/video files
python main.py --user OpenAI --save-media true

# Collect tweets without downloading media files (saves disk space & bandwidth)
python main.py --user OpenAI --save-media false
```

### Resuming Interrupted Collections

Resume directly from the last saved checkpoint (`data/state.json`):

```bash
python main.py --resume
```

### Targeted User Dataset Cleanup (`clean`)

```bash
# Clean ALL dataset CSV rows and media files for a specific user only
python main.py clean --user target_username

# Clean CSV dataset records only for a specific user
python main.py clean --user target_username --data

# Clean downloaded media files folder only for a specific user
python main.py clean --user target_username --media

# Clean active login session (storage_state.json)
python main.py clean --session

# Perform total wipe of ALL datasets, media, and sessions
python main.py clean --all
```

---

##  CSV Data Schemas

### `data/tweets.csv`
| Column | Type | Description |
|---|---|---|
| `tweet_id` | str | Unique Tweet ID |
| `username` | str | Tweet Author Username |
| `display_name` | str | Author Display Name |
| `text` | str | Full Tweet Text |
| `language` | str | Detected Language Code (`ar`, `en`, etc.) |
| `created_at` | str | UTC Timestamp |
| `likes` | int | Like Count |
| `retweets` | int | Retweet Count |
| `quotes` | int | Quote Count |
| `replies` | int | Reply Count |
| `views` | str | View Count |
| `hashtags` | str | Comma-separated hashtags |
| `mentions` | str | Comma-separated user mentions |
| `links` | str | Semicolon-separated external links |
| `tweet_url` | str | Direct Tweet URL |

### `data/replies.csv`
| Column | Type | Description |
|---|---|---|
| `reply_id` | str | Unique Reply ID |
| `tweet_id` | str | Parent Tweet ID |
| `username` | str | Reply Author Username |
| `display_name` | str | Reply Author Display Name |
| `text` | str | Reply Text Content |
| `language` | str | Detected Language Code (`ar`, `en`, etc.) |
| `created_at` | str | Reply Timestamp |
| `likes` | int | Reply Like Count |
| `media` | str | Semicolon-separated Media URLs |

### `data/users.csv`
| Column | Type | Description |
|---|---|---|
| `username` | str | X Username Handle |
| `display_name` | str | Account Display Name |
| `followers` | int | Followers Count |
| `following` | int | Following Count |
| `verified` | bool | Verification Badge Status |
| `bio` | str | Account Bio Description |
| `location` | str | User Location |
| `joined_date` | str | Account Creation Date |
| `profile_image` | str | Avatar Image URL |

### `data/media.csv`
| Column | Type | Description |
|---|---|---|
| `media_id` | str | Unique Media Asset ID |
| `tweet_id` | str | Parent Tweet/Reply ID |
| `type` | str | Media Type (`photo`, `video`, `animated_gif`) |
| `file_name` | str | Saved Local File Name |
| `original_url` | str | Original CDN Source URL |
| `local_path` | str | Relative Local Storage Path or `not_downloaded` |

---

## Configuration Options (`config.json`)

```json
{
  "target_username": "target_username",
  "limit": 10,
  "lang": "ar",
  "save_media": true,
  "headless": true
}
```

---

## License & Intellectual Property

> **Copyright (c) 2024-2026 Eng. Mohammed Ahmed Faisal Al-Abi — All Rights Reserved.**

This project is protected under a **Proprietary Software License**. All source code, architecture, documentation, and associated assets are the exclusive intellectual property of the author.

### What You CAN Do (Fair Use)
- Use for personal, non-commercial research or education
- Reference or cite in academic work (with attribution)
- Review the code for learning purposes
- Collect datasets for personal AI training (within X ToS)

### What You CANNOT Do
- Redistribute, sell, or commercially exploit this Software
- Create derivative works without written permission
- Remove or alter copyright notices
- Deploy as a SaaS or API service for others

> See the full **[LICENSE](./LICENSE)** and **[FAIR_USE.md](./FAIR_USE.md)** for complete details.

### Attribution (Required for all permitted uses)
```
Project  : X (Twitter) Dataset Collector
Author   : Eng. Mohammed Ahmed Faisal Al-Abi
Email    : eng.mohammedalabi@gmail.com
Source   : https://github.com/MohammedAlabi
```

---

## Author & Contact

<table>
  <tr>
    <td><strong>Name</strong></td>
    <td>Eng. Mohammed Ahmed Faisal Al-Abi</td>
  </tr>
  <tr>
    <td><strong>Email</strong></td>
    <td><a href="mailto:eng.mohammedalabi@gmail.com">eng.mohammedalabi@gmail.com</a></td>
  </tr>
  <tr>
    <td><strong>LinkedIn</strong></td>
    <td><a href="https://www.linkedin.com/in/mohammed-al-abi-8a6149424">mohammed-al-abi-8a6149424</a></td>
  </tr>
  <tr>
    <td><strong>GitHub</strong></td>
    <td><a href="https://github.com/MohammedAlabi">MohammedAlabi</a></td>
  </tr>
  <tr>
    <td><strong>Instagram</strong></td>
    <td><a href="https://www.instagram.com/eng.mohammedalabi/">@eng.mohammedalabi</a></td>
  </tr>
</table>

For commercial licensing, permission requests, or inquiries — reach out via email or LinkedIn.

---

> *This software is provided for educational and research purposes only. The author is not responsible for any misuse or violations of third-party terms of service.*
