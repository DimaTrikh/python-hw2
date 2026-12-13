"""Pydantic-схемы запросов и результатов."""
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Запретить неописанные входные параметры."""
    model_config = ConfigDict(extra='forbid')


class Login(StrictModel):
    """Учетные данные пользователя."""
    username: str
    password: str


class TokenResponse(BaseModel):
    """Ответ аутентификации."""
    access_token: str
    token_type: str = 'bearer'
    expires_in: int


class RunRequest(StrictModel):
    """Тип задачи и входные параметры."""
    task_type: str
    parameters: dict


class RunResponse(BaseModel):
    """Публичное представление запуска."""
    model_config = ConfigDict(from_attributes=True)
    id: str
    task_type: str
    parameters: dict
    status: str
    created_at: str
    error: str | None


class BusyInput(StrictModel):
    """Продолжительность тестового расчета в секундах."""
    seconds: float = Field(ge=0.1, le=60, allow_inf_nan=False)


class BusyOutput(BaseModel):
    """Результат тестового расчета."""
    iterations: int
    checksum: int
    elapsed_seconds: float


class PiInput(StrictModel):
    """Минимальная длительность и seed симуляции Монте-Карло."""
    seconds: float = Field(default=5, ge=5, le=60, allow_inf_nan=False)
    seed: int = Field(default=42, ge=0, le=2**32-1)


class PiOutput(BaseModel):
    """Приближение числа пи и параметры эксперимента."""
    pi: float
    samples: int
    inside: int
    elapsed_seconds: float
    seed: int


class TaskResponse(BaseModel):
    """Описание доступного решателя."""
    model_config = ConfigDict(from_attributes=True)
    name: str
    description: str
    input_schema: dict
    output_schema: dict


class ResultResponse(BaseModel):
    """Результат запуска и относительная ссылка скачивания."""
    run_id: str
    payload: dict
    files: list[str]
