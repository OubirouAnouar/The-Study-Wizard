from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    llm_base_url: HttpUrl = HttpUrl("https://api.groq.com/openai/v1")
    llm_model: str = Field("openai/gpt-oss-20b", min_length=1)
    llm_api_key: SecretStr | None = None
    llm_timeout: float = Field(30, gt=0, allow_inf_nan=False)
    llm_max_tokens: int = Field(1536, ge=1, le=65536)
    llm_temperature: float = Field(0.2, ge=0, le=2)
