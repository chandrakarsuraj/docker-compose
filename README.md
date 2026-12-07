# FastAPI + Streamlit with Docker Compose

A small four-service learning project for Dockerfiles, Docker Compose, local images, and Docker Hub. The app stores question-and-answer pairs in PostgreSQL and uses Redis as a cache when reading them.

## What you will run

| Compose service | What it does |
| --- | --- |
| `api` | FastAPI backend; saves and reads Q&A pairs |
| `frontend` | Streamlit form that talks to the API |
| `postgres` | Durable database; the source of truth |
| `redis` | Temporary cache for GET requests |

Compose creates a private network for the services. The frontend reaches the API at `http://api:8000`; the API reaches PostgreSQL at `postgres:5432` and Redis at `redis:6379`. These are service names, not `localhost`: inside a container, `localhost` means that same container.

Only the web app ports are published to your computer:

- Streamlit: <http://localhost:8501>
- FastAPI docs: <http://localhost:8000/docs>

PostgreSQL and Redis are only reachable by the other containers on the Compose network.

## Start the project

From this project folder, make your local settings file and start the four services:

```sh
cp .env.example .env
docker compose config
docker compose up --build
```

`docker compose config` displays the resolved configuration and catches common YAML or environment-variable mistakes. The first `up --build` downloads the official PostgreSQL and Redis images, builds the two app images from their Dockerfiles, and starts the containers. Leave it running, then open the Streamlit link above. To start in the background instead, use `docker compose up --build -d`.

The `.env` file contains local demo settings and is ignored by Git. These default credentials are for this learning project only—not for a production deployment.

## Try the Q&A flow

In Streamlit, enter a question and answer and select **Save pair**. The API returns an ID. Look up that ID in the second form. You can also use `curl` from a terminal:

```sh
curl -i -X POST http://localhost:8000/qa \
  -H 'Content-Type: application/json' \
  -d '{"question":"What does Docker Compose do?","answer":"It defines and runs an application made of multiple containers."}'
```

The response includes the new `id`; use that number in place of `1` below:

```sh
curl -i http://localhost:8000/qa/1
```

The first GET should include `X-Cache: MISS`: the API did not find the item in Redis, so it read PostgreSQL and cached the result. Repeat the GET; it should include `X-Cache: HIT` because Redis served it. A missing ID returns `404`.

To clear only the Redis cache and show that PostgreSQL still has the saved pair, run this while Compose is up, then GET the same ID again:

```sh
docker compose exec redis redis-cli FLUSHDB
curl -i http://localhost:8000/qa/1
```

That GET should be a `MISS` and the following GET should be a `HIT` again. PostgreSQL remains the source of truth; Redis can be emptied and rebuilt from it.

## Learn the Docker pieces

- `backend/Dockerfile` builds the FastAPI image; `frontend/Dockerfile` builds the Streamlit image. Each installs only that service's Python dependencies.
- `compose.yaml` describes the four containers, their settings, health checks, ports, and dependencies. `depends_on` waits for PostgreSQL and Redis health before starting the API, and for the API before starting Streamlit.
- `postgres_data` is a named volume mounted into PostgreSQL so saved Q&A pairs survive container recreation. Redis is intentionally ephemeral.
- The API and frontend images are built locally as `qa-api:dev` and `qa-frontend:dev`. PostgreSQL and Redis use the official upstream images; there is no need to build or push those for this exercise.

Useful commands:

```sh
docker compose ps
docker compose logs -f api
docker compose logs -f frontend
docker compose down
```

`docker compose down` stops and removes the containers but keeps `postgres_data`. **`docker compose down -v` also deletes that volume and permanently removes the local database contents.**

## Build, tag, and push your app images to Docker Hub

This is a manual exercise. `docker compose up` does not publish anything. Replace `YOUR_DOCKERHUB_USERNAME` with your Docker Hub username:

```sh
# Build both custom app images
docker compose build

# Confirm the images exist locally
docker image ls

# Sign in interactively; Docker stores credentials in your local Docker config
docker login

# Add Docker Hub names/tags to the local images
docker image tag qa-api:dev YOUR_DOCKERHUB_USERNAME/qa-api:1.0
docker image tag qa-frontend:dev YOUR_DOCKERHUB_USERNAME/qa-frontend:1.0

# Upload the tagged app images
docker image push YOUR_DOCKERHUB_USERNAME/qa-api:1.0
docker image push YOUR_DOCKERHUB_USERNAME/qa-frontend:1.0
```

A **Dockerfile** is the recipe; `docker compose build` creates local **images** from those recipes. Compose starts **containers** from the images. `docker image tag` gives an image another name and version, while `docker image push` uploads that tag to Docker Hub. The tag `1.0` is just an example—you can choose another version when you rebuild.

Do not put your Docker Hub password or access token in `.env`, source code, or this README. Run `docker logout` when you want to remove the local Docker Hub login.
