from fastapi import HTTPException

import app.schemas.users as users_schemas
from app.repository import UserRepository
from app.core.config import logger


class PatientService:
    def __init__(self, db):
        self.db = db
        self.user_repository = UserRepository(db)

    async def get_patient_by_id(self, patient_id: int) -> users_schemas.UserDetails:
        try:
            patient = await self.user_repository.get(patient_id)
            if not patient:
                raise HTTPException(status_code=404, detail="Patient not found")
            return users_schemas.UserDetails.model_validate(patient)
        except Exception as e:
            raise HTTPException(status_code=500, detail="Internal Server Error")

    async def deactivate_nutritionist(
        self, patient_id: int, nutritionist_id: int
    ) -> None:
        try:
            await self.patient_repository.deactivate_nutritionist(
                patient_id, nutritionist_id
            )
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Internal Server Error")
