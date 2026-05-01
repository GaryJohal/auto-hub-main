from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"

    PINECONE_API_KEY: str
    PINECONE_KB_INDEX: str = "kb-knowledge"
    PINECONE_TICKETS_INDEX: str = "tickets-rag"
    PINECONE_KB_HOST: str = "kb-knowledge-lpvzljk.svc.aped-4627-b74a.pinecone.io"

    model_config = {
        "env_file": ".env",
        "extra": "ignore",
    }


settings = Settings()
