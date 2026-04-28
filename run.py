"""
run.py: Script de inicio del servidor DocuFlow.

Uso:
    cd backend/
    python run.py

O directamente con uvicorn:
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,           # Auto-recarga en desarrollo
        log_level="info",
        access_log=True,
    )
