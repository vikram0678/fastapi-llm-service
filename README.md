# FastAPI LLM Service

A containerized LLM inference service built with FastAPI, Hugging Face Transformers, and Docker. Includes API key authentication, concurrency handling, and one-command deployment engineered for production from day one.

This service exposes a pre-trained GPT-2 language model through a simple REST API. Send it a prompt, get generated text back — all running inside a Docker container you can spin up with a single command.

---

## What's Inside

- **FastAPI** REST API with two endpoints: `/health` and `/generate`
- **GPT-2** model from Hugging Face Transformers, loaded lazily on first request
- **API key authentication** to protect the generation endpoint
- **Async + thread pool** design so the server stays responsive under concurrent load
- **Multi-stage Docker build** for a lean production image (~1.49GB)
- **Docker Compose** for one-command startup

---

## Quick Start

### 1. Clone the repo
```bash
git clone https://github.com/vikram0678/fastapi-llm-service.git
cd fastapi-llm-service
```

### 2. Set up your environment file
```bash
cp .env.example .env
```
 
Open `.env` and replace the placeholder with an actual key — **<ins>any string works, but here's a quick way to generate a proper one</ins>**:

**Run(to generate the API key):** 
```bash
python -c "import secrets; print('gllm_' + secrets.token_hex(24))"
```
 
Paste the result in as `API_KEY`:
```
API_KEY=gllm_a3f8c91e2b7d4f6a8c1e9b3d5f7a2c4e6b8d1f3a5c7e9b1d
MODEL_NAME=gpt2
```
 
**<ins>This is the exact value you'll need to pass in the `X-API-Key` header when testing `/generate` below</ins>** — whatever you set here is what the running container expects.

### 3. Run it
### For new version(v2):
```bash
docker compose up --build
```
### For old version(v1):
```bash
docker-compose up --build
```


That's it. The service is now running at `http://localhost:8000`.

> **Heads up:** the first request you send will take 30–60 seconds. That's GPT-2 loading into memory for the first time. Every request after that is fast, because the model stays loaded.

---

## API Documentation

Once the service is running, full interactive docs (Swagger UI) are available at:

```
http://localhost:8000/docs
```

You can test every endpoint directly from there — including setting your API key via the **Authorize** button.

### `GET /health`

Checks if the service is up. No authentication required.

**Response — 200 OK**
```json
{
  "status": "ok",
  "message": "LLM service is running and ready to accept requests."
}
```

---

### `POST /generate`

Generates text from a prompt using GPT-2. Requires an API key.

**Headers**
```
X-API-Key: your-secret-key-here
Content-Type: application/json
```

**Request body**
```json
{
  "prompt": "Once upon a time",
  "max_new_tokens": 100
}
```

| Field | Type | Required | Default | Notes |
|---|---|---|---|---|
| `prompt` | string | yes | — | The text the model continues from |
| `max_new_tokens` | integer | no | 200 | How many new tokens to generate (1–1000) |

**Response — 200 OK**
```json
{
  "generated_text": "Once upon a time, I thought that the world was more like my own...",
  "model": "gpt2"
}
```

**Response — 401 Unauthorized** (missing key)
```json
{
  "detail": "API key is missing. Pass it as X-API-Key header."
}
```

**Response — 401 Unauthorized** (wrong key)
```json
{
  "detail": "Invalid API key."
}
```

---

### Example cURL Requests

```bash
# Health check
curl http://localhost:8000/health

# Generate text
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-secret-key-here" \
  -d '{"prompt": "The future of AI is", "max_new_tokens": 100}'
```

---

## Architecture & Design Decisions

### Why FastAPI

FastAPI's native `async` support made it the obvious choice for a service that needs to stay responsive under concurrent load, without reaching for a separate task queue like Celery.

### Lazy Loading + Singleton Pattern

The model is **not** loaded when the container starts. It's loaded the first time someone hits `/generate`, and then kept in memory for every request after that.

```python
_pipeline = None  # nothing loaded yet

def get_pipeline():
    if _pipeline is not None:
        return _pipeline          # already loaded, reuse it

    with _lock:                   # only one thread loads it
        if _pipeline is None:
            _pipeline = pipeline("text-generation", model=MODEL_NAME)

    return _pipeline
```

This keeps container startup instant, and a thread lock makes sure that even if five requests land at the exact same moment, the model only gets loaded once — not five times.

### Handling Concurrency

GPT-2 inference is CPU-bound — it's not the kind of work `async def` helps with on its own. To keep the server from freezing while the model "thinks," every inference call is pushed onto a background thread with `run_in_executor`:

```python
generated = await loop.run_in_executor(
    None, generate_text, request.prompt, request.max_new_tokens
)
```

This means the FastAPI event loop stays free to accept new requests while GPT-2 works in the background. It's been tested with 5 simultaneous requests — all returned `200 OK` without the service stalling or crashing.

### Securing the Endpoint

`/generate` is protected with a simple API key check via FastAPI's `Security` dependency:

```python
api_key: str = Depends(verify_api_key)
```

The key itself is read from an environment variable (`API_KEY`) — it's never hardcoded anywhere in the source. `/health` is left open since it's just a liveness check.

### Keeping the Docker Image Lean

The `Dockerfile` uses a multi-stage build: one stage installs all the Python dependencies (including a CPU-only build of PyTorch, which alone saves several hundred MB over the GPU version), and the final stage only copies over the installed packages and application code — no build tools, no pip cache, no leftovers.

 This keeps the final image at roughly **1.49GB**, under the 1.5GB target.

You can verify this yourself after building:
```bash
docker images fastapi-llm-service
```

---

## Configuration

All configuration is handled through environment variables — nothing is hardcoded in the source.

| Variable | Description | Default |
|---|---|---|
| `API_KEY` | Secret key required to call `/generate` | `dev-secret-key` |
| `MODEL_NAME` | Hugging Face model to load | `gpt2` |

These are set in your `.env` file and picked up automatically by `docker-compose.yml`.

### Generating an API Key
 
API keys follow a `gllm_` prefix convention — similar to how OpenAI uses `sk-` and Groq uses `gsk_`. The prefix makes it instantly obvious which service a key belongs to.
 
Generate one with:
 
```bash
python -c "import secrets; print('gllm_' + secrets.token_hex(24))"
```
 
There's no strict length requirement — real-world LLM provider keys typically run 39–156 characters, so this format sits comfortably in that range.
---

## Project Structure

```
fastapi-llm-service/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, /health and /generate routes
│   ├── model.py         # GPT-2 loading, lazy-load + singleton pattern
│   ├── auth.py          # API key verification
│   └── schemas.py       # Pydantic request/response models
├── .env.example         # Template for environment variables
├── .gitignore
├── .dockerignore
├── Dockerfile            # Multi-stage build
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Useful Docker Commands

```bash
docker-compose up --build -d    # build and run in the background
docker-compose logs -f          # follow logs
docker-compose down             # stop and remove the container
docker images                   # check image size
```

---

## Notes on Model Choice

GPT-2 was chosen because it's lightweight, well-supported by Hugging Face Transformers, and explicitly suggested in the project brief. It's a 2019-era model, so it generates fluent text but won't always be factually accurate — that's expected behavior for this model size, not a bug in the service.

Swapping models is a one-line change: just update `MODEL_NAME` in your `.env` file to something like `distilgpt2` for an even smaller footprint.