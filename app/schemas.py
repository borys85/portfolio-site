"""Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LeadCreate(BaseModel):
    """Payload of the contact form (POST /api/submit-lead)."""

    name: str = Field(..., min_length=2, max_length=120)
    contact: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=10, max_length=5000)
    budget: Optional[str] = Field(None, max_length=80)

    @field_validator("name", "contact", "description", mode="before")
    @classmethod
    def strip_values(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class LeadOut(BaseModel):
    """Lead representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact: str
    description: str
    budget: Optional[str] = None
    created_at: datetime