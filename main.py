from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests

app = FastAPI(title="Proxy Backend")

# CORS only needs to allow your frontend
origins = ["http://localhost:8080", "http://127.0.0.1:8080"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request body schema
class UserQuery(BaseModel):
    question: str

# -------------------------
# Proxy /ask endpoint
# -------------------------
@app.post("/ask")
async def ask_proxy(query: UserQuery):
    """
    Forward the request to another backend endpoint
    """
    try:
        print(f"Received question: {query.question}")
        # This is your "real backend" endpoint
        REAL_BACKEND_URL = "http://10.196.1.175:9001/echo360/ask"  # replace with your actual backend

        # Forward the request
        resp = requests.post(
            REAL_BACKEND_URL,
            json={"question": query.question},
            timeout=30
        )
        resp.raise_for_status()  # raise exception if status != 200

        # Return the response from the real backend directly
        return resp.json()

    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Error calling real backend: {str(e)}")
