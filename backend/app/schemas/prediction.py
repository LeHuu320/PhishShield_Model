from pydantic import BaseModel, ConfigDict, Field


class URLPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(..., min_length=1, max_length=2048)
