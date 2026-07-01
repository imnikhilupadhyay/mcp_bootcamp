
from dotenv import load_dotenv
import os
from fastapi import HTTPException

load_dotenv()

openai_key = os.getenv("openai_key", "")

if openai_key == "":
    raise HTTPException("openAI key not provided")
    SystemExit()