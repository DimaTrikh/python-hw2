"""HTTP API сервиса расчетов."""
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import partial

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DBSession

from app.auth import TTL, current_user, token_digest, verify_password
from app.db import DATA, Result, Run, Session, TaskType, Token, User, get_db
from app.schemas import (Login, ResultResponse, RunRequest, RunResponse,
                         TaskResponse, TokenResponse)
from app.seed import seed
from app.solvers import TASKS
from app.worker import check_future, create_pool, mark_failed, execute_run


@asynccontextmanager
async def lifespan(app):
    """Подготовить БД и пул процессов; обработать прерванные запуски."""
    seed()
    with Session.begin() as db:
        db.execute(update(Run).where(Run.status.in_(['queued', 'running']))
                   .values(status='failed', error='Сервис был перезапущен'))
    app.state.pool = create_pool()
    try:
        yield
    finally:
        app.state.pool.shutdown(wait=True)


app = FastAPI(title='HW2 — сервис расчетов', lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)


@app.post('/auth/login', response_model=TokenResponse)
def login(data: Login, db: DBSession = Depends(get_db)):
    """Аутентифицировать пользователя и выдать токен на один час."""
    user = db.scalar(select(User).where(User.username == data.username))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, 'Неверный логин или пароль')
    token = secrets.token_urlsafe(32)
    db.add(Token(digest=token_digest(token), user_id=user.id,
                 expires=time.time() + TTL))
    db.commit()
    return TokenResponse(access_token=token, expires_in=TTL)


@app.get('/tasks', response_model=list[TaskResponse])
def tasks(user: int = Depends(current_user), db: DBSession = Depends(get_db)):
    """Показать каталог задач и схемы входа и выхода."""
    return db.scalars(select(TaskType).order_by(TaskType.name)).all()


@app.post('/runs', status_code=202, response_model=RunResponse)
def start_run(data: RunRequest, request: Request,
              user: int = Depends(current_user),
              db: DBSession = Depends(get_db)):
    """Поставить задачу в очередь, не ожидая вычислений."""
    if data.task_type not in TASKS:
        raise HTTPException(404, 'Тип задачи не найден')
    try:
        input_model = TASKS[data.task_type][1]
        params = input_model.model_validate(data.parameters).model_dump()
    except ValidationError as exc:
        errors = exc.errors(include_context=False, include_url=False)
        raise HTTPException(422, errors) from exc
    run = Run(id=str(uuid.uuid4()), user_id=user, task_type=data.task_type,
              parameters=params, status='queued', error=None,
              created_at=datetime.now(timezone.utc).isoformat())
    db.add(run)
    db.commit()
    try:
        future = request.app.state.pool.submit(execute_run, run.id)
        future.add_done_callback(partial(check_future, run.id))
    except Exception as exc:
        mark_failed(run.id, str(exc))
        db.refresh(run)
    return run


def owned_run(db, run_id, user):
    """Найти запуск только среди запусков текущего пользователя."""
    run = db.scalar(select(Run).where(Run.id == run_id, Run.user_id == user))
    if run is None:
        raise HTTPException(404, 'Запуск не найден')
    return run


@app.get('/runs', response_model=list[RunResponse])
def list_runs(user: int = Depends(current_user),
              db: DBSession = Depends(get_db)):
    """Вернуть историю запусков текущего пользователя."""
    return db.scalars(select(Run).where(Run.user_id == user)
                      .order_by(Run.created_at.desc())).all()


@app.get('/runs/{run_id}', response_model=RunResponse)
def status(run_id: str, user: int = Depends(current_user),
           db: DBSession = Depends(get_db)):
    """Получить статус и возможную ошибку собственного запуска."""
    return owned_run(db, run_id, user)


def completed_result(db, run_id, user):
    """Проверить владельца и доступность завершенного результата."""
    run = owned_run(db, run_id, user)
    if run.status != 'completed':
        raise HTTPException(409, {'status': run.status, 'error': run.error})
    result = db.get(Result, run_id)
    if result is None:
        raise HTTPException(404, 'Результат не найден')
    return result


@app.get('/runs/{run_id}/result', response_model=ResultResponse)
def result(run_id: str, user: int = Depends(current_user),
           db: DBSession = Depends(get_db)):
    """Вернуть JSON-результат и ссылку на файл."""
    row = completed_result(db, run_id, user)
    return ResultResponse(run_id=run_id, payload=row.payload,
                          files=[f'/runs/{run_id}/file'])


@app.get('/runs/{run_id}/file')
def download(run_id: str, user: int = Depends(current_user),
             db: DBSession = Depends(get_db)):
    """Скачать собственный файл результата."""
    row = completed_result(db, run_id, user)
    path = DATA / 'results' / row.run_id / row.filename
    if not path.is_file():
        raise HTTPException(404, 'Файл отсутствует')
    return FileResponse(path, filename=row.filename,
                        media_type='application/json')
