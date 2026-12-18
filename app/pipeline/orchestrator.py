import os

from app.config import settings
from app.jobs import jobs
from app.models import JobStatus
from app.pipeline.scraper import scrape_website
from app.pipeline.storyboard import generate_storyboard
from app.pipeline.composer import compose_frames
from app.pipeline.encoder import encode_video


def _upd(job_id: str, status: JobStatus, step: str, progress: int) -> None:
    jobs[job_id].update({"status": status, "step": step, "progress": progress})


async def run_pipeline(job_id: str, url: str) -> None:
    output_dir = os.path.join(settings.output_dir, job_id)
    os.makedirs(output_dir, exist_ok=True)

    try:
        _upd(job_id, JobStatus.scraping, "正在抓取网站...", 5)
        site_data = await scrape_website(url, output_dir)
        _upd(job_id, JobStatus.scraping, "网站抓取完成", 20)

        _upd(job_id, JobStatus.storyboarding, "正在生成故事板...", 25)
        storyboard = await generate_storyboard(site_data)
        _upd(job_id, JobStatus.storyboarding, "故事板生成完成", 40)

        _upd(job_id, JobStatus.composing, "正在合成画面...", 45)
        frames_dir = await compose_frames(storyboard, site_data, output_dir)
        _upd(job_id, JobStatus.composing, "画面合成完成", 70)

        _upd(job_id, JobStatus.encoding, "正在编码视频...", 75)
        video_path, poster_path = await encode_video(storyboard, frames_dir, output_dir)
        _upd(job_id, JobStatus.encoding, "视频编码完成", 95)

        caption_path = os.path.join(output_dir, "caption.txt")
        with open(caption_path, "w", encoding="utf-8") as fh:
            fh.write(storyboard.caption)

        jobs[job_id].update({
            "status": JobStatus.done,
            "progress": 100,
            "step": "完成！",
            "result": {
                "video_url": f"/files/{job_id}/video.mp4",
                "poster_url": f"/files/{job_id}/poster.png",
                "caption_url": f"/files/{job_id}/caption.txt",
            },
        })

    except Exception as exc:
        import traceback
        traceback.print_exc()
        msg = str(exc) or type(exc).__name__
        jobs[job_id].update({
            "status": JobStatus.failed,
            "step": f"失败: {msg[:120]}",
            "error": traceback.format_exc(),
        })
