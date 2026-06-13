# backend/run.py
import uvicorn
from backend.config import settings
from backend.app import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=settings.PORT, reload=settings.DEBUG)
