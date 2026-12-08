from datetime import datetime, timezone

import pytz
from fastapi import HTTPException

import app.models.meals as meals_models
import app.schemas.meals as meals_schemas
from app.core.config import logger
from app.repository import MealRepository


class MealService:
    def __init__(self, db):
        self.db = db
        self.meal_repository = MealRepository(db)

    async def create_meal_with_items(
        self, user_id: int, meal: meals_schemas.CreateMealSchema
    ) -> meals_schemas.MealShort:
        try:
            consumed_at = (
                meal.consumed_at.replace(tzinfo=timezone.utc)
                if meal.consumed_at
                else None
            )
            if consumed_at is None:
                consumed_at = datetime.utcnow().replace(tzinfo=timezone.utc)

            _meal = meals_models.Meal(
                name=meal.name,
                type=meal.type,
                description=meal.description,
                calories=meal.calories,
                user_id=user_id,
                consumed_at=consumed_at,
            )

            _meal_items = [
                meals_models.MealItem(
                    meal_id=_meal.id,
                    name=meal_item.name,
                    type=meal_item.type,
                    quantity=meal_item.quantity,
                    unit=meal_item.unit,
                    calories=meal_item.calories,
                    protein=meal_item.protein,
                    carbs=meal_item.carbs,
                    fats=meal_item.fats,
                )
                for meal_item in meal.meal_items
            ]

            _meal.calories = sum([meal_item.calories for meal_item in _meal_items])
            _meal.meal_items = _meal_items
            created_meal = await self.meal_repository.create_meal(_meal)
            return meals_schemas.MealShort.model_validate(created_meal)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def update_meal(
        self, meal_id: int, meal: meals_schemas.UpdateMealSchema, userId
    ) -> meals_models.Meal | None:
        try:
            consumed_at = (
                meal.consumed_at.replace(tzinfo=timezone.utc)
                if meal.consumed_at
                else None
            )
            if consumed_at is None:
                consumed_at = datetime.utcnow().replace(tzinfo=timezone.utc)

            total_calories = 0

            meal_items = []

            for meal_item in meal.meal_items:
                total_calories += meal_item.calories
                meal_items.append(
                    meals_models.MealItem(
                        meal_id=meal_id,
                        name=meal_item.name,
                        type=meal_item.type,
                        quantity=meal_item.quantity,
                        unit=meal_item.unit,
                        calories=meal_item.calories,
                        protein=meal_item.protein,
                        carbs=meal_item.carbs,
                        fats=meal_item.fats,
                        updated_at=datetime.now(),
                    )
                )

            return await self.meal_repository.update_meal(
                meal_id=meal_id,
                name=meal.name or "",
                meal_type=meal.type,
                description=meal.description or "",
                calories=total_calories,
                consumed_at=consumed_at,
                meal_items=meal_items,
            )
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def delete_meal(self, meal_id: int, user_id: int) -> None:
        try:
            return await self.meal_repository.delete_user_meal(meal_id, user_id)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(f"Error deleting meal: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def get_meal_by_id(self, meal_id: int) -> meals_schemas.Meal:
        try:
            meal = await self.meal_repository.get_meal_by_id(meal_id, with_items=True)
            if not meal:
                raise HTTPException(status_code=404, detail="Refeição não encontrada")
            return meals_schemas.Meal.model_validate(meal)
        except HTTPException as e:
            raise e
        except Exception as e:
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def get_meals_by_user_id(self, user_id: int) -> list[meals_schemas.MealShort]:
        try:
            meals = await self.meal_repository.get_meals_by_user_id(
                user_id, sorted=True
            )
            return [meals_schemas.MealShort.model_validate(meal) for meal in meals]
        except HTTPException as e:
            raise e
        except Exception as e:
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def get_meal_metrics_by_user_id(
        self, user_id: int, start_date: datetime, end_date: datetime
    ) -> meals_schemas.MetricsOverview:
        try:
            meals = await self.meal_repository.get_meals_by_user_id_and_date_range(
                user_id, start_date.date(), end_date.date(), with_items=True
            )

            total_calories = 0.0
            total_water_consumption = 0.0
            meal_count = len(meals)
            daily_calories = {}
            daily_proteins = {}
            daily_carbs = {}
            daily_fats = {}
            daily_water = {}
            weekday_calories = {}
            weekday_proteins = {}
            weekday_carbs = {}
            weekday_fats = {}
            weekday_water = {}
            meal_time_calories = {}
            meal_time_proteins = {}
            meal_time_carbs = {}
            meal_time_fats = {}
            meal_type_count = {}
            most_consumed_meal_item_count = {}
            highest_calorie_meal = None
            high_calories_meal_amount = 0
            health_streak_days = 0
            consecutive_health_days = 0
            water_goal = 2.0  # 2 liters per day
            water_consistency_count = 0

            for meal in meals:
                current_total_calories = 0.0
                current_total_proteins = 0.0
                current_total_carbs = 0.0
                current_total_fats = 0.0

                total_water_consumption_per_day = 0.0

                if meal.meal_items:
                    for item in meal.meal_items:
                        current_total_carbs += item.carbs
                        current_total_proteins += item.protein
                        current_total_fats += item.fats
                        current_total_calories += item.calories

                        if item.type == meals_models.MealItemType.WATER:
                            total_water_consumption += item.quantity
                            total_water_consumption_per_day += item.quantity
                        # Track most consumed meal item
                        if item.name not in most_consumed_meal_item_count:
                            most_consumed_meal_item_count[item.name] = 0
                        most_consumed_meal_item_count[item.name] += 1

                total_calories += current_total_calories
                if highest_calorie_meal is None or (
                    current_total_calories > high_calories_meal_amount
                ):
                    highest_calorie_meal = meal
                    high_calories_meal_amount = current_total_calories

                meal_date = meal.consumed_at.date()
                str_meal_date = str(meal_date)
                if str_meal_date not in daily_calories:
                    daily_calories[str_meal_date] = 0.0
                    daily_proteins[str_meal_date] = 0.0
                    daily_carbs[str_meal_date] = 0.0
                    daily_fats[str_meal_date] = 0.0
                    daily_water[str_meal_date] = 0.0
                daily_calories[str_meal_date] += current_total_calories
                daily_fats[str_meal_date] += current_total_fats
                daily_proteins[str_meal_date] += current_total_proteins
                daily_carbs[str_meal_date] += current_total_carbs
                daily_water[str_meal_date] += total_water_consumption_per_day

                if meal.type not in meal_type_count:
                    meal_type_count[meal.type] = 0
                meal_type_count[meal.type] += 1

                weekday = meal.consumed_at.weekday()  # 0 = Monday, 6 = Sunday
                if weekday not in weekday_calories:
                    weekday_calories[weekday] = 0.0
                    weekday_proteins[weekday] = 0.0
                    weekday_carbs[weekday] = 0.0
                    weekday_fats[weekday] = 0.0
                    weekday_water[weekday] = 0.0
                weekday_calories[weekday] += current_total_calories
                weekday_proteins[weekday] += current_total_proteins
                weekday_carbs[weekday] += current_total_carbs
                weekday_fats[weekday] += current_total_fats
                weekday_water[weekday] += total_water_consumption_per_day

                hour = meal.consumed_at.hour
                if 5 <= hour < 12:
                    if "morning" not in meal_time_calories:
                        meal_time_calories["morning"] = 0.0
                        meal_time_proteins["morning"] = 0.0
                        meal_time_carbs["morning"] = 0.0
                        meal_time_fats["morning"] = 0.0
                    meal_time_calories["morning"] += current_total_calories
                    meal_time_proteins["morning"] += current_total_proteins
                    meal_time_carbs["morning"] += current_total_carbs
                    meal_time_fats["morning"] += current_total_fats

                elif 12 <= hour < 17:
                    if "afternoon" not in meal_time_calories:
                        meal_time_calories["afternoon"] = 0.0
                        meal_time_proteins["afternoon"] = 0.0
                        meal_time_carbs["afternoon"] = 0.0
                        meal_time_fats["afternoon"] = 0.0

                    meal_time_calories["afternoon"] += current_total_calories
                    meal_time_proteins["afternoon"] += current_total_proteins
                    meal_time_carbs["afternoon"] += current_total_carbs
                    meal_time_fats["afternoon"] += current_total_fats

                elif 17 <= hour < 21:
                    if "evening" not in meal_time_calories:
                        meal_time_calories["evening"] = 0.0
                        meal_time_proteins["evening"] = 0.0
                        meal_time_carbs["evening"] = 0.0
                        meal_time_fats["evening"] = 0.0

                    meal_time_calories["evening"] += current_total_calories
                    meal_time_proteins["evening"] += current_total_proteins
                    meal_time_carbs["evening"] += current_total_carbs
                    meal_time_fats["evening"] += current_total_fats
                else:
                    if "night" not in meal_time_calories:
                        meal_time_calories["night"] = 0.0
                        meal_time_proteins["night"] = 0.0
                        meal_time_carbs["night"] = 0.0
                        meal_time_fats["night"] = 0.0
                    meal_time_calories["night"] += current_total_calories
                    meal_time_proteins["night"] += current_total_proteins
                    meal_time_carbs["night"] += current_total_carbs
                    meal_time_fats["night"] += current_total_fats

                if (
                    daily_calories[str_meal_date] >= 1800
                    and daily_water[str_meal_date] >= water_goal
                ):
                    consecutive_health_days += 1
                else:
                    if consecutive_health_days > health_streak_days:
                        health_streak_days = consecutive_health_days
                    consecutive_health_days = 0

                # Track water consistency (how often the goal is reached)
                if daily_water[str_meal_date] >= water_goal:
                    water_consistency_count += 1

            if consecutive_health_days > health_streak_days:
                health_streak_days = consecutive_health_days

            average_calories_per_weekday = {
                day: calories / 7 for day, calories in weekday_calories.items()
            }
            average_proteins_per_weekday = {
                day: proteins / 7 for day, proteins in weekday_proteins.items()
            }
            average_carbs_per_weekday = {
                day: carbs / 7 for day, carbs in weekday_carbs.items()
            }
            average_fats_per_weekday = {
                day: fats / 7 for day, fats in weekday_fats.items()
            }
            average_water_consumption_per_weekday = {
                day: water / 7 for day, water in weekday_water.items()
            }
            average_calories_per_time_of_day = {
                time_of_day: calories / len(meals)
                for time_of_day, calories in meal_time_calories.items()
            }
            average_proteins_per_time_of_day = {
                time_of_day: proteins / len(meals)
                for time_of_day, proteins in meal_time_proteins.items()
            }
            average_carbs_per_time_of_day = {
                time_of_day: carbs / len(meals)
                for time_of_day, carbs in meal_time_carbs.items()
            }
            average_fats_per_time_of_day = {
                time_of_day: fats / len(meals)
                for time_of_day, fats in meal_time_fats.items()
            }
            most_consumed_meal_type = (
                max(meal_type_count, key=meal_type_count.get)
                if meal_type_count
                else None
            )
            most_consumed_meal_item = (
                max(
                    most_consumed_meal_item_count, key=most_consumed_meal_item_count.get
                )
                if most_consumed_meal_item_count
                else None
            )
            water_consistency_percentage = (
                (water_consistency_count / meal_count) * 100 if meal_count else 0
            )

            return meals_schemas.MetricsOverview(
                total_calories=total_calories,
                average_calories_per_meal=total_calories / meal_count
                if meal_count
                else 0.0,
                total_water_consumption=total_water_consumption,
                daily_calories=dict(daily_calories),
                daily_proteins=dict(daily_proteins),
                daily_carbs=dict(daily_carbs),
                daily_fats=dict(daily_fats),
                daily_water_consumption=dict(daily_water),
                meal_count=meal_count,
                most_consumed_meal_type=most_consumed_meal_type,
                most_consumed_meal_item=most_consumed_meal_item,
                highest_calorie_meal=highest_calorie_meal,
                health_streak_days=health_streak_days,
                water_consistency_percentage=water_consistency_percentage,
                average_calories_per_weekday=average_calories_per_weekday,
                average_proteins_per_weekday=average_proteins_per_weekday,
                average_carbs_per_weekday=average_carbs_per_weekday,
                average_fats_per_weekday=average_fats_per_weekday,
                average_calories_per_time_of_day=average_calories_per_time_of_day,
                average_proteins_per_time_of_day=average_proteins_per_time_of_day,
                average_carbs_per_time_of_day=average_carbs_per_time_of_day,
                average_fats_per_time_of_day=average_fats_per_time_of_day,
                average_water_consumption_per_weekday=average_water_consumption_per_weekday,
            )

        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")
