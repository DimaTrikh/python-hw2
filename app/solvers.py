"""Решатели задач, выполняемые в отдельных процессах."""
import random
import time

from app.schemas import BusyInput, BusyOutput, PiInput, PiOutput


def busy(parameters):
    """Выполнять бессмысленные арифметические операции заданное время."""
    p = BusyInput.model_validate(parameters)
    start = time.monotonic()
    value = count = 0
    while time.monotonic() - start < p.seconds:
        value = (value * 1664525 + 1013904223) % 2**32
        count += 1
    return BusyOutput(iterations=count, checksum=value,
                      elapsed_seconds=time.monotonic() - start).model_dump()


def estimate_pi(parameters):
    """Оценить пи методом Монте-Карло, вычисляя не менее пяти секунд."""
    p = PiInput.model_validate(parameters)
    rng = random.Random(p.seed)
    start = time.monotonic()
    inside = samples = 0
    while time.monotonic() - start < p.seconds:
        for _ in range(10000):
            x, y = rng.random(), rng.random()
            inside += x*x + y*y <= 1
        samples += 10000
    return PiOutput(pi=4 * inside / samples, samples=samples, inside=inside,
                    elapsed_seconds=time.monotonic() - start,
                    seed=p.seed).model_dump()


TASKS = {
    'busy': ('Тестовые вычисления', BusyInput, BusyOutput, busy),
    'pi': ('Приближение числа пи методом Монте-Карло',
           PiInput, PiOutput, estimate_pi),
}


def solve(name, parameters):
    """Вызвать зарегистрированный решатель и проверить выходную схему."""
    _, input_model, output_model, solver = TASKS[name]
    parsed = input_model.model_validate(parameters).model_dump()
    return output_model.model_validate(solver(parsed)).model_dump()
