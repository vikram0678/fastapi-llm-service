import os
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader

 
# Read API key from environment variable
# NEVER hardcode the key in source code
# Set this in docker-compose.yml
 
API_KEY = os.getenv("API_KEY", "dev-secret-key")

 
# This tells FastAPI to look for
# "X-API-Key" in the request headers

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(api_key_header)):
    """
    This function runs on every /generate request.
    
    If key is missing or wrong → raise 401
    If key is correct          → do nothing, request continues
    """
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is missing. Pass it as X-API-Key header."
        )

    if api_key != API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key."
        )