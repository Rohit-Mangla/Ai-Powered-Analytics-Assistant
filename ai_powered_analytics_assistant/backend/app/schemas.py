from pydantic import BaseModel, EmailStr, Field, field_validator

class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    accept_terms: bool = False

    @field_validator("accept_terms")
    @classmethod
    def terms_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must accept the Terms and Conditions")
        return value

class LocationIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    class Config:
        from_attributes = True

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class AskIn(BaseModel):
    dataset_id: int
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: int | None = None

class CleanIn(BaseModel):
    remove_duplicates: bool = False
    missing_strategy: str = "none"
    outlier_strategy: str = "none"
