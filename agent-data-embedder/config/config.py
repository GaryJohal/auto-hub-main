from pydantic_settings import BaseSettings
from pydantic import Field, AliasChoices


class Settings(BaseSettings):
    HALO_RESOURCE_URL: str
    HALO_CLIENT_SECRET: str
    HALO_AUTH_URL: str
    HALO_CLIENT_ID: str
    TENANT: str
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"
    SHAREPOINT_URL: str = Field(
        validation_alias=AliasChoices("SHAREPOINT_URL", "SHAREPOINT_AUTH_URL")
    )
    SHAREPOINT_CLIENT_ID: str = Field(
        validation_alias=AliasChoices("SHAREPOINT_CLIENT_ID", "CLIENT_ID")
    )
    SHAREPOINT_CLIENT_SECRET: str = Field(
        validation_alias=AliasChoices("SHAREPOINT_CLIENT_SECRET", "CLIENT_SECRET")
    )
    SHAREPOINT_SCOPE: str = Field(
        validation_alias=AliasChoices("SHAREPOINT_SCOPE", "SCOPE")
    )
    SHAREPOINT_GRANT_TYPE: str = Field(
        default="client_credentials",
        validation_alias=AliasChoices("SHAREPOINT_GRANT_TYPE", "GRANT_TYPE"),
    )

    PINECONE_API_KEY: str
    PINECONE_KB_INDEX: str = "kb-knowledge"
    PINECONE_TICKETS_INDEX: str = "tickets-rag"
    PINECONE_KB_HOST: str = "kb-knowledge-lpvzljk.svc.aped-4627-b74a.pinecone.io"
    model_config = {
        "env_file": ".env",
        "extra": "ignore", 
    }


settings = Settings()
