"""Frontend static asset serving and end-to-end route availability tests."""

from __future__ import annotations


def test_frontend_pages_and_assets_served(client):
    for path in (
        "/",
        "/index.html",
        "/auth.html",
        "/app.html",
        "/css/styles.css",
        "/js/api.js",
        "/js/icons.js",
        "/js/charts.js",
        "/js/landing.js",
        "/js/auth.js",
        "/js/app.js",
        "/js/motion.js",
        "/js/scene3d.js",
        "/assets/hero-women-wellness.jpg",
        "/assets/women-wellness-care.jpg",
    ):
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}, got {res.status_code}"

    landing_html = client.get("/index.html").text
    assert "FlowSenseAI" in landing_html
    assert "Understand Your Cycle. Understand Your Health." in landing_html

    app_html = client.get("/app.html").text
    assert "PCOS Awareness" in app_html
    assert "Health Reports" in app_html
