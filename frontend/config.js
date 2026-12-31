// Shared API configuration.
//
// - Local development with Live Server (port 5500): call FastAPI on :8000
// - Docker / nginx (port 8080): call the same origin, nginx proxies /api
// - Railway / FastAPI static hosting: call the same origin (FastAPI serves both)
// - Opened directly from disk: fall back to local FastAPI
window.API_BASE_URL =
    location.protocol === "file:" || location.port === "5500"
        ? "http://127.0.0.1:8000"
        : "";
