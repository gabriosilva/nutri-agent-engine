from typing import Annotated
from app.core.database import get_db_session
from app.clients.openai import client as openai_client
from app.clients.whatsapp import client as whatsapp_client, WhatsAppClient
from openai import OpenAI
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]
OAIClientDep = Annotated[OpenAI, Depends(openai_client)]
WhatsAppClientDep = Annotated[WhatsAppClient, Depends(whatsapp_client)]