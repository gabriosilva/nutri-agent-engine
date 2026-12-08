from fastapi import APIRouter

import app.schemas.meals as meal_schemas
from app.core.config import logger

logger.debug("Importing meals routes")

router = APIRouter(
    prefix="/meals",
    tags=["meals"],
)


@router.get("")
async def get_meals(user_id: int):
    pass


@router.get("/{meal_id}")
async def get_meal_by_id(meal_id: int):
    pass


@router.post("")
async def create_meal(user_id: int, meal: meal_schemas.CreateMealSchema):
    pass


@router.delete("/{meal_id}")
async def delete_meal(meal_id: int):
    pass


@router.post("/{meal_id}")
async def update_meal(meal_id: int, meal: meal_schemas.UpdateMealSchema):
    pass
