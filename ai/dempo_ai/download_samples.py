"""Download the free Pexels test clips into ai/samples (videos are not stored in git).

Run: python -m dempo_ai.download_samples
"""

import httpx

from dempo_ai.config import settings

CLIPS = {
    "pexels_01_seated_computer.mp4": "3253209/3253209-hd_1280_720_50fps.mp4",
    "pexels_02_sleeping_on_desk.mp4": "7581176/7581176-hd_1280_720_30fps.mp4",
    "pexels_03_working_thinking.mp4": "7581227/7581227-hd_1280_720_30fps.mp4",
    "pexels_04_desk_upright_portrait.mp4": "12894329/12894329-hd_720_1280_24fps.mp4",
    "pexels_05_woman_at_work_portrait.mp4": "12908972/12908972-hd_720_1280_24fps.mp4",
}
BASE_URL = "https://videos.pexels.com/video-files/"


def main() -> None:
    settings.samples_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for name, path in CLIPS.items():
            target = settings.samples_dir / name
            if target.exists():
                print(f"already there: {name}")
                continue
            response = client.get(BASE_URL + path)
            response.raise_for_status()
            target.write_bytes(response.content)
            print(f"downloaded: {name} ({len(response.content) / 1_048_576:.1f} MB)")


if __name__ == "__main__":
    main()
