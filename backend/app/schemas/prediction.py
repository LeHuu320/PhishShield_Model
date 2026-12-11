from pydantic import BaseModel, ConfigDict, Field

class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    features: dict[str, float | None] = Field(..., description="66 đặc trưng theo schema mô hình")

class URLPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(..., min_length=1, max_length=2048)

class FeatureExplanation(BaseModel):
    feature: str
    display_name: str
    value: float
    contribution: float
    direction: str
    impact: float

class PredictionResponse(BaseModel):
    prediction: int
    label: str
    phishing_probability: float
    legitimate_probability: float
    risk_level: str
    model_name: str
    decision_threshold: float
    backup_model_name: str | None = None
    backup_prediction: int | None = None
    model_disagreement: bool = False
    needs_manual_review: bool = False
    explanation: list[FeatureExplanation] = []
    explanation_method: str | None = None
    explanation_note: str | None = None

class URLPredictionResponse(PredictionResponse):
    url: str
