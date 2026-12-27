"""Tests for the parser functionality."""

from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr

from stringent import Format, ParsableModel


class Info(BaseModel):
    name: str
    age: int
    city: str


class Record(ParsableModel):
    id: int
    info: Annotated[Info, Format("{name} | {age} | {city}") | Format("{name} {age} {city}")]
    email: EmailStr
    status: Literal["Active", "Inactive"]
