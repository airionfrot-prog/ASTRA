"""Versioned FSRS adapter. Scheduling uses the official Python implementation.

Fuzzing is disabled on purpose: a state rebuilt from the immutable review journal
must be byte-for-byte reproducible. Parameters and versions are stored with every
state and review event; bump them only with a new parameters_version.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys

_deps = Path(__file__).resolve().parents[2] / '.deps'
if _deps.is_dir() and str(_deps) not in sys.path:
    sys.path.insert(0, str(_deps))

from fsrs import Card, Rating, Scheduler, State  # noqa: E402

ALGORITHM = 'fsrs'
ALGORITHM_VERSION = 'fsrs-py-6.3.5'
PARAMETERS_VERSION = 'fsrs6-default-21-ret0.90-nofuzz-v1'
PARAMETERS = (
    0.212, 1.2931, 2.3065, 8.2956, 6.4133, 0.8334, 3.0194, 0.001, 1.8722, 0.1666, 0.796,
    1.4835, 0.0614, 0.2629, 1.6483, 0.6014, 1.8729, 0.5425, 0.0912, 0.0658, 0.1542,
)
DESIRED_RETENTION = 0.90
LEARNING_STEPS = (timedelta(seconds=60), timedelta(seconds=600))
RELEARNING_STEPS = (timedelta(seconds=600),)
MAXIMUM_INTERVAL = 36500
RESULT_NAMES = {1: 'again', 2: 'hard', 3: 'good', 4: 'easy'}


def now_utc():
    return datetime.now(timezone.utc)


def parse_time(value):
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str) and value.strip():
        result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    else:
        raise ValueError('Ожидается дата и время UTC в формате RFC 3339.')
    if result.tzinfo is None:
        raise ValueError('Укажите часовой пояс даты и времени.')
    return result.astimezone(timezone.utc)


def iso_utc(value):
    return parse_time(value).isoformat(timespec='microseconds')


def now_iso():
    return iso_utc(now_utc())


def _scheduler():
    return Scheduler(
        parameters=PARAMETERS,
        desired_retention=DESIRED_RETENTION,
        learning_steps=LEARNING_STEPS,
        relearning_steps=RELEARNING_STEPS,
        maximum_interval=MAXIMUM_INTERVAL,
        enable_fuzzing=False,
    )


def new_state(created_at):
    """Initial FSRS card for a never-reviewed study card."""
    card = Card(card_id=0, due=parse_time(created_at))
    return {'fsrs': card.to_dict(), 'reps': 0, 'lapses': 0}


def apply_rating(state, rating, occurred_at, duration_ms=None):
    rating = int(rating)
    if rating not in RESULT_NAMES:
        raise ValueError('Оценка должна быть от 1 (Снова) до 4 (Легко).')
    if not isinstance(state, dict) or not isinstance(state.get('fsrs'), dict):
        raise ValueError('Состояние карточки повреждено.')
    card = Card.from_dict(state['fsrs'])
    before = int(card.state)
    reviewed, _log = _scheduler().review_card(
        card,
        Rating(rating),
        review_datetime=parse_time(occurred_at),
        review_duration=duration_ms if duration_ms else None,
    )
    lapses = int(state.get('lapses', 0))
    if rating == 1 and before == int(State.Review):
        lapses += 1
    return {'fsrs': reviewed.to_dict(), 'reps': int(state.get('reps', 0)) + 1, 'lapses': lapses}


def due_at(state):
    return iso_utc(state['fsrs']['due'])


def state_json(state):
    return json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def state_from_json(value):
    parsed = json.loads(value)
    if not isinstance(parsed, dict) or not isinstance(parsed.get('fsrs'), dict):
        raise ValueError('Состояние карточки повреждено.')
    return parsed


def version():
    return dict(algorithm=ALGORITHM, algorithm_version=ALGORITHM_VERSION,
                parameters_version=PARAMETERS_VERSION)
