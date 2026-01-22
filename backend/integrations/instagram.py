import os
from pathlib import Path
import httpx
import asyncio
from dotenv import load_dotenv
from backend.utils.meta import load_meta, save_meta

load_dotenv()

# Your configuration
IG_USER_ID = os.getenv("IG_USER_ID")
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN")

async def wait_for_container_ready(
        client: httpx.AsyncClient,
        container_id: str,
        timeout: int = 180,
        interval: int = 5
):
    url = f"https://graph.facebook.com/v24.0/{container_id}"

    elapsed = 0
    while elapsed < timeout:
        r = await client.get(
            url,
            params={
                "fields": "status_code,status",
                "access_token": IG_ACCESS_TOKEN
            }
        )

        data = r.json()

        status_code = data.get("status_code")
        if status_code == "FINISHED":
            return

        if status_code in {"ERROR", "EXPIRED"}:
            raise Exception(f"Container failed: {data}")

        await asyncio.sleep(interval)
        elapsed += interval

    raise TimeoutError("Instagram container processing timeout")


async def publish_reel(video_url: str, video_path: Path, caption: str):
    async with httpx.AsyncClient(timeout=120) as client:
        # 1. create container
        r1 = await client.post(
            f"https://graph.facebook.com/v24.0/{IG_USER_ID}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption,
                "share_to_feed": "true",
                "access_token": IG_ACCESS_TOKEN
            }
        )

        data = r1.json()
        if "id" not in data:
            raise Exception(f"Container error: {data}")

        container_id = data["id"]
        
        meta = load_meta(video_path)

        # 2. Wait until video is processed by Instagram
        try:
            await wait_for_container_ready(client, container_id)
        except Exception as e:
            meta["instagram"]["status"] = "error"
            meta["instagram"]["error"] = str(e)
            save_meta(video_path, meta)
            return

        # 3. publish
        r2 = await client.post(
            f"https://graph.facebook.com/v24.0/{IG_USER_ID}/media_publish",
            data={
                "creation_id": container_id,
                "access_token": IG_ACCESS_TOKEN
            }
        )
        
        r3 = await client.get(
            f"https://graph.facebook.com/v24.0/{container_id}",
            params={
                "fields": "status_code,status",
                "access_token": IG_ACCESS_TOKEN
            }
        )
        
        data = r3.json()
        
        if data.get("status_code") == "PUBLISHED":
            meta["instagram"]["status"] = "uploaded"
        else:
            meta["instagram"]["status"] = "error"
            
        save_meta(video_path, meta)

        return r2.json()

