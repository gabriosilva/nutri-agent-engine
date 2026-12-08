# app/services/assistant_service.py
import asyncio
import datetime
import functools
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.nutri_agent import stream_graph_updates
from app.agents.shared.error_handling import (
    ErrorCategory,
    ErrorContext,
    ErrorSeverity,
    error_handler,
)
from app.agents.summary_assistant.assistant import summary_assistant
from app.clients.whatsapp import client as whatsapp_client
from app.core.config import logger, settings
from app.core.database import session_manager
from app.models import threads as threads_models
from app.models.payments import SubscriptionStatusEnum
from app.models.threads import ThreadStatusEnum
from app.models.users import RoleEnum
from app.repository.payments_repository import SubscriptionRepository
from app.repository.threads_repository import ThreadsRepository
from app.repository.users_repository import UserRepository
from app.schemas.whatsapp import WhatsAppMessage, WhatsAppMetadata
from app.services.auth_service import AuthService


def timing_decorator(func):
    @functools.wraps(func)
    async def async_wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        try:
            result = await func(*args, **kwargs)
            return result
        finally:
            end_time = time.perf_counter()
            execution_time = end_time - start_time
            logger.info(f"{func.__name__} executed in {execution_time:.4f} seconds")

    return async_wrapper


class WhatsappUtils:
    @staticmethod
    def fill_brazilian_phone_number(phone_number: str) -> str:
        if phone_number.startswith("55"):
            if len(phone_number[4:]) == 9:
                return phone_number
            else:
                first_part = phone_number[:4]
                second_part = phone_number[4:]
                return f"{first_part}9{second_part}"
        else:
            return phone_number


