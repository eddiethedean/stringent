"""Models shared by parser, validation and documentation tests."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    EmailStr,
    Tag,
)

from stringent import Format, Json


class Info(BaseModel):
    name: str
    age: int
    city: str


class Record(BaseModel):
    id: int
    info: Annotated[Info, Format("{name} | {age} | {city}") | Format("{name} {age} {city}")]
    email: EmailStr
    status: Literal["Active", "Inactive"]


class Item(BaseModel):
    id: int


item_pattern = Json() | Format("id={id}")
ParsedItem = Annotated[Item, item_pattern]


class Cat(BaseModel):
    age: int


class Dog(BaseModel):
    age: int


class Owner(BaseModel):
    pet: (
        Annotated[Cat, Format("cat={age}"), Tag("Cat")]
        | Annotated[Dog, Format("dog={age}"), Tag("Dog")]
    )
