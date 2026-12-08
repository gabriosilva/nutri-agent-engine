import secrets
import string
from datetime import datetime, timedelta
from typing import Optional, Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from pydantic import ValidationError

import app.models.auth as auth_models
import app.models.users as user_models
import app.schemas.auth as auth_schemas
import app.schemas.users as users_schemas
from app.clients.stripe import stripe_client
from app.clients.whatsapp import client as whatsapp_client
from app.core.config import settings, logger
from app.repository import UserRepository, AuthRepository
from app.repository.payments_repository import SubscriptionRepository
from app.services.mail_service import MailService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class AuthUtils:
    @staticmethod
    def generate_random_token(length: int = 32) -> str:
        return secrets.token_urlsafe(length)

    @staticmethod
    def generate_random_short_token(length=6):
        characters = string.ascii_letters + string.digits
        token = "".join(secrets.choice(characters) for _ in range(length))
        return token.upper()

    @staticmethod
    def generate_password_hash(password: str) -> str:
        ph = PasswordHasher()
        return ph.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        ph = PasswordHasher()
        return ph.verify(hashed_password, plain_password)

    @staticmethod
    def create_access_token(
        data: auth_schemas.TokenData, expires_delta: Optional[timedelta] = None
    ):
        data.exp = datetime.utcnow() + (
            expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        return jwt.encode(
            data.model_dump(), settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM
        ), data.exp

    @staticmethod
    def create_email_verification_token(user_id: int) -> str:
        expiration = datetime.utcnow() + timedelta(
            minutes=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
        )
        token_data = {"user_id": user_id, "exp": expiration, "type": "email"}
        token = jwt.encode(
            token_data, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM
        )
        return token

    @staticmethod
    def create_phone_verification_token(user_id: int) -> str:
        expiration = datetime.utcnow() + timedelta(
            minutes=settings.PHONE_VERIFICATION_TOKEN_EXPIRE_MINUTES
        )
        token_data = {"user_id": user_id, "exp": expiration, "type": "phone"}
        token = jwt.encode(
            token_data, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM
        )
        return token

    @staticmethod
    def decode_email_verification_token(token: str) -> int:
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM]
            )
            user_id = payload.get("user_id")
            type = payload.get("type")
            if type != "email":
                raise HTTPException(status_code=400, detail="Invalid token")
            if user_id is None:
                raise HTTPException(status_code=400, detail="Invalid token")
            return user_id
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=400, detail="Verification link expired.")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=400, detail="Invalid token")

    @staticmethod
    def decode_phone_verification_token(token: str) -> int:
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM]
            )
            user_id = payload.get("user_id")
            type = payload.get("type")
            if type != "phone":
                raise HTTPException(status_code=400, detail="Invalid token")
            if user_id is None:
                raise HTTPException(status_code=400, detail="Invalid token")
            return user_id
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=400, detail="Verification link expired.")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=400, detail="Invalid token")

    @staticmethod
    def decode_jwt_token(token: str) -> auth_schemas.TokenData:
        credentials_exception = HTTPException(
            status_code=401,
            detail="Não foi possível validar as credenciais",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM]
            )
            sub = payload.get("sub")
            exp = payload.get("exp")
            roles = payload.get("roles")
            email = payload.get("email")
            name = payload.get("name")
            phone_number = payload.get("phone_number")
            is_verified = payload.get("is_verified")
            has_active_subscription = payload.get("has_active_subscription")

            if sub is None:
                raise credentials_exception
            return auth_schemas.TokenData(
                sub=sub,
                exp=exp,
                email=email,
                name=name,
                roles=roles,
                phone_number=phone_number,
                is_verified=is_verified,
                has_active_subscription=has_active_subscription,
            )
        except (InvalidTokenError, ValidationError):
            raise credentials_exception

    @staticmethod
    def build_verification_token(
        user_id: int, token_type: auth_schemas.VerificationTypeEnum
    ) -> auth_models.VerificationToken:
        random_token = AuthUtils.generate_random_token()
        expires_at = datetime.utcnow() + timedelta(
            minutes=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
        )
        return auth_models.VerificationToken(
            user_id=user_id, type=token_type, token=random_token, expires_at=expires_at
        )

    @staticmethod
    def get_token_dt(
        token: Annotated[str, Depends(oauth2_scheme)],
    ) -> auth_schemas.TokenData:
        return AuthUtils.decode_jwt_token(token)


