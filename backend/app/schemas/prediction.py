from pydantic import StrictBool, BaseModel, ConfigDict, Field


class URLPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collect_public: StrictBool = False
    url: str = Field(..., min_length=1, max_length=2048)
