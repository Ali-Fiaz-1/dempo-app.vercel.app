"""Vercel entry point: Vercel runs the ASGI app exported here as a Python serverless function.

Every path is rewritten to this function in vercel.json, so FastAPI's own routes (/health, /docs, /api/v1/...)
work unchanged. Database migrations are not run on Vercel; run `alembic upgrade head` against the staging
database from a developer machine or CI before deploying a change that needs one.
"""

from app.main import app

__all__ = ["app"]
