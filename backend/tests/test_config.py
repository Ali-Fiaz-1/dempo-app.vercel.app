from app.core.config import Settings


def test_neon_and_render_urls_use_psycopg_driver():
    neon = "postgresql://user:pw@ep-example.neon.tech/dempo?sslmode=require"
    assert Settings(database_url=neon).database_url.startswith("postgresql+psycopg://user:pw@ep-example")
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="sqlite:///./x.db").database_url == "sqlite:///./x.db"


def test_cors_origins_list():
    assert Settings(cors_origins="https://a.com, https://b.com").cors_origin_list == ["https://a.com", "https://b.com"]
