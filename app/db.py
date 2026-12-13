"""Настройки базы данных и ORM-модели."""
import os
from pathlib import Path

from sqlalchemy import ForeignKey, JSON, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATA = Path(os.getenv('DATA_DIR', 'data')).resolve()
DATA.mkdir(parents=True, exist_ok=True)
engine = create_engine(f'sqlite:///{DATA / "app.db"}',
                       connect_args={'check_same_thread': False,
                                     'timeout': 30})
Session = sessionmaker(bind=engine, expire_on_commit=False)


@event.listens_for(engine, 'connect')
def configure_sqlite(connection, record):
    """Включить ограничения внешних ключей и режим WAL."""
    cursor = connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')
    cursor.execute('PRAGMA journal_mode=WAL')
    cursor.close()


class Base(DeclarativeBase):
    """Базовый класс таблиц."""


class User(Base):
    """Пользователь приложения."""
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]


class Token(Base):
    """Хеш токена и время его окончания (Unix timestamp)."""
    __tablename__ = 'tokens'
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    expires: Mapped[float]


class TaskType(Base):
    """Зарегистрированный тип задачи и JSON-схемы."""
    __tablename__ = 'task_types'
    name: Mapped[str] = mapped_column(primary_key=True)
    description: Mapped[str]
    input_schema: Mapped[dict] = mapped_column(JSON)
    output_schema: Mapped[dict] = mapped_column(JSON)


class Run(Base):
    """Запуск задачи конкретным пользователем."""
    __tablename__ = 'runs'
    id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    task_type: Mapped[str] = mapped_column(ForeignKey('task_types.name'))
    parameters: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str]
    created_at: Mapped[str]
    error: Mapped[str | None]


class Result(Base):
    """Результат расчета и имя файла внутри каталога запуска."""
    __tablename__ = 'results'
    run_id: Mapped[str] = mapped_column(
        ForeignKey('runs.id'), primary_key=True
    )
    payload: Mapped[dict] = mapped_column(JSON)
    filename: Mapped[str]


def get_db():
    """Предоставить отдельную сессию на запрос."""
    with Session() as db:
        yield db
