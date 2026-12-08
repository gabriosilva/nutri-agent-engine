import datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import Enum as SqlEnum, ForeignKey, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import relationship

from app.core.database import Base


class UnitType(Enum):
    GRAMS = "grams"
    MILLILITERS = "milliliters"
    UNITS = "units"
    SLICES = "slices"
    CUPS = "cups"
    TABLESPOONS = "tablespoons"
    TEASPOONS = "teaspoons"
    OUNCES = "ounces"
    POUNDS = "pounds"


class UnitTypeShort(Enum):
    GRAMS = "g"
    MILLILITERS = "ml"
    UNITS = "un"
    SLICES = "fatia(s)"
    CUPS = "xic"
    TABLESPOONS = "colher de sopa"
    TEASPOONS = "colher de chá"
    OUNCES = "oz"
    POUNDS = "lb"


class MealType(Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"
    DRINK = "drink"
    WATER = "water"


class MealItemType(Enum):
    PROTEIN = "protein"
    VEGETABLE = "vegetable"
    FRUIT = "fruit"
    DAIRY = "dairy"
    GRAIN = "grain"
    FAT = "fat"
    DRINK = "drink"
    WATER = "water"
    SWEET = "sweet"
    OTHER = "other"


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    name: Mapped[str] = mapped_column(nullable=False)
    type: Mapped["MealType"] = mapped_column(
        SqlEnum(MealType, name="meal_type"), nullable=False
    )
    description: Mapped[str] = mapped_column()
    calories: Mapped[float] = mapped_column()
    consumed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc),
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        nullable=False, default=datetime.datetime.now
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        nullable=False, default=datetime.datetime.now, onupdate=datetime.datetime.now
    )
    image_url: Mapped[str] = mapped_column(nullable=True, default=None)
    meal_items: Mapped[List["MealItem"]] = relationship(
        cascade="all,delete", back_populates="meal"
    )
    user: Mapped["User"] = relationship("User", back_populates="meals")


class MealItem(Base):
    __tablename__ = "meal_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id"), nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    type: Mapped[MealItemType] = mapped_column(
        SqlEnum(MealItemType, name="meal_item_type"), nullable=False
    )
    quantity: Mapped[float] = mapped_column(nullable=False, default=0)
    unit: Mapped[UnitType] = mapped_column(
        SqlEnum(UnitType, name="unit_type"), nullable=False
    )
    calories: Mapped[float] = mapped_column(nullable=False, default=0)
    protein: Mapped[float] = mapped_column(nullable=False, default=0)
    carbs: Mapped[float] = mapped_column(nullable=False, default=0)
    fats: Mapped[float] = mapped_column(nullable=False, default=0)
    created_at: Mapped[datetime.datetime] = mapped_column(
        nullable=False, default=datetime.datetime.now
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        nullable=False, default=datetime.datetime.now, onupdate=datetime.datetime.now
    )
    meal: Mapped["Meal"] = relationship("Meal", back_populates="meal_items")