class AuthService:
    def __init__(self, db):
        self.db = db
        self.user_repository = UserRepository(db)
        self.auth_repository = AuthRepository(db)
        self.subscriptions_repository = SubscriptionRepository(db)

    async def register_user_and_send_verification_mail(
        self,
        user: users_schemas.CreateUser,
        role: user_models.RoleEnum,
        expires_at=None,
    ) -> users_schemas.UserDetails:
        try:
            cleaned_phone_number = (
                user.phone_number.replace(" ", "").replace("-", "").replace("+", "")
            )

            logger.debug(
                "Checking for duplicate email, phone number, and document number..."
            )
            if await self.user_repository.get_by_email(user.email):
                logger.warning("Attempt to register with an email already in use.")
                raise HTTPException(
                    status_code=400, detail="O email fornecido já está em uso."
                )

            if await self.user_repository.get_by_phone_number(cleaned_phone_number):
                logger.warning(
                    "Attempt to register with a phone number already in use."
                )
                raise HTTPException(
                    status_code=400,
                    detail="O número de telefone fornecido já está em uso.",
                )

            if (
                user.document_number is not None
                and await self.user_repository.get_by_document_number(
                    user.document_number
                )
            ):
                logger.warning(
                    "Attempt to register with a document number already in use."
                )
                raise HTTPException(
                    status_code=400, detail="O CPF fornecido já está em uso."
                )

            logger.debug(f"Getting role: {role.value}...")
            role = user_models.RoleEnum.PATIENT
            _role = await self.auth_repository.get_role_by_name(role.value)
            if not _role:
                logger.error("Error retrieving role.")
                raise HTTPException(
                    status_code=500,
                    detail="Erro interno do servidor ao definir o papel do usuário.",
                )

            logger.debug("Creating customer in Stripe...")
            customer = stripe_client.Customer.create(
                email=user.email,
                name=user.first_name,
                phone=cleaned_phone_number,
                metadata={"user_type": role.value},
            )
            logger.debug(f"Customer created in Stripe with ID: {customer.id}")

            logger.debug("Creating user in the database...")
            _user = user_models.User(**user.model_dump())
            _user.phone_number = cleaned_phone_number
            _user.stripe_customer_id = customer.id
            _user.roles = [_role]
            _user.password = AuthUtils.generate_password_hash(user.password)
            user = await self.user_repository.create(_user)
            logger.debug(f"User created with ID: {user.id}")

            logger.debug("Generating email verification token...")
            token = AuthUtils.create_email_verification_token(user.id)
            verification_link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
            logger.debug("Email verification link generated.")

            logger.debug("Saving verification token in the database...")
            verification_token = auth_models.VerificationToken(
                user_id=user.id,
                type=auth_models.VerificationTypeEnum.EMAIL,
                token=token,
                expires_at=expires_at,
            )
            await self.auth_repository.add_verification_token(verification_token)
            logger.debug("Verification token saved successfully.")

            logger.debug(f"Sending verification email to {user.email}...")
            MailService.send_user_verification_email(
                user.email, user.first_name, verification_link
            )
            logger.debug("Verification email sent.")

            return users_schemas.UserDetails.model_validate(user)

        except HTTPException as e:
            logger.error(f"HTTP Exception during registration: {e.detail}")
            raise e
        except Exception as e:
            logger.exception("Unexpected error during user registration.")
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def verify_email(self, token: str) -> auth_schemas.UserVerificationOutput:
        try:
            user_id = AuthUtils.decode_email_verification_token(token)
            user = await self.user_repository.get(user_id)
            verification_token = await self.auth_repository.get_verification_token(
                token
            )
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            if user.email_verified:
                raise HTTPException(status_code=400, detail="Email já verificado")
            user.email_verified = True
            user.is_verified = True
            await self.user_repository.update(user)
            await self.auth_repository.remove_verification_token(verification_token)
            return auth_schemas.UserVerificationOutput(is_verified=True)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def verify_phone_number(
        self, token: str
    ) -> auth_schemas.UserVerificationOutput:
        try:
            user_id = AuthUtils.decode_phone_verification_token(token)
            user = await self.user_repository.get(user_id)
            verification_token = await self.auth_repository.get_verification_token(
                token
            )
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            if user.phone_number_verified:
                raise HTTPException(status_code=400, detail="Celular já verificado")
            user.phone_number_verified = True
            user.is_verified = True
            await self.user_repository.update(user)
            await self.auth_repository.remove_verification_token(verification_token)
            await whatsapp_client.send_text(
                user.phone_number, "Seu número de telefone foi verificado com sucesso."
            )
            return auth_schemas.UserVerificationOutput(is_verified=True)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def resend_verification_email(self, user_email: str):
        user = await self.user_repository.get_by_email(user_email)
        if not user:
            raise HTTPException(status_code=404, detail="Usuário não encontrado")
        if user.email_verified:
            raise HTTPException(status_code=400, detail="Email já verificado")

        existing_token = await self.auth_repository.get_active_verification_token_by_user_id_and_type(
            user.id, auth_models.VerificationTypeEnum.EMAIL
        )
        cooldown_minutes = 5

        if existing_token:
            time_since_creation = datetime.utcnow() - existing_token.created_at
            if time_since_creation < timedelta(minutes=cooldown_minutes):
                remaining_time = cooldown_minutes - (time_since_creation.seconds // 60)
                raise HTTPException(
                    status_code=429,
                    detail=f"Por favor, aguarde {remaining_time} minutos antes de solicitar um novo email de verificação.",
                )
            else:
                await self.auth_repository.remove_verification_token(existing_token)

        token = AuthUtils.create_email_verification_token(user.id)
        expires_at = datetime.utcnow() + timedelta(
            minutes=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
        )
        verification_token = auth_models.VerificationToken(
            user_id=user.id,
            type=auth_models.VerificationTypeEnum.EMAIL,
            token=token,
            expires_at=expires_at,
        )
        await self.auth_repository.add_verification_token(verification_token)

        verification_link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
        MailService.send_user_verification_email(
            user.email, user.first_name, verification_link
        )
        return {"message": "Email de verificação reenviado com sucesso."}

    async def generate_phone_number_verification_token_and_get_link(
        self, user_id: int
    ) -> str:
        try:
            user = await self.user_repository.get(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            if user.phone_number_verified:
                raise HTTPException(status_code=400, detail="Celular já verificado")

            existing_token = await self.auth_repository.get_active_verification_token_by_user_id_and_type(
                user_id, auth_models.VerificationTypeEnum.PHONE
            )
            cooldown_minutes = 5

            if existing_token:
                time_since_creation = datetime.utcnow() - existing_token.created_at
                if time_since_creation < timedelta(minutes=cooldown_minutes):
                    verification_link = f"{settings.FRONTEND_URL}/verify-phone?token={existing_token.token}"
                    return verification_link
                else:
                    await self.auth_repository.remove_verification_token(existing_token)

            token = AuthUtils.create_phone_verification_token(user_id)
            expires_at = datetime.utcnow() + timedelta(
                minutes=settings.PHONE_VERIFICATION_TOKEN_EXPIRE_MINUTES
            )
            verification_token = auth_models.VerificationToken(
                user_id=user_id,
                type=auth_models.VerificationTypeEnum.PHONE,
                token=token,
                expires_at=expires_at,
            )
            await self.auth_repository.add_verification_token(verification_token)
            verification_link = f"{settings.FRONTEND_URL}/verify-phone?token={token}"
            return verification_link
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def update_phone_number(self, user_id: int, phone_number: str):
        try:
            user = await self.user_repository.get(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            cleaned_phone_number = (
                phone_number.replace(" ", "").replace("-", "").replace("+", "")
            )

            if user.phone_number == cleaned_phone_number:
                return users_schemas.UserDetails.model_validate(user)

            if await self.user_repository.get_by_phone_number(cleaned_phone_number):
                raise HTTPException(
                    status_code=400,
                    detail="O número de telefone fornecido já está em uso.",
                )
            user.phone_number = cleaned_phone_number
            user.phone_number_verified = False
            user.is_verified = False
            await self.user_repository.update(user)
            return users_schemas.UserDetails.model_validate(user)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def login(
        self, user_login: auth_schemas.UserLogin
    ) -> users_schemas.SessionTokenOutput:
        try:
            user = await self.user_repository.get_by_email_or_phone_number(
                user_login.email, user_login.phone_number
            )

            if not user:
                raise HTTPException(status_code=401, detail="Usuário não encontrado")
            try:
                if not AuthUtils.verify_password(user_login.password, user.password):
                    raise HTTPException(
                        status_code=401, detail="Email ou senha inválidos"
                    )
            except VerifyMismatchError:
                raise HTTPException(status_code=401, detail="Email ou senha inválidos")

            has_active_subscription = (
                await self.subscriptions_repository.user_has_active_subscription(
                    user.id
                )
            )

            token_data = auth_schemas.TokenData(
                sub=user.id,
                roles=[role.name for role in user.roles],
                email=user.email,
                name=user.first_name,
                phone_number=user.phone_number,
                is_verified=user.is_verified,
                has_active_subscription=has_active_subscription,
            )
            jwt_token, exp = AuthUtils.create_access_token(token_data)
            user_summary = users_schemas.UserSummary.model_validate(user)
            return users_schemas.SessionTokenOutput(
                token=jwt_token,
                expires_at=exp,
                user=user_summary,
                roles=user.roles,
                has_active_subscription=has_active_subscription,
            )
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def reset_password(self, reset_pwd: auth_schemas.ResetPasswordIn):
        try:
            reset_token_obj = await self.auth_repository.get_password_reset_token(
                reset_pwd.token
            )
            if not reset_token_obj:
                raise HTTPException(
                    status_code=400, detail="Token Inválido ou expirado"
                )
            if reset_token_obj.expires_at < datetime.now():
                await self.auth_repository.remove_password_reset_token(reset_token_obj)
                raise HTTPException(
                    status_code=400, detail="Token Inválido ou expirado"
                )
            user = await self.user_repository.get(reset_token_obj.user_id)
            if not user:
                raise HTTPException(
                    status_code=404, detail="Token Inválido ou expirado"
                )
            user.password = AuthUtils.generate_password_hash(reset_pwd.password)
            await self.user_repository.update(user)
            await self.auth_repository.remove_password_reset_token(reset_token_obj)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def request_password_reset(
        self, reset_pwd_req: auth_schemas.RequestPasswordReset
    ):
        try:
            user = await self.user_repository.get_by_email(reset_pwd_req.email)
            if not user:
                raise HTTPException(
                    status_code=404, detail="Email inválido ou não cadastrado"
                )

            existing_token = (
                await self.auth_repository.get_password_reset_token_by_user_id(user.id)
            )
            cooldown_minutes = 5

            if existing_token:
                time_since_creation = datetime.utcnow() - existing_token.created_at
                if time_since_creation < timedelta(minutes=cooldown_minutes):
                    remaining_time = cooldown_minutes - (
                        time_since_creation.seconds // 60
                    )
                    raise HTTPException(
                        status_code=429,
                        detail=f"Por favor, aguarde {remaining_time} minutos antes de solicitar uma nova redefinição de senha.",
                    )
                else:
                    await self.auth_repository.remove_password_reset_token(
                        existing_token
                    )

            token = AuthUtils.generate_random_token()
            expires_at = datetime.now() + timedelta(
                minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
            )
            reset_token = auth_schemas.CreatePasswordResetToken(
                token=token, expires_at=expires_at
            )
            reset_token_obj = auth_models.PasswordResetToken(**reset_token.model_dump())
            reset_token_obj.user_id = user.id
            await self.auth_repository.add_password_reset_token(reset_token_obj)
            reset_link = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"
            MailService.send_password_reset_email(
                user.email, user.first_name, reset_link
            )
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def change_password_authenticated(
        self, change_pwd: auth_schemas.ChangePasswordIn, user_id: int
    ):
        try:
            user = await self.user_repository.get(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            try:
                AuthUtils.verify_password(change_pwd.old_password, user.password)
            except VerifyMismatchError:
                raise HTTPException(status_code=500, detail="Senha antiga inválida")
            user.password = AuthUtils.generate_password_hash(change_pwd.new_password)
            await self.user_repository.update(user)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def get_user_by_id(self, user_id: int) -> users_schemas.UserDetails:
        try:
            user = await self.user_repository.get(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")
            user_details = users_schemas.UserDetails.model_validate(user)
            user_details.roles = user.roles
            has_active_subscription = (
                await self.subscriptions_repository.user_has_active_subscription(
                    user_id
                )
            )

            user_details.has_active_subscription = has_active_subscription

            return user_details
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")

    async def update_user(
        self, user_id: int, user: users_schemas.UpdateUser
    ) -> users_schemas.UserDetails:
        try:
            user_db = await self.user_repository.get(user_id)
            if not user_db:
                raise HTTPException(status_code=404, detail="Usuário não encontrado")

            for key, value in user.model_dump().items():
                if value is not None:
                    setattr(user_db, key, value)
            user_db.updated_at = datetime.now()
            await self.user_repository.update(user_db)
            return users_schemas.UserDetails.model_validate(user_db)
        except HTTPException as e:
            raise e
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Erro interno do servidor")
