from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import FRONTEND_DIR
from .db import NovelRadarDB
from .service import NovelRadarService

app = FastAPI(
    title="炼字雷达 · AI 驱动实时小说数据雷达 API",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db = NovelRadarDB()
service = NovelRadarService(db)


class CustomPitchRequest(BaseModel):
    platform: str = "qidian"
    genre: str = "玄幻奇幻"
    tags: list[str] = []


class ChapterAnalyzeRequest(BaseModel):
    text: str
    book_uid: str = ""
    use_llm: bool = False


@app.get("/api/health")
def health() -> dict:
    dates = db.get_snapshot_dates(limit=5)
    return {
        "status": "ok",
        "version": "2.0.0",
        "snapshot_dates": dates,
        "latest_run": db.get_latest_scrape_run(),
    }


@app.get("/api/dashboard")
def get_dashboard(
    date: str | None = Query(default=None),
    light: bool = Query(default=False),
) -> dict:
    dates = db.get_snapshot_dates(limit=1)
    if not dates:
        service.run_live_scrape()
    return service.build_dashboard_payload(snapshot_date=date, include_analyses=not light)


@app.post("/api/refresh")
def refresh_rankings(date: str | None = Query(default=None)) -> dict:
    return service.run_live_scrape(snapshot_date=date)


@app.get("/api/books/{book_uid:path}/analysis")
def get_book_analysis(book_uid: str) -> dict:
    res = service.get_or_enhance_book_analysis(book_uid, use_llm=False)
    if not res:
        raise HTTPException(status_code=404, detail="未找到对应在榜书籍")
    return res


@app.post("/api/books/{book_uid:path}/analyze")
def analyze_book(book_uid: str, use_llm: bool = Query(default=False)) -> dict:
    res = service.get_or_enhance_book_analysis(book_uid, use_llm=use_llm)
    if not res:
        raise HTTPException(status_code=404, detail="未找到对应在榜书籍")
    return res


@app.post("/api/chapters/analyze")
def analyze_chapters(req: ChapterAnalyzeRequest) -> dict:
    if not req.text or len(req.text.strip()) < 30:
        raise HTTPException(status_code=400, detail="请至少粘贴 30 字以上的小说开篇样章正文")
    return service.analyze_chapters(req.text, book_uid=req.book_uid, use_llm=req.use_llm)


@app.get("/api/pitches/custom")
def get_custom_pitch(platform: str = "qidian", genre: str = "玄幻奇幻", tags: str = "") -> dict:
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    return service.generate_custom_pitch(platform, genre, tag_list)


@app.post("/api/pitches/custom")
def create_custom_pitch(req: CustomPitchRequest) -> dict:
    return service.generate_custom_pitch(req.platform, req.genre, req.tags)


@app.get("/api/export/csv")
def export_csv(platform: str = "all", board: str = "all") -> Response:
    csv_text = service.export_csv(platform=platform, board=board)
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=novel-radar.csv"},
    )


@app.get("/api/export/markdown", response_class=PlainTextResponse)
def export_markdown() -> str:
    return service.export_markdown_report()


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
