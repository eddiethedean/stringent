"""Models shared by parser, validation and documentation tests."""

from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr

from stringent import Format, Json, ParsableModel


class Info(BaseModel):
    name: str
    age: int
    city: str


class Record(ParsableModel):
    id: int
    info: Annotated[Info, Format("{name} | {age} | {city}") | Format("{name} {age} {city}")]
    email: EmailStr
    status: Literal["Active", "Inactive"]


class Item(ParsableModel):
    parser = Json() | Format("id={id}")
    id: int


class Cat(ParsableModel):
    parser = Format("cat={age}")
    age: int


class Dog(ParsableModel):
    parser = Format("dog={age}")
    age: int


class Owner(ParsableModel):
    pet: Cat | Dog
