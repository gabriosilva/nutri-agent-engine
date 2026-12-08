# repositories/meal_repository.py
from datetime import datetime

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from datetime import datetime, time, timezone
import app.models.meals as meals_models


class MealRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_meal(self, meal: meals_models.Meal) -> meals_models.Meal:
        self.db.add(meal)
        await self.db.commit()
        await self.db.refresh(meal)

        # Load the meal with its items to ensure they're available
        stmt = (
            select(meals_models.Meal)
            .where(meals_models.Meal.id == meal.id)
            .options(joinedload(meals_models.Meal.meal_items))
        )
        result = await self.db.scalar(stmt)
        return result

    async def update_meal(
        self,
        meal_id: int,
        name: str,
        meal_type,
        description: str,
        calories: float,
        consumed_at,
        meal_items: list[meals_models.MealItem],
    ) -> meals_models.Meal | None:
        try:
            # Load the meal first
            _meal = await self.db.get(meals_models.Meal, meal_id)
            if not _meal:
                return None

            # Load existing meal_items separately to avoid lazy loading issues
            existing_items_stmt = select(meals_models.MealItem).where(
                meals_models.MealItem.meal_id == meal_id
            )
            existing_items_result = await self.db.scalars(existing_items_stmt)
            existing_items_list = existing_items_result.all()

            # Update meal fields
            _meal.name = name
            _meal.type = meal_type
            _meal.description = description
            _meal.calories = calories
            _meal.updated_at = datetime.now()
            if consumed_at:
                _meal.consumed_at = consumed_at

            # Map existing meal_items by their ID
            existing_items = {
                item.id: item for item in existing_items_list if item.id is not None
            }

            # Keep track of meal_item IDs to retain
            ids_to_keep = set()

            for item in meal_items:
                if item.id is not None and item.id in existing_items:
                    # Update existing meal_item
                    existing_item = existing_items[item.id]
                    existing_item.name = item.name
                    existing_item.type = item.type
                    existing_item.quantity = item.quantity
                    existing_item.unit = item.unit
                    existing_item.calories = item.calories
                    existing_item.protein = item.protein
                    existing_item.carbs = item.carbs
                    existing_item.fats = item.fats
                    existing_item.updated_at = item.updated_at
                    ids_to_keep.add(item.id)
                else:
                    # New meal_item, add to the database
                    item.meal_id = meal_id
                    self.db.add(item)

            # Remove meal_items that are no longer present
            for item in existing_items_list:
                if item.id not in ids_to_keep and item.id is not None:
                    await self.db.delete(item)

            await self.db.commit()
            await self.db.refresh(_meal)

            # Return the meal with items loaded
            return await self.get_meal_by_id(meal_id, with_items=True)

        except Exception as e:
            await self.db.rollback()
            raise e

    async def delete_meal(self, meal_id: int) -> None:
        stmt = delete(meals_models.Meal).where(meals_models.Meal.id == meal_id)
        await self.db.execute(stmt)
        await self.db.commit()

    async def delete_user_meal(self, meal_id: int, user_id: int) -> None:
        _meal = await self.db.get(meals_models.Meal, meal_id)
        if not _meal or _meal.user_id != user_id:
            return
        stmt_meal_items = delete(meals_models.MealItem).where(
            meals_models.MealItem.meal_id == meal_id
        )
        await self.db.execute(stmt_meal_items)
        stmt_meal = delete(meals_models.Meal).where(meals_models.Meal.id == meal_id)
        await self.db.execute(stmt_meal)
        await self.db.commit()

    async def get_meal_by_id(
        self, meal_id: int, with_items: bool = False
    ) -> meals_models.Meal | None:
        if with_items:
            stmt = (
                select(meals_models.Meal)
                .where(meals_models.Meal.id == meal_id)
                .options(joinedload(meals_models.Meal.meal_items))
            )
            return await self.db.scalar(stmt)
        return await self.db.get(meals_models.Meal, meal_id)

    async def get_meal_by_id_and_user_id(
        self, meal_id: int, user_id: int, with_items: bool = False
    ) -> meals_models.Meal | None:
        stmt = (
            select(meals_models.Meal)
            .where(meals_models.Meal.id == meal_id)
            .where(meals_models.Meal.user_id == user_id)
        )
        if with_items:
            stmt = stmt.options(joinedload(meals_models.Meal.meal_items))
        result = await self.db.scalars(stmt)
        return result.first()

    async def get_meals_by_user_id(
        self, user_id: int, sorted=False, with_items: bool = False
    ) -> list[meals_models.Meal]:
        stmt = select(meals_models.Meal).where(meals_models.Meal.user_id == user_id)
        if sorted:
            stmt = stmt.order_by(meals_models.Meal.consumed_at.desc())
        if with_items:
            stmt = stmt.options(joinedload(meals_models.Meal.meal_items))
        result = await self.db.scalars(stmt)
        return result.unique().all() if with_items else result.all()

    async def get_meals_by_user_id_greater_than_date(
        self, user_id: int, date: datetime, with_items: bool = False
    ) -> list[meals_models.Meal]:
        stmt = (
            select(meals_models.Meal)
            .where(meals_models.Meal.user_id == user_id)
            .where(meals_models.Meal.consumed_at > date)
        )
        if with_items:
            stmt = stmt.options(joinedload(meals_models.Meal.meal_items))
        result = await self.db.scalars(stmt)
        return result.unique().all()

    async def get_meals_by_user_id_and_date_range(
        self,
        user_id: int,
        start_date: datetime.date,
        end_date: datetime.date,
        with_items: bool = False,
    ) -> list[meals_models.Meal]:
        start_datetime = datetime.combine(start_date, time.min).replace(
            tzinfo=timezone.utc
        )
        end_datetime = datetime.combine(end_date, time.max).replace(tzinfo=timezone.utc)

        stmt = (
            select(meals_models.Meal)
            .where(meals_models.Meal.user_id == user_id)
            .where(meals_models.Meal.consumed_at.between(start_datetime, end_datetime))
        )
        if with_items:
            stmt = stmt.options(joinedload(meals_models.Meal.meal_items))
        result = await self.db.scalars(stmt)
        return result.unique().all() if with_items else result.all()
