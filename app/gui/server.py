"""
FastAPI Server for X (Twitter) Dataset Collector Web Dashboard GUI.
Provides REST API endpoints for scraping control, live summary stats, CSV data viewing, and interactive session login.
"""
import json
import asyncio
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, BackgroundTasks, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.utils.config import settings, load_user_config
from app.utils.logger import logger
from app.exporter.csv_exporter import CSVExporter
from app.exporter.media_downloader import MediaDownloader
from app.exporter.summary_generator import DatasetSummaryGenerator
from app.scraper.tweet_scraper import TweetScraper
from app.scraper.browser import BrowserManager

app = FastAPI(title="X Dataset Collector GUI", version="2.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global task status
scraping_status = {
    "is_running": False,
    "current_target": "",
    "message": "Idle",
    "logs": []
}


def add_log(msg: str) -> None:
    """Helper to store live GUI console logs."""
    import datetime
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    log_line = f"[{timestamp}] {msg}"
    scraping_status["logs"].append(log_line)
    if len(scraping_status["logs"]) > 200:
        scraping_status["logs"].pop(0)


class ScrapeRequest(BaseModel):
    target_username: str
    limit: Optional[int] = 10
    lang: str = "ar"
    save_media: bool = True
    resume: bool = False


class CleanRequest(BaseModel):
    username: Optional[str] = None
    clean_data: bool = False
    clean_media: bool = False
    clean_session: bool = False
    clean_all: bool = False


@app.get("/api/session")
def get_session_status() -> Dict[str, Any]:
    """Returns active browser authentication session status.

    Three possible states:
    - No session file → {is_logged_in: False, session_expired: False}
    - Session file exists but lacks auth cookies (expired) → {is_logged_in: False, session_expired: True}
    - Session file with valid auth cookies → {is_logged_in: True}
    """
    session_file = settings.BASE_DIR / settings.STORAGE_STATE_PATH

    if not session_file.exists() or session_file.stat().st_size < 50:
        return {"is_logged_in": False, "session_expired": False, "username": ""}

    try:
        state_data = json.loads(session_file.read_text(encoding="utf-8"))
        cookies: List[Dict[str, Any]] = state_data.get("cookies", [])
        auth_cookies = {c["name"] for c in cookies}

        has_auth = "auth_token" in auth_cookies or "twid" in auth_cookies

        if not has_auth:
            return {"is_logged_in": False, "session_expired": True, "username": ""}

        return {"is_logged_in": True, "session_expired": False, "username": "المتصل"}
    except Exception as e:
        logger.error(f"Failed to parse session file: {e}")
        return {"is_logged_in": False, "session_expired": True, "username": ""}


@app.post("/api/logout")
def logout_session() -> Dict[str, Any]:
    """Deletes storage_state.json authentication session file."""
    session_file = settings.BASE_DIR / settings.STORAGE_STATE_PATH
    if session_file.exists():
        session_file.unlink()
        add_log("تم تسجيل الخروج وتصفير الجلسة بنجاح.")
        return {"status": "success", "message": "تم تسجيل الخروج وتصفير الجلسة بنجاح."}
    return {"status": "success", "message": "لا توجد جلسة نشطة لحذفها."}


@app.get("/api/export/{table_name}")
def export_dataset_file(table_name: str) -> Any:
    """Downloads dataset CSV or summary JSON file directly."""
    valid_files = {
        "tweets": "tweets.csv",
        "replies": "replies.csv",
        "users": "users.csv",
        "media": "media.csv",
        "summary": "dataset_summary.json",
        "summary_md": "dataset_summary.md",
    }

    if table_name not in valid_files:
        return JSONResponse(status_code=400, content={"error": "Invalid export file request"})

    target_file = settings.BASE_DIR / settings.DATA_DIR / valid_files[table_name]
    if not target_file.exists() or target_file.stat().st_size == 0:
        return JSONResponse(status_code=404, content={"error": f"File {valid_files[table_name]} does not exist or is empty."})

    media_type = "application/json" if target_file.suffix == ".json" else "text/csv"
    return FileResponse(
        path=target_file,
        filename=target_file.name,
        media_type=media_type
    )


@app.get("/api/config")
def get_config() -> Dict[str, Any]:
    """Returns current user configuration from config.json."""
    return load_user_config()


@app.post("/api/config")
def save_config(config_data: Dict[str, Any]) -> Dict[str, Any]:
    """Saves updated user configuration to config.json."""
    config_file = settings.BASE_DIR / "config.json"
    try:
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        return {"status": "success", "message": "Configuration saved successfully!"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/summary")
def get_summary() -> Dict[str, Any]:
    """Returns dataset analytics summary."""
    try:
        summary_gen = DatasetSummaryGenerator()
        stats = summary_gen.generate_summary()
        return stats
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/status")
def get_status() -> Dict[str, Any]:
    """Returns current background scraping job status and live log stream."""
    return scraping_status


async def run_scrape_background(req: ScrapeRequest) -> None:
    """Background worker for executing scraper pipeline for single or multiple targets."""
    global scraping_status
    scraping_status["is_running"] = True
    scraping_status["message"] = f"Scraping active for: {req.target_username}"
    add_log(f"Starting dataset collection for: {req.target_username}")

    try:
        # Parse targets (support comma separated list)
        targets = [u.strip().lstrip("@") for u in req.target_username.split(",") if u.strip()]
        exporter = CSVExporter()
        media_downloader = MediaDownloader()
        scraper = TweetScraper(exporter, media_downloader)

        for target in targets:
            scraping_status["current_target"] = target
            add_log(f"Processing target account: @{target}...")
            await scraper.run(
                username=target,
                resume=req.resume,
                lang=req.lang,
                limit=req.limit,
                save_media=req.save_media,
            )
            add_log(f"Finished scraping for @{target}.")

        # Auto-update summary after job
        summary_gen = DatasetSummaryGenerator()
        summary_gen.generate_summary()

        scraping_status["message"] = "Collection completed successfully!"
        add_log("Collection task completed successfully!")
    except Exception as e:
        logger.error(f"Error during GUI scrape background task: {e}")
        scraping_status["message"] = f"Error: {e}"
        add_log(f"ERROR: {e}")
    finally:
        scraping_status["is_running"] = False
        scraping_status["current_target"] = ""


@app.post("/api/scrape")
def trigger_scrape(req: ScrapeRequest, background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """Triggers dataset collection job in background."""
    if scraping_status["is_running"]:
        return {"status": "error", "message": "A scraping task is already running!"}

    # Save to config.json as default
    save_config({
        "target_username": req.target_username,
        "limit": req.limit,
        "lang": req.lang,
        "save_media": req.save_media,
        "headless": True
    })

    background_tasks.add_task(run_scrape_background, req)
    return {"status": "success", "message": "Scraping task launched in background."}


async def run_login_background() -> None:
    """Launches interactive browser login session."""
    global scraping_status
    scraping_status["is_running"] = True
    add_log("Opening Playwright headful browser for interactive login...")
    try:
        bm = BrowserManager()
        success = await bm.interactive_login()
        if success:
            add_log("Login completed and session saved to storage_state.json!")
        else:
            add_log("Login cancelled or failed.")
    except Exception as e:
        add_log(f"Login error: {e}")
    finally:
        scraping_status["is_running"] = False


@app.post("/api/login")
def trigger_login(background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """Triggers interactive browser login session."""
    if scraping_status["is_running"]:
        return {"status": "error", "message": "A task is already running!"}

    background_tasks.add_task(run_login_background)
    return {"status": "success", "message": "Browser login opened on host machine."}


@app.post("/api/clean")
def trigger_clean(req: CleanRequest) -> Dict[str, Any]:
    """Performs targeted or total dataset cleanup."""
    try:
        exporter = CSVExporter()
        exporter.clean_dataset(
            username=req.username,
            clean_data=req.clean_data,
            clean_media=req.clean_media,
            clean_user_session=req.clean_session,
            clean_all=req.clean_all,
        )
        msg = f"Clean operation completed for target: {req.username or 'ALL'}"
        add_log(msg)
        return {"status": "success", "message": msg}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/data/{table_name}")
def get_dataset_table(
    table_name: str,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = None
) -> Dict[str, Any]:
    """
    Returns paginated CSV dataset rows for interactive GUI data tables.
    Supported tables: tweets, replies, users, media.
    """
    valid_tables = ["tweets", "replies", "users", "media"]
    if table_name not in valid_tables:
        return {"error": f"Invalid table name. Supported: {valid_tables}"}

    file_path = settings.BASE_DIR / settings.DATA_DIR / f"{table_name}.csv"
    if not file_path.exists() or file_path.stat().st_size == 0:
        return {"data": [], "total": 0, "page": page, "pages": 0}

    try:
        df = pd.read_csv(file_path, dtype=str).fillna("")

        # Filter by search string if provided
        if search:
            search_str = search.lower()
            mask = df.apply(lambda row: row.astype(str).str.lower().str.contains(search_str).any(), axis=1)
            df = df[mask]

        total_rows = len(df)
        total_pages = (total_rows + limit - 1) // limit if total_rows > 0 else 1

        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        paginated_df = df.iloc[start_idx:end_idx]

        records = paginated_df.to_dict(orient="records")
        return {
            "data": records,
            "total": total_rows,
            "page": page,
            "pages": total_pages,
            "columns": list(df.columns)
        }
    except Exception as e:
        return {"error": str(e)}


# Mount static directory for Frontend assets
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", response_class=HTMLResponse)
def serve_dashboard() -> HTMLResponse:
    """Serves main Web Dashboard GUI index.html."""
    html_file = static_dir / "index.html"
    if html_file.exists():
        return HTMLResponse(content=html_file.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>X Collector GUI Loading...</h1>")
