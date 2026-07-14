import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel,Field
load_dotenv()
class Settings(BaseModel):
    ollama_model:str=os.getenv("OLLAMA_MODEL","qwen2.5:7b")
    max_file_size_mb:int=Field(default_factory=lambda:int(os.getenv("MAX_FILE_SIZE_MB","10")),ge=1)
    max_pages:int=Field(default_factory=lambda:int(os.getenv("MAX_PAGES","100")),ge=1)
    max_characters:int=Field(default_factory=lambda:int(os.getenv("MAX_CHARACTERS","300000")),ge=1000)
    max_retries:int=Field(default_factory=lambda:int(os.getenv("MAX_RETRIES","1")),ge=0,le=1)
    database_path:str=os.getenv("DATABASE_PATH","data/reviews.db")
    policy_path:str="app/policies/commercial_loans_v1.yaml"; max_graph_steps:int=20; node_timeout_seconds:int=60
