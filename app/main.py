import asyncio
from fastapi import FastAPI, Depends
from app.schemas import GenerateRequest, GenerateResponse, HealthResponse
from app.model import generate_text, MODEL_NAME
from app.auth import verify_api_key

app = FastAPI(
    title="FastAPI LLM Service",
    description="Production-ready LLM inference API using Hugging Face Transformers.",
    version="1.0.0",
)


@app.get("/health", response_model=HealthResponse, status_code=200)
async def health_check():
    return HealthResponse(
        status="ok",
        message="LLM service is running and ready to accept requests."
    )


@app.post("/generate", response_model=GenerateResponse, status_code=200)
async def generate(request: GenerateRequest, api_key: str = Depends(verify_api_key)):
    loop = asyncio.get_event_loop()

    generated = await loop.run_in_executor(
        None,
        generate_text,
        request.prompt,
        request.max_new_tokens
    )

    return GenerateResponse(
        generated_text=generated,
        model=MODEL_NAME
    )