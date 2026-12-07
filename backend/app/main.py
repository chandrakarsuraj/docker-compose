import os

import psycopg
import redis
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from redis.exceptions import RedisError


def connect_to_postgres():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "qa_demo"),
        user=os.getenv("POSTGRES_USER", "qa_user"),
        password=os.getenv("POSTGRES_PASSWORD", "local-dev-password"),
        row_factory=dict_row,
    )


redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)


class QACreate(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=5000)


class QAItem(BaseModel):
    id: int
    question: str
    answer: str


def create_table() -> None:
    with connect_to_postgres() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS qa_items (
                id BIGSERIAL PRIMARY KEY,
                question TEXT NOT NULL,
                answer TEXT NOT NULL
            )
            """
        )


app = FastAPI(
    title="Simple Q&A API",
    description="A small FastAPI service with PostgreSQL storage and Redis caching.",
    version="1.0.0",
)


@app.on_event("startup")
def initialize_database() -> None:
    create_table()


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/qa", response_model=QAItem, status_code=201)
def create_qa(item: QACreate) -> QAItem:
    question = item.question.strip()
    answer = item.answer.strip()
    if not question or not answer:
        raise HTTPException(status_code=422, detail="Question and answer cannot be blank.")

    with connect_to_postgres() as connection:
        row = connection.execute(
            """
            INSERT INTO qa_items (question, answer)
            VALUES (%s, %s)
            RETURNING id, question, answer
            """,
            (question, answer),
        ).fetchone()

    # Intentionally do not write to Redis here: the first GET demonstrates a cache miss.
    return QAItem(**row)


@app.get("/qa/{item_id}", response_model=QAItem)
def read_qa(item_id: int, response: Response) -> QAItem:
    cache_key = f"qa:{item_id}"
    redis_available = True

    try:
        cached_item = redis_client.get(cache_key)
    except RedisError:
        cached_item = None
        redis_available = False

    if cached_item is not None:
        response.headers["X-Cache"] = "HIT"
        return QAItem.model_validate_json(cached_item)

    with connect_to_postgres() as connection:
        row = connection.execute(
            "SELECT id, question, answer FROM qa_items WHERE id = %s",
            (item_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Q&A item not found.")

    item = QAItem(**row)
    if redis_available:
        try:
            ttl_seconds = int(os.getenv("CACHE_TTL_SECONDS", "300"))
            redis_client.set(cache_key, item.model_dump_json(), ex=ttl_seconds)
        except (RedisError, ValueError):
            redis_available = False

    response.headers["X-Cache"] = "MISS" if redis_available else "BYPASS"
    return item


docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t surajchandrakar/qa-frontend:2.0 \
  --push ./frontend