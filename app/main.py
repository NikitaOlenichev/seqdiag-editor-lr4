"""Точка входа: REST-интерфейс редактора диаграмм последовательности."""
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.metrics import install_metrics
from app.routers import editing, exchange, validation

app = FastAPI(title="Редактор диаграмм последовательности",
              description="REST-интерфейс ЛР№3 (вариант 9): Т1 — редактирование, Т2 — валидация, Т3 — экспорт/импорт PlantUML.",
              version="0.3.0")
Base.metadata.create_all(engine)
app.include_router(editing.router)
app.include_router(validation.router)
app.include_router(exchange.router)
install_metrics(app)


@app.get("/health", tags=["служебное"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok"}
