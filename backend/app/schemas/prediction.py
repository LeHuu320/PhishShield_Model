
from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    """
    Dữ liệu đầu vào gồm 66 đặc trưng của website.
    Giá trị None được chấp nhận để Pipeline xử lý dữ liệu thiếu.
    """

    model_config = ConfigDict(extra="forbid")

    features: dict[str, float | None] = Field(
        ...,
        description="Tập hợp 66 đặc trưng theo đúng tên trong mô hình"
    )

class URLPredictionRequest(BaseModel):
    """
    Dữ liệu đầu vào là URL website cần kiểm tra.
    Backend sẽ tự động trích xuất 66 đặc trưng.
    """

    model_config = ConfigDict(extra="forbid")

    url: str = Field(
        ...,
        min_length=1,
        max_length=2048,
        description="Địa chỉ URL website cần kiểm tra"
    )

class PredictionResponse(BaseModel):
    """Cấu trúc kết quả dự đoán."""

    prediction: int
    label: str
    phishing_probability: float
    legitimate_probability: float
    risk_level: str
    model_name: str


class URLPredictionResponse(BaseModel):
    """Cấu trúc kết quả dự đoán trực tiếp từ URL."""

    url: str
    prediction: int
    label: str
    phishing_probability: float
    legitimate_probability: float
    risk_level: str
    model_name: str