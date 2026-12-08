import datetime
from typing import List

from fastapi import APIRouter, Depends

import app.schemas.meals as meal_schemas
import app.schemas.users as users_schemas
from app.core.config import logger
from app.dependencies.database import DBSessionDep
from app.schemas.auth import TokenData
from app.services.auth_service import AuthUtils
from app.services.meal_service import MealService
from app.services.patient_service import PatientService

logger.debug("Importing patients routes")

router = APIRouter(
    prefix="/patients",
    tags=["patients"],
)


@router.get("/{patient_id}")
async def get_patient_by_id(
    patient_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
) -> users_schemas.UserDetails:
    patient_svc = PatientService(db)
    return await patient_svc.get_patient_by_id(token_data.sub)


@router.get("/{patient_id}/meals")
async def get_patient_meals(
    patient_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    meal_svc = MealService(db)
    return await meal_svc.get_meals_by_user_id(token_data.sub)


@router.get("/{patient_id}/metrics/meals")
async def get_patient_meals_metrics(
    start_date: datetime.datetime,
    end_date: datetime.datetime,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
) -> meal_schemas.MetricsOverview:
    meal_svc = MealService(db)
    return await meal_svc.get_meal_metrics_by_user_id(
        token_data.sub, start_date, end_date
    )


@router.get("/{patient_id}/meals/{meal_id}")
async def get_patient_meal_by_id(
    patient_id: int,
    meal_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    meal_svc = MealService(db)
    return await meal_svc.get_meal_by_id(meal_id)


@router.get("/{patient_id}/nutritionists")
async def get_patient_nutritionists(
    patient_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    patient_svc = PatientService(db)
    return await patient_svc.get_active_nutritionists_by_patient(token_data.sub)


@router.post("/{patient_id}/meals")
async def create_meal(
    patient_id: int,
    meal: meal_schemas.CreateMealSchema,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    meal_svc = MealService(db)
    return await meal_svc.create_meal_with_items(token_data.sub, meal)


@router.post("/{patient_id}/meals/{meal_id}")
async def update_meal(
    meal_id: int,
    meal: meal_schemas.UpdateMealSchema,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    meal_svc = MealService(db)
    return await meal_svc.update_meal(meal_id, meal, token_data.sub)


@router.delete("/{patient_id}/meals/{meal_id}")
async def delete_patient_meal(
    patient_id: int,
    meal_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    meal_svc = MealService(db)
    return await meal_svc.delete_meal(meal_id, token_data.sub)


@router.post("/{patient_id}/nutritionists/{nutritionist_id}/deactivate")
async def deactivate_nutritionist_patient_link(
    patient_id: int,
    nutritionist_id: int,
    db: DBSessionDep,
    token_data: TokenData = Depends(AuthUtils.get_token_dt),
):
    patient_svc = PatientService(db)
    return await patient_svc.deactivate_nutritionist(token_data.sub, nutritionist_id)
