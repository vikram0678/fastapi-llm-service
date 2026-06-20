import os
import logging
from threading import Lock
from transformers import pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL_NAME = os.getenv("MODEL_NAME", "gpt2")

_pipeline = None
_lock = Lock()


def get_pipeline():
    global _pipeline

    if _pipeline is not None:
        return _pipeline

    with _lock:
        if _pipeline is None:
            logger.info(f"Loading model: {MODEL_NAME} ...")
            _pipeline = pipeline(
                "text-generation",
                model=MODEL_NAME,
                device=-1,
            )
            logger.info(f"Model loaded successfully!")

    return _pipeline


def generate_text(prompt: str, max_new_tokens: int = 200) -> str:
    pipe = get_pipeline()
    logger.info(f"Generating text for prompt: '{prompt[:50]}'")

    results = pipe(
        prompt,
        max_new_tokens=max_new_tokens,
        do_sample=True,
        temperature=0.7,
        top_p=0.9,
        pad_token_id=50256,
        repetition_penalty=1.3,   # ] prevents repeating same sentences
        no_repeat_ngram_size=3,   # ]prevents repeating same 3 word phrases
    )

    return results[0]["generated_text"]