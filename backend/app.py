import uuid, shutil, asyncio, uvicorn, os
from datetime import datetime
from dotenv import load_dotenv

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.exceptions import HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.utils.paths import INPUT_DIR
from backend.utils.meta import load_meta, save_meta
from backend.integrations.instagram import publish_reel
from backend.integrations.youtube.youtube import upload_publication


load_dotenv()
server = os.getenv("SERVER_URL")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def upload_video_async(**kwargs):
    return await asyncio.to_thread(upload_publication, **kwargs)

@app.post("/api/videos/upload")
async def upload_video(file: UploadFile = File(...)):
    video_id = str(uuid.uuid4())
    video_dir = INPUT_DIR / video_id
    video_dir.mkdir(parents=True)

    path = video_dir / "video.mp4"
    with open(path, "wb") as f:
        f.write(await file.read())

    meta = {
        "id": video_id,
        "created_at": str(datetime.now()),
        "subtitles": {"status": "idle", "error": None},
        "instagram": {"status": "idle", "error": None},
        "youtube": {"status": "idle", "error": None}
    }

    save_meta(video_dir, meta)

    return {
        "video_id": video_id,
        "url": f"{server}/media/{video_id}"
    }


@app.get("/api/videos")
def list_videos():
    videos = []

    for d in INPUT_DIR.iterdir():
        meta_file = d / "meta.json"
        video_file = d / "video.mp4"
        if video_file.exists() and meta_file.exists():
            meta = load_meta(d)
            videos.append({
                "id": meta["id"],
                "url": f"{server}/media/{d.name}",
                "meta": meta
            })

    return videos


@app.delete("/api/videos/{video_id}")
def delete_video(video_id: str):
    path = INPUT_DIR / video_id
    if not path.exists():
        raise HTTPException(404)

    shutil.rmtree(path)
    return {"status": "deleted"}


@app.get("/api/videos/{video_id}")
def get_video(video_id: str):
    path = INPUT_DIR / video_id
    if not path.exists():
        raise HTTPException(404)

    res = load_meta(path)

    return res


@app.post("/api/publish")
async def publish(
        video_id: str = Form(...),
        description: str = Form(...),
        platform: str = Form(...)
):
    path = INPUT_DIR / video_id
    if not path.exists():
        raise HTTPException(404)

    video_url = f"{server}/media/{video_id}"

    meta = load_meta(path)

    if platform == "instagram":
        meta["instagram"]["status"] = "Processing started"
        asyncio.create_task(publish_reel(video_url, path, description))

    if platform == "youtube":
        meta["youtube"]["status"] = "Processing started"
        asyncio.create_task(
            upload_video_async(
                video_path=path,
                title=description[:100],
                description=description,
                privacy_status="public"
            )
        )

    save_meta(path, meta)

    return {"status": "processing"}


@app.get("/media/{video_id}")
def serve_video(video_id: str):
    path = INPUT_DIR / video_id / "video.mp4"
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="video/mp4", headers={"Accept-Ranges": "bytes"})

if __name__ == "__main__":
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=False)