class AssistantService:
    @timing_decorator
    async def process_whatsapp_business_message(
        self,
        message: WhatsAppMessage,
        metadata: WhatsAppMetadata,
        contact_name: str | None = None,
    ):
        """
        Process incoming WhatsApp Business API message

        Args:
            message: WhatsApp Business API message object
            metadata: Metadata from the webhook
            contact_name: Optional contact name from webhook
        """
        logger.debug(
            f"Processing WhatsApp Business message: {message.id} from {message.from_}"
        )
        async with session_manager.session() as db_session:
            await self._process_whatsapp_business_message(
                message, metadata, contact_name, db_session
            )

    async def _process_whatsapp_business_message(
        self,
        message: WhatsAppMessage,
        metadata: WhatsAppMetadata,
        contact_name: str | None,
        db_session: AsyncSession,
    ):
        auth_svc = AuthService(db_session)
        threads_repo = ThreadsRepository(db_session)
        user_repo = UserRepository(db_session)

        # Store patient info early to avoid session access issues
        patient = None
        patient_id = None
        patient_first_name = None
        thread = None
        thread_id = None  # Store thread ID to ensure cleanup

        try:
            # Extract phone number from WhatsApp Business API format
            phone_number = message.from_
            formatted_phone_number = WhatsappUtils.fill_brazilian_phone_number(
                phone_number
            )
            patient = await user_repo.get_by_phone_number(
                formatted_phone_number, with_roles=True, load_subscriptions=True
            )

            if not patient:
                await whatsapp_client.send_text(
                    phone_number,
                    f"Parece que você não está cadastrado em nosso sistema. Você pode criar uma conta em {settings.FRONTEND_URL}.",
                )
                return

            # Store patient info immediately to avoid session access issues later
            patient_id = patient.id
            patient_first_name = patient.first_name

            if patient.phone_number_verified is False:
                await whatsapp_client.send_text(
                    phone_number,
                    "Para continuarmos, precisamos verificar o seu número de telefone. Por favor, clique no link abaixo para verificar o seu número.",
                )

                verification_token_link = await auth_svc.generate_phone_number_verification_token_and_get_link(
                    patient.id
                )

                await whatsapp_client.send_text(phone_number, verification_token_link)
                return

            has_active_subscription = (
                len(
                    [
                        sub
                        for sub in patient.subscriptions
                        if sub.status == SubscriptionStatusEnum.ACTIVE
                    ]
                )
                > 0
            )

            if not has_active_subscription:
                await whatsapp_client.send_text(
                    phone_number,
                    "Não encontrei uma assinatura ativa em sua conta. Para se juntar aos nossos usuários, acesse a plataforma e escolha um plano para começar.",
                )
                await whatsapp_client.send_text(
                    phone_number,
                    f"Acesse {settings.FRONTEND_URL} para escolher um plano.",
                )
                return

            # Check if user is experiencing technical issues
            if error_handler.is_user_experiencing_issues(patient.id):
                await whatsapp_client.send_text(
                    phone_number,
                    "🤗 Notei que você está enfrentando algumas dificuldades técnicas. Vou fazer o meu melhor para te ajudar de forma mais simples!",
                )

            thread = await threads_repo.get_by_user_id(patient.id, row_lock=True)

            if thread:
                thread_id = thread.id  # Store for cleanup
                if thread.status == ThreadStatusEnum.BUSY:
                    expired = (
                        datetime.datetime.now() - thread.updated_at
                    ) > datetime.timedelta(minutes=4)
                    if expired:
                        await threads_repo.delete_thread_by_id(thread.id)
                        thread = None
                        thread_id = None
                    else:
                        await whatsapp_client.send_text(
                            phone_number,
                            "Estou terminando de processar sua mensagem anterior. Por favor, aguarde um momento.",
                        )
                        return
                elif thread.status == ThreadStatusEnum.ERROR:
                    await threads_repo.delete_thread_by_id(thread.id)
                    thread = None
                    thread_id = None

            if not thread:
                thread = threads_models.Thread(
                    user_id=patient.id,
                    thread_id="",
                    status=threads_models.ThreadStatusEnum.BUSY,
                )
                await threads_repo.create(thread)
                thread_id = thread.id  # Store for cleanup

            # Extract message content based on type
            text_message: str = ""
            image_url: str = ""
            image_caption: str = ""
            audio_url: str = ""

            if message.type == "text" and message.text:
                text_message = message.text.body
            elif message.type == "image" and message.image:
                image_caption = message.image.caption or ""
                # Download the image and convert to base64 data URL
                if message.image.id:
                    try:
                        logger.info(
                            f"Downloading image media {message.image.id} for message {message.id}"
                        )
                        # Download and convert to base64 data URL
                        image_url = await whatsapp_client.get_media_as_base64_url(
                            message.image.id, message.image.mime_type
                        )
                        logger.info(
                            f"Successfully converted image to base64 for message {message.id}"
                        )
                    except Exception as e:
                        logger.error(
                            f"Error downloading image for message {message.id}: {e}",
                            exc_info=True,
                        )
                        # Inform user about the error
                        await whatsapp_client.send_text(
                            phone_number,
                            "📸 Recebi sua imagem, mas tive dificuldades para processá-la. Pode tentar enviar novamente?",
                        )
                        return
            elif message.type == "audio" and message.audio:
                # For audio, we would need to implement transcription
                # For now, just log that we received audio
                logger.info(
                    f"Received audio message {message.id}, audio processing not yet implemented"
                )
                await whatsapp_client.send_text(
                    phone_number,
                    "🎤 Recebi seu áudio! No momento ainda não consigo processar áudios, mas em breve terei essa funcionalidade. Por favor, envie uma mensagem de texto ou foto.",
                )
                return

            if image_url:
                await whatsapp_client.send_text(
                    phone_number,
                    "👀📸 Recebemos sua foto. Aguarde alguns segundos enquanto analisamos...",
                )

            logger.debug("Starting to process the message...")
            try:
                thread.status = ThreadStatusEnum.BUSY
                await threads_repo.update(thread)

                # Add timeout to prevent hanging
                timeout_duration = 30  # 30 seconds timeout
                try:
                    result_messages = await asyncio.wait_for(
                        stream_graph_updates(
                            text_message,
                            image_caption,
                            patient.id,
                            patient.first_name,
                            formatted_phone_number,
                            image_url,
                            audio_url,
                            db_session,
                            thread.thread_id,
                            message.id,
                        ),
                        timeout=timeout_duration,
                    )
                except asyncio.TimeoutError:
                    logger.error(f"Timeout processing message for patient {patient.id}")
                    await whatsapp_client.send_text(
                        phone_number,
                        "⏰ O processamento está demorando mais que o esperado. Que tal tentar me enviar uma mensagem mais simples?",
                    )
                    await threads_repo.update_thread_status_by_id(
                        thread.id, status=ThreadStatusEnum.ERROR
                    )
                    return

                result = result_messages[-1].content

                logger.debug(f"Result from stream_graph_updates: {result}")
                await whatsapp_client.send_text(
                    phone_number, result, reference_message_id=message.id
                )

                user_input_output_messages_for_summary = (
                    "\n User Input: "
                    + text_message
                    + "\n"
                    + "\n Assistant Output: "
                    + result
                )

                try:
                    summary = await asyncio.wait_for(
                        summary_assistant.process_input(result_messages),
                        timeout=10,  # 10 seconds timeout for summary
                    )
                    summary = (
                        summary[-1].content + user_input_output_messages_for_summary
                    )
                except asyncio.TimeoutError:
                    logger.warning(
                        f"Summary generation timeout for patient {patient.id}"
                    )
                    summary = (
                        user_input_output_messages_for_summary  # Use basic summary
                    )
                except Exception as summary_error:
                    logger.error(f"Summary generation error: {summary_error}")
                    summary = (
                        user_input_output_messages_for_summary  # Use basic summary
                    )

                thread.status = threads_models.ThreadStatusEnum.READY
                thread.thread_id = summary
                await threads_repo.update(thread)

            except Exception as e:
                logger.error(f"Error processing message: {e}", exc_info=True)

                # Handle database session rollback
                try:
                    await db_session.rollback()
                except Exception as rollback_error:
                    logger.error(f"Error during rollback: {rollback_error}")

                # Record the error using stored patient_id to avoid session access
                if patient_id:
                    error_context = ErrorContext(
                        user_id=patient_id,
                        action="processar mensagem do WhatsApp",
                        tool_name="assistant_service",
                        attempt=1,
                        max_attempts=1,
                        error_message=str(e),
                        error_category=ErrorCategory.BUSINESS_LOGIC,
                        severity=ErrorSeverity.HIGH,
                        timestamp=datetime.datetime.now(),
                        user_input=text_message,
                    )
                    error_handler.record_error(patient_id, error_context)

                # Clean up thread state using stored thread_id
                if thread_id:
                    try:
                        # Create a new session for cleanup to avoid rolled-back session issues
                        async with session_manager.session() as cleanup_session:
                            cleanup_threads_repo = ThreadsRepository(cleanup_session)
                            await cleanup_threads_repo.update_thread_status_by_id(
                                thread_id, status=ThreadStatusEnum.ERROR
                            )
                    except Exception as thread_error:
                        logger.error(
                            f"Error updating thread status during cleanup: {thread_error}"
                        )

                # Provide contextual error message based on error type
                if "database" in str(e).lower() or "connection" in str(e).lower():
                    error_message = "📊 Estou com dificuldades para acessar seus dados no momento. Vou tentar resolver isso rapidamente. Que tal tentar novamente em alguns minutos?"
                elif "timeout" in str(e).lower():
                    error_message = "⏰ O processamento está demorando mais que o esperado. Que tal me enviar uma mensagem mais simples? Por exemplo: 'Comi arroz e feijão no almoço'"
                elif patient_id and error_handler.is_user_experiencing_issues(
                    patient_id
                ):
                    error_message = f"😔 {patient_first_name}, notei que você está enfrentando várias dificuldades. Que tal me contar de forma bem simples o que você precisa? Estou aqui para ajudar! 🤗"
                else:
                    error_message = "🤖 Ocorreu um erro ao processar sua mensagem. Que tal tentar me contar de forma mais simples o que você precisa?"

                await whatsapp_client.send_text(phone_number, error_message)
                return

        except Exception as e:
            logger.error(f"Critical error processing message: {e}", exc_info=True)

            # Handle database session rollback for critical errors
            try:
                await db_session.rollback()
            except Exception as rollback_error:
                logger.error(f"Error during critical rollback: {rollback_error}")

            # Record critical service error using stored patient_id
            if patient_id:
                error_context = ErrorContext(
                    user_id=patient_id,
                    action="processar mensagem do WhatsApp",
                    tool_name="assistant_service",
                    attempt=1,
                    max_attempts=1,
                    error_message=str(e),
                    error_category=ErrorCategory.BUSINESS_LOGIC,
                    severity=ErrorSeverity.CRITICAL,
                    timestamp=datetime.datetime.now(),
                    user_input=message.text.message if message.text else "",
                )
                error_handler.record_error(patient_id, error_context)

            # Clean up thread state using stored thread_id with separate session
            if thread_id:
                try:
                    async with session_manager.session() as cleanup_session:
                        cleanup_threads_repo = ThreadsRepository(cleanup_session)
                        await cleanup_threads_repo.update_thread_status_by_id(
                            thread_id, status=ThreadStatusEnum.ERROR
                        )
                except Exception as thread_error:
                    logger.error(
                        f"Error updating thread status during critical cleanup: {thread_error}"
                    )

            # Send appropriate error message
            if patient_id and patient_first_name:
                if error_handler.is_user_experiencing_issues(patient_id):
                    error_message = f"😔 {patient_first_name}, estou enfrentando muitas dificuldades técnicas. Por favor, tente novamente mais tarde ou entre em contato com nosso suporte. Desculpe pelo inconveniente! 🙏"
                else:
                    error_message = "🚨 Ocorreu um erro inesperado. Por favor, tente novamente mais tarde ou entre em contato com nosso suporte se o problema persistir."
            else:
                error_message = "🚨 Ocorreu um erro ao processar sua mensagem. Por favor, tente novamente mais tarde."

            await whatsapp_client.send_text(phone_number, error_message)
            return
