"""Модели БД. Каждая новая модель импортируется здесь, чтобы её видел Alembic."""

from app.models.base import Base

__all__ = ["Base"]
