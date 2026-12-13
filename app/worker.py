"""Фоновое выполнение и сохранение результатов."""
import json
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

from app.db import DATA, Result, Run, Session
from app.solvers import solve


def execute_run(run_id):
    """Получить запуск, выполнить решатель и записать результат или ошибку."""
    try:
        with Session.begin() as db:
            run = db.get(Run, run_id)
            run.status = 'running'
            name, params = run.task_type, run.parameters
        payload = solve(name, params)
        folder = DATA / 'results' / run_id
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / 'result.json'
        file.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding='utf-8')
        with Session.begin() as db:
            db.add(Result(run_id=run_id, payload=payload, filename=file.name))
            db.get(Run, run_id).status = 'completed'
    except Exception as exc:
        mark_failed(run_id, str(exc))


def mark_failed(run_id, error):
    """Сохранить сообщение об ошибке запуска."""
    with Session.begin() as db:
        run = db.get(Run, run_id)
        if run and run.status != 'completed':
            run.status = 'failed'
            run.error = error


def check_future(run_id, future):
    """Зафиксировать сбой процесса, если решатель аварийно завершился."""
    try:
        future.result()
    except Exception as exc:
        mark_failed(run_id, str(exc))


def create_pool():
    """Создать пул из двух независимых вычислительных процессов."""
    return ProcessPoolExecutor(max_workers=2, mp_context=get_context('spawn'))
