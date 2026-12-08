from fastapi import APIRouter, Response, Depends, BackgroundTasks

import app.models.users as user_models
import app.schemas.auth as auth_schemas
import app.schemas.users as user_schemas
from app.core.config import logger
from app.dependencies.database import DBSessionDep
from app.services.auth_service import AuthService, AuthUtils

logger.debug("Importing auth routes")

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


@router.post("/login")
async def login(user: auth_schemas.UserLogin, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.login(user)


@router.get("/me")
async def me(db_session: DBSessionDep, token_data: auth_schemas.TokenData = Depends(AuthUtils.get_token_dt)):
    auth_svc = AuthService(db_session)
    return await auth_svc.get_user_by_id(token_data.sub)


@router.post("/register")
async def register_nutritionist(user: user_schemas.CreateUser, role: user_models.RoleEnum,
                                db: DBSessionDep):
    auth_svc = AuthService(db)
    return await auth_svc.register_user_and_send_verification_mail(user, role)


@router.post("/request_email_verification")
async def request_email_verification(email: str, db_session: DBSessionDep):
    pass


@router.post("/request_phone_verification")
async def request_phone_verification(phone_number: str, db_session: DBSessionDep):
    pass


@router.post("/verify_email")
async def verify_email(token: str, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.verify_email(token)


@router.post("/verify_phone")
async def verify_phone(token: str, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.verify_phone_number(token)


@router.post("/resend-email-verification")
async def resend_verification_email(email: str, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.resend_verification_email(email)


@router.post("/verify_phone")
async def verify_phone(token: str, db_session: DBSessionDep, response: Response):
    return {"message": "Phone verified"}


@router.post("/reset-password")
async def request_password_reset(reset_pwd: auth_schemas.ResetPasswordIn, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.reset_password(reset_pwd)


@router.post("/forgot-password")
async def request_password_reset(reset_pwd_req: auth_schemas.RequestPasswordReset, db_session: DBSessionDep):
    auth_svc = AuthService(db_session)
    return await auth_svc.request_password_reset(reset_pwd_req)


@router.post("/change-password")
async def change_password(change_pwd: auth_schemas.ChangePasswordIn, db_session: DBSessionDep,
                          token_data: auth_schemas.TokenData = Depends(AuthUtils.get_token_dt)) -> None:
    auth_svc = AuthService(db_session)
    return await auth_svc.change_password_authenticated(change_pwd, token_data.sub)


@router.put("/update-user")
async def update_user(user: user_schemas.UpdateUser, db_session: DBSessionDep,
                      token_data: auth_schemas.TokenData = Depends(AuthUtils.get_token_dt)):
    auth_svc = AuthService(db_session)
    return await auth_svc.update_user(token_data.sub, user)

@router.post("/update-phone")
async def update_phone_number(phone_number: str, db_session: DBSessionDep,
                              token_data: auth_schemas.TokenData = Depends(AuthUtils.get_token_dt)):
    auth_svc = AuthService(db_session)
    return await auth_svc.update_phone_number(token_data.sub, phone_number)