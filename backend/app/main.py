from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import meetings, ws_meetings

app = FastAPI(title="MeetingMind-AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meetings.router)
app.include_router(ws_meetings.router)
