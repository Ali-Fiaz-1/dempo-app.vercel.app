"""AI service settings, read from environment variables or ai/.env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

AI_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", protected_namespaces=())

    # YOLOv8 pose model. "yolov8n-pose.pt" is downloaded by Ultralytics on first use (about 6.5 MB).
    pose_model: str = "yolov8n-pose.pt"
    # The picture is scaled to this many pixels for the model. 1280 found 36 of 51 people in a busy office, 640 only 15
    # (measurement round 3). It takes about three times as long (0.44 s against 0.14 s
    # per picture on a laptop without a graphics card); use 640 on a slow computer with one person close to the camera.
    pose_image_size: int = 1280
    # POST-05: detections below this confidence are "Uncertain".
    min_person_confidence: float = 0.5
    min_keypoint_confidence: float = 0.5
    # CAM-05: seconds between analysed frames (1 to 10).
    frame_interval_seconds: float = 1.0
    # Backend API that receives posture events (endpoint added in Phase 2, POST-06).
    backend_url: str = "http://localhost:8000/api/v1"
    service_token: str | None = None
    # Activity and minute settings, Annex B (see activity.py and minute.py). A zone's threshold profile overrides them.
    absent_present_ratio: float = 0.5
    working_motion: float = 0.03
    idle_after_minutes: int = 3
    inactive_after_minutes: int = 15
    bad_posture_ratio: float = 0.6
    heartbeat_seconds: float = 30.0
    restricted_frames: int = 3  # a person must be inside a restricted zone for this many frames in a row (ALRT-06)
    restricted_cooldown_seconds: float = 60.0  # at most one alert per zone this often; the backend also limits repeats
    # How often the running service asks the backend for changed threshold profiles (POST-04).
    profile_refresh_seconds: float = 300.0
    samples_dir: Path = AI_ROOT / "samples"
    output_dir: Path = AI_ROOT / "output"


settings = Settings()
