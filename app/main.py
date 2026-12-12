import asyncio
import json
import os
import secrets
from functools import lru_cache
from pathlib import Path

import groq
from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.security import APIKeyHeader
from langchain_groq import ChatGroq
from langgraph.errors import GraphRecursionError

from .domain import Comparison, Report
from .workflow import build_workflow


app = FastAPI(title="Supplier Quote Review", version="1.0")
key_header = APIKeyHeader(name="X-Service-Key", auto_error=False)
example = json.loads((Path(__file__).resolve().parents[1] / "examples/comparison.json").read_text())


def authorize(supplied: str | None = Depends(key_header)):
    expected = os.getenv("SERVICE_API_KEY")
    if not expected:
        raise HTTPException(503, "Configure SERVICE_API_KEY on the server.")
    if not supplied or not secrets.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(401, "Invalid service key.")


@lru_cache
def workflow():
    model = os.getenv("GROQ_MODEL")
    if not model or not os.getenv("GROQ_API_KEY"):
        raise HTTPException(503, "Set GROQ_API_KEY and GROQ_MODEL on the server.")
    return build_workflow(ChatGroq(model=model, temperature=0, max_tokens=800,
                                   timeout=30, max_retries=0))


@app.get("/healthz")
def health():
    return {"status": "ok", "revision": os.getenv("RENDER_GIT_COMMIT", "local")}


@app.post("/comparisons", response_model=Report, dependencies=[Depends(authorize)])
async def compare(request: Comparison = Body(openapi_examples={"demo": {"value": example}})):
    graph = workflow()
    try:
        async with asyncio.timeout(120):
            return await graph.ainvoke({"request": request})
    except groq.RateLimitError:
        raise HTTPException(429, "Groq rate limit reached. Retry later.")
    except (groq.APITimeoutError, TimeoutError):
        raise HTTPException(504, "Quote review timed out.")
    except groq.APIStatusError as exc:
        messages = {401: "Check the Render GROQ_API_KEY.", 403: "Check Groq model permissions.",
                    404: "Check GROQ_MODEL against models available to your Groq project.",
                    400: "Check model availability, tool-call support and input limits."}
        raise HTTPException(502, messages.get(exc.status_code, "Groq service error.")) from exc
    except groq.APIConnectionError:
        raise HTTPException(503, "Unable to reach Groq.")
    except (GraphRecursionError, ValueError):
        raise HTTPException(502, "The agent could not complete the review.")
