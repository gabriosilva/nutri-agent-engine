import datetime
from typing import Optional, List, Dict

from pydantic import BaseModel, ConfigDict, AwareDatetime

from app.models.meals import UnitType, MealType, MealItemType


class SearchFoodItemSchema(BaseModel):
    name: str
    category: str


class MealShort(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    image_url: Optional[str] = None
    type: MealType
    description: Optional[str] = None
    calories: Optional[float] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    consumed_at: AwareDatetime


class Meal(MealShort):
    meal_items: Optional[List["MealItem"]] = None


class MealItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    meal_id: int
    name: str
    type: MealItemType
    quantity: float
    unit: UnitType
    calories: float
    protein: float
    carbs: float
    fats: float
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CreateMealSchema(BaseModel):
    name: str
    type: MealType
    description: Optional[str] = None
    image_url: Optional[str] = None
    calories: Optional[float] = None
    consumed_at: Optional[datetime.datetime] = None
    meal_items: List["CreateMealItem"]


class CreateMealItem(BaseModel):
    name: str
    type: MealItemType
    quantity: float
    unit: UnitType
    calories: float
    protein: float
    carbs: float
    fats: float


class UpdateMealSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: Optional[str]
    type: Optional[MealType]
    description: Optional[str]
    calories: Optional[float]
    consumed_at: Optional[datetime.datetime] = None
    updated_at: Optional[datetime.datetime] = None
    meal_items: Optional[List["UpdateMealItem"]]


class UpdateMealSchemaRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: Optional[str]
    emoji: Optional[str]
    type: Optional[MealType]
    description: Optional[str]
    calories: Optional[float]
    consumed_at: Optional[datetime.datetime] = None
    updated_at: Optional[datetime.datetime] = None


class UpdateMealItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[int] = None
    meal_id: Optional[int] = None
    name: Optional[str] = None
    type: Optional[MealItemType] = None
    quantity: Optional[float] = None
    unit: Optional[UnitType] = None
    calories: Optional[float] = None
    protein: Optional[float] = None
    carbs: Optional[float] = None
    fats: Optional[float] = None
    updated_at: Optional[datetime.datetime] = None


class UpdateMealItemRequest(UpdateMealItem):
    emoji: Optional[str]


class CreateMealItemWithEmoji(CreateMealItem):
    emoji: str
    short_name: str


class RecordConsumptionRequest(CreateMealSchema):
    dish_name: str
    creative_description: str
    registered_success_message: str
    meal_general_emoji: str
    meal_items: List[CreateMealItemWithEmoji]


class DailyMetrics(BaseModel):
    date: datetime.datetime
    calories: float = 0.0
    water_consumption: float = 0.0


class MetricsOverview(BaseModel):
    total_calories: float = 0.0
    average_calories_per_meal: float = 0.0
    total_water_consumption: float = 0.0
    daily_calories: Dict[datetime.datetime, float] = {}
    daily_proteins: Dict[datetime.datetime, float] = {}
    daily_carbs: Dict[datetime.datetime, float] = {}
    daily_fats: Dict[datetime.datetime, float] = {}
    daily_water_consumption: Dict[datetime.datetime, float] = {}
    meal_count: int = 0
    most_consumed_meal_type: Optional[str] = None
    most_consumed_meal_item: Optional[str] = None  # New field
    highest_calorie_meal: Optional[Meal] = None  # New field
    health_streak_days: int = 0  # New field
    water_consistency_percentage: float = 0.0  # New field
    average_calories_per_weekday: Dict[int, float] = {}
    average_proteins_per_weekday: Dict[int, float] = {}
    average_carbs_per_weekday: Dict[int, float] = {}
    average_fats_per_weekday: Dict[int, float] = {}
    average_water_consumption_per_weekday: Dict[int, float] = {}
    average_calories_per_time_of_day: Dict[str, float] = {}


class MetricsIn(BaseModel):
    start_date: datetime.datetime
    end_date: datetime.datetime


class MealInById(BaseModel):
    meal_id: int
