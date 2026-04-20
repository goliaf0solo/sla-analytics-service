from fastapi import FastAPI
from routers import tasks, to_db

app = FastAPI()

app.include_router(tasks.router)
app.include_router(to_db.router)