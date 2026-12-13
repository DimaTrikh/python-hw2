"""Создание таблиц и первичное заполнение базы."""
from sqlalchemy import select

from app.auth import password_hash
from app.db import Base, Session, TaskType, User, engine
from app.solvers import TASKS


def seed():
    """Создать таблицы, тестовых пользователей и каталог задач."""
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        for username, password in [('dimas', 'dimas123'), ('dimon', 'dimon123')]:
            if not db.scalar(select(User).where(User.username == username)):
                db.add(User(username=username,
                            password_hash=password_hash(password)))
        for name, (description, input_model, output_model, _) in TASKS.items():
            db.merge(TaskType(name=name, description=description,
                              input_schema=input_model.model_json_schema(),
                              output_schema=output_model.model_json_schema()))


if __name__ == '__main__':
    seed()
