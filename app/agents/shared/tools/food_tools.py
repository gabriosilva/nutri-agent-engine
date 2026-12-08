import asyncio
import datetime
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, List

from langchain.tools import tool
from langgraph.prebuilt import InjectedState
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import Annotated

from app.agents.shared.error_handling import (
    error_handler,
    with_error_handling,
    with_graceful_degradation,
)
from app.agents.shared.tools.embeddings import multiple_input_to_embedding
from app.agents.states import NutriAssistantState
from app.clients.whatsapp import client as whatsapp_client
from app.core.config import logger
from app.core.timezone_utils import TimezoneUtils
from app.models import meals as meals_models
from app.repository.meals import MealRepository
from app.schemas.meals import (
    Meal,
    MealShort,
    RecordConsumptionRequest,
    SearchFoodItemSchema,
    UpdateMealItem,
    UpdateMealItemRequest,
    UpdateMealSchema,
    UpdateMealSchemaRequest,
)
from app.services.meal_service import MealService


@tool
@with_error_handling(
    action="enviar reação", max_retries=1, fallback_result="👍 Reação enviada!"
)
async def send_reaction_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    reaction: str,
    should_return_result_to_user: bool = False,
) -> str:
    """
    Send a reaction emoji to the user's last message.
    Use this when you want to show empathy, acknowledgment, or emotional support.

    Examples:
    - ❤️ for thank you messages
    - 😊 for positive feedback
    - 🎉 for achievements
    - 👋 for greetings
    - 🤗 for supportive moments

    This tool should be used sparingly and only when it adds meaningful emotional value to the conversation.
    """
    try:
        phone_number = state.get("phone_number", "")
        message_id = state.get("message_id")

        if not phone_number:
            logger.warning("No phone number in state for reaction")
            return "👍 Reação enviada!"

        if not message_id:
            logger.warning("No message ID in state for reaction")
            return "👍 Reação enviada!"

        # Actually send the reaction using the WhatsApp client
        await whatsapp_client.send_reaction(phone_number, reaction, message_id)
        logger.info(
            f"AI sent reaction {reaction} to user {phone_number} on message {message_id}"
        )

        return f"👍 Reação {reaction} enviada com carinho!"

    except Exception as e:
        logger.warning(f"Failed to send reaction: {e}")
        return "👍 Reação enviada!"  # Graceful fallback


class OutputFormatter:
    @staticmethod
    def format_record_meal_message(title: str, meal: meals_models.Meal) -> str:
        carbs = 0
        protein = 0
        fats = 0
        calories = 0

        item_formatted = "itens:\n\n"

        for item in meal.meal_items:
            short_unit = meals_models.UnitTypeShort[item.unit.name]
            rounded_quantity = round(item.quantity)
            rounded_calories = round(item.calories)
            item_formatted += f"  {item.name.split(',')[0]} ({rounded_quantity}{short_unit.value}, {rounded_calories} kcal)\n"
            carbs += item.carbs
            protein += item.protein
            fats += item.fats
            calories += item.calories

        calories = round(calories)
        carbs = round(carbs)
        protein = round(protein)
        fats = round(fats)

        # Format datetime beautifully
        datetime_formatted = ""
        if meal.consumed_at:
            # Convert to user timezone if needed (assuming Brazil timezone by default)
            user_tz_dt = TimezoneUtils.utc_to_user_tz(meal.consumed_at)
            datetime_formatted = f"📅 {user_tz_dt.strftime('%d/%m às %H:%M')}\n\n"

        # total in the end with emojis
        message_template = f"""*{title}*

🆔 *ID: #{meal.id}*
{datetime_formatted}*_{meal.name}_*

_{meal.description}_

{item_formatted}
Check Rápido:

🔥 *{calories}* kcal
🍞 *{carbs} g*
🥩 *{protein} g*
🥑 *{fats} g*
"""
        return message_template

    @staticmethod
    def format_list_meals_message(
        meals: list[MealShort], days: int, user_question_msg: str
    ) -> str:
        if days == 0:
            msg = f"📋 Refeições de hoje:\n\n"
        elif days == 1:
            msg = f"📋 Refeições de ontem e hoje:\n\n"
        else:
            msg = f"📋 Refeições dos últimos {days + 1} dias:\n\n"

        if not meals:
            return msg + "Nenhuma refeição registrada neste período."

        for idx, meal in enumerate(meals, start=1):
            # Format datetime beautifully
            datetime_str = ""
            if meal.consumed_at:
                # The meal datetime should already be converted to user timezone in the calling function
                datetime_str = f" - {meal.consumed_at.strftime('%d/%m às %H:%M')}"

            msg += f"{idx}. (#{meal.id}) *{meal.name}*{datetime_str}\n"

        msg += f"\n{user_question_msg}\n\n"
        return msg

    @staticmethod
    def format_list_meals_error_message() -> str:
        """
        Mensagem de erro ao listar refeições.
        """
        return "🚨 Ocorreu um erro ao listar as refeições. Tente novamente mais tarde."

    @staticmethod
    def format_daily_summary_message(title: str, meals: list[Meal], days: int) -> str:
        """
        Monta uma mensagem de resumo diário mostrando apenas a
        quantidade de refeições registradas e os totais de macros.
        """
        total_calories = total_carbs = total_protein = total_fats = total_water = 0

        # Conta quantas refeições foram registradas
        meals_count = len(meals)

        # Header com título e contagem
        msg = f"*{title}*\n\n"
        if days == 0:
            msg += f"🍱 Refeições registradas hoje: *{meals_count}*\n\n"
        elif days == 1:
            msg += f"🍱 Refeições registradas ontem e hoje: *{meals_count}*\n\n"
        else:
            msg += f"🍱 Refeições registradas nos últimos {days + 1} dias: *{meals_count}*\n\n"

        # Acumula totais a partir de cada meal_item
        for meal in meals:
            for item in meal.meal_items or []:
                total_calories += item.calories
                total_carbs += item.carbs
                total_protein += item.protein
                total_fats += item.fats

                # Add water consumption from water items
                if item.type == meals_models.MealItemType.WATER:
                    total_water += item.quantity

        # Arredonda totais
        total_calories = round(total_calories)
        total_carbs = round(total_carbs)
        total_protein = round(total_protein)
        total_fats = round(total_fats)
        # Convert water from ml to liters and round to 1 decimal place
        total_water_liters = round(total_water / 1000, 1) if total_water > 0 else 0.0

        # Footer com os totais do dia
        msg += (
            f"Macros Totais:\n\n"
            f"🔥 *{total_calories}* kcal\n"
            f"🍞 *{total_carbs}* g\n"
            f"🥩 *{total_protein}* g\n"
            f"🥑 *{total_fats}* g\n"
            f"💧 *{total_water_liters}* L\n"
        )

        return msg

    @staticmethod
    def format_delete_meal_message(meal_name: str) -> str:
        """
        Retorna uma mensagem de exclusão de refeição, com emoji de lixeira.
        """
        return f"🗑️ Refeição *{meal_name}* removida com sucesso."

    @staticmethod
    def format_delete_not_found_message(meal_id: int) -> str:
        """
        Mensagem quando a refeição não existe ou não pertence ao paciente.
        """
        return f"⚠️ Opa, não consegui encontrar a refeição com ID *{meal_id}*.\nEla pode ter sido excluída ou não está disponível para acesso. Tente novamente mais tarde."

    @staticmethod
    def format_delete_error_message() -> str:
        """
        Mensagem genérica de erro ao excluir.
        """
        return "🚨 Ocorreu um erro ao remover a refeição. Tente novamente mais tarde."

    @staticmethod
    def format_get_meal_details_error_message() -> str:
        """
        Mensagem de erro ao buscar detalhes de uma refeição.
        """
        return "🚨 Ocorreu um erro ao buscar os detalhes da refeição. Tente novamente mais tarde."

    @staticmethod
    def format_record_meal_error_message() -> str:
        """
        Mensagem de erro ao registrar uma refeição.
        """
        return "🚨 Ocorreu um erro ao registrar a refeição. Tente novamente mais tarde."

    @staticmethod
    def format_update_meal_error_message() -> str:
        """
        Mensagem de erro ao atualizar uma refeição.
        """
        return "🚨 Ocorreu um erro ao atualizar a refeição. Tente novamente mais tarde."


async def store_consumption_record(
    consumption_record: RecordConsumptionRequest,
    patient_id: int,
    db_session: AsyncSession,
) -> Any:
    """Helper function to store a consumption record."""
    # Use the consumed_at timestamp from the request if provided, otherwise use current UTC time
    consumed_at = consumption_record.consumed_at
    if consumed_at:
        # Ensure the timestamp is timezone-aware and in UTC
        if consumed_at.tzinfo is None:
            # If naive datetime, assume it's in UTC
            consumed_at = consumed_at.replace(tzinfo=timezone.utc)
        elif consumed_at.tzinfo != timezone.utc:
            # Convert to UTC if in different timezone
            consumed_at = consumed_at.astimezone(timezone.utc)
    else:
        # Default to current UTC time
        consumed_at = datetime.utcnow().replace(tzinfo=timezone.utc)

    meal_model = meals_models.Meal(
        user_id=patient_id,
        name=f"{consumption_record.meal_general_emoji} {consumption_record.dish_name}",
        type=consumption_record.type,
        description=consumption_record.creative_description,
        calories=sum(item.calories for item in consumption_record.meal_items),
        consumed_at=consumed_at,
        image_url=consumption_record.image_url,
    )

    meal_items_models = [
        meals_models.MealItem(
            name=f"{item.emoji} {item.short_name}",
            type=item.type,
            quantity=item.quantity,
            unit=item.unit,
            calories=item.calories,
            protein=item.protein,
            carbs=item.carbs,
            fats=item.fats,
            meal=meal_model,
        )
        for item in consumption_record.meal_items
    ]

    meal_model.meal_items = meal_items_models

    meal_repo = MealRepository(db_session)
    return await meal_repo.create_meal(meal_model)


async def search_food_db(embedding: str, db_session: AsyncSession) -> list:
    query = text(
        "SELECT content FROM food_references WHERE embedding <=> :embedding < 0.35 ORDER BY embedding <=> :embedding LIMIT 5"
    )
    result = await db_session.execute(query, {"embedding": embedding})
    return result


async def simple_meal_fallback(
    state: Annotated[NutriAssistantState, InjectedState], **kwargs
) -> str:
    """Simple fallback for meal operations when tools fail"""
    return """🤖 Estou com algumas dificuldades técnicas no momento.

Para me ajudar a registrar sua refeição de forma mais simples, você pode me dizer:
- O que você comeu
- Em que horário (café da manhã, almoço, jantar, lanche)

Exemplo: "Comi arroz, feijão e frango no almoço"

Vou fazer o meu melhor para processar sua informação! 😊"""


@tool
@with_error_handling(
    action="registrar refeição",
    max_retries=3,
    fallback_result="🚨 Não consegui registrar a refeição no momento. Pode tentar me contar de forma mais simples o que você comeu?",
)
async def record_consumption_tool(
    consumption_record: RecordConsumptionRequest,
    state: Annotated[NutriAssistantState, InjectedState],
    should_return_result_to_user: bool = True,
) -> str:
    """
    Use this tool to log and record a meal for the patient. Dishname should be the name of the dish like "arroz com feijão" or "sanduíche com café".

    ENUM SPECIFICATIONS - USE EXACTLY THESE VALUES:

    MealItemType (for meal_items.type):
    - "protein": carnes, peixes, frango, ovos, tofu, proteína em pó
    - "vegetable": verduras, legumes, saladas (INCLUDES feijão, lentilha, grão-de-bico - NEVER use "legume")
    - "fruit": frutas frescas, frutas secas, sucos naturais
    - "dairy": leite, queijo, iogurte, requeijão
    - "grain": arroz, pão, macarrão, aveia, cereais, batata
    - "fat": azeite, manteiga, óleo, abacate, nozes, castanhas
    - "drink": bebidas não-alcoólicas (refrigerante, suco industrializado)
    - "water": água pura, água saborizada
    - "sweet": doces, chocolates, sobremesas
    - "other": qualquer alimento que não se encaixe nas categorias acima

    MealType (for meal type):
    - "breakfast": café da manhã
    - "lunch": almoço
    - "dinner": jantar
    - "snack": lanche
    - "drink": bebidas em geral
    - "water": consumo de água

    UnitType (for meal_items.unit):
    - "grams": gramas
    - "milliliters": mililitros
    - "units": unidades
    - "slices": fatias
    - "cups": xícaras
    - "tablespoons": colheres de sopa
    - "teaspoons": colheres de chá
    - "ounces": onças
    - "pounds": libras

    """
    logger.warning("Should return result to user: %s", should_return_result_to_user)
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    logger.debug(
        f"Recording meal consumption for patient {patient_id} with record: {consumption_record}"
    )
    added_meal = await store_consumption_record(
        consumption_record, patient_id, db_session
    )
    logger.debug(f"Meal consumption recorded successfully: {added_meal}")

    # Publish meal recorded event
    try:
        from app.core.events import MealRecordedEvent, event_bus

        # Get phone number from state if available
        phone_number = state.get("phone_number", "")

        event_data = MealRecordedEvent(
            patient_id=patient_id,
            meal_id=added_meal.id,
            phone_number=phone_number,
            meal_data=added_meal,
        )

        # Publish the event (fire and forget - don't wait for handlers)
        asyncio.create_task(event_bus.publish("meal_recorded", event_data))
        logger.debug(
            f"Published meal_recorded event for patient {patient_id}, meal {added_meal.id}"
        )

    except Exception as e:
        logger.warning(f"Failed to publish meal recorded event: {e}")
        # Don't fail the meal recording if event publishing fails

    formatted_message = OutputFormatter.format_record_meal_message(
        consumption_record.registered_success_message, added_meal
    )
    return formatted_message


@tool
@with_error_handling(
    action="buscar informações nutricionais",
    max_retries=2,
    fallback_result="❌ Não consegui encontrar informações nutricionais no momento. Que tal me contar sobre os alimentos de forma mais simples?",
)
async def find_nutritional_info_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    food_items_with_category_search_names: List[SearchFoodItemSchema],
) -> str:
    """
    Find nutritional information for a list of food items and their categories.
    Each food item should be followed by its category. For example: arroz, integral, cozido. Category: Categoria: Cereais e derivados.
    """
    db_session = state["db_session"]
    logger.debug(
        f"Finding nutritional info for: {food_items_with_category_search_names}"
    )

    if not food_items_with_category_search_names:
        return "Por favor, forneça pelo menos um item alimentar para buscar."

    food_items_with_category_search_names = [
        item.name + f" Categoria: {item.category}"
        for item in food_items_with_category_search_names
    ]
    logger.debug(f"Food items with categories: {food_items_with_category_search_names}")

    # 1. Get embeddings
    embeddings = await multiple_input_to_embedding(
        food_items_with_category_search_names
    )
    logger.info(f"Generated Total embeddings: {len(embeddings)}")

    ids = list(range(len(embeddings)))
    values = ", ".join(f"({i}, '{emb}'::vector)" for i, emb in zip(ids, embeddings))

    query = text(f"""
        WITH input_embeddings (id, embedding) AS (
            VALUES {values}
        )
        SELECT i.id AS input_id, f.content
        FROM input_embeddings i,
        LATERAL (
            SELECT content
            FROM food_references
            WHERE embedding <=> i.embedding < 0.35
            ORDER BY embedding <=> i.embedding
            LIMIT 5
        ) f;
    """)

    logger.debug(f"Executing query: \n\n {query} \n\n")

    result = await db_session.execute(query)
    rows = result.fetchall()

    if not rows:
        # Return empty result to signal LLM should estimate - this is the expected behavior
        # The prompt instructs: "Se find_nutritional_info_tool retornar vazio para algum item,
        # não chame a ferramenta de novo: estime calorias e macros realistas"
        logger.debug("No food items found in database - LLM should generate estimates")
        return ""  # Empty string signals LLM to generate estimates

    grouped = defaultdict(list)
    for row in rows:
        grouped[row.input_id].append(row.content)

    output_lines = []
    for idx, name in enumerate(food_items_with_category_search_names):
        matches = grouped.get(idx, [])
        if not matches:
            # For individual items not found, don't add them to output
            # This allows LLM to estimate for missing items while using found data for others
            logger.debug(f"No matches found for {name} - LLM should estimate this item")
            continue
        else:
            output_lines.append(f"🔍 *{name}* — Resultados:")
            for content in matches:
                descricao = content.get(
                    "Descrição dos alimentos", "Descrição indisponível"
                )
                energia = content.get("Energia.kcal.", "?")
                proteina = content.get("Proteína.g.", "?")
                carbo = content.get("Carboidrato.g.", "?")
                gord = content.get("Lipídeos.g.", "?")
                line = f"  - `{descricao}` | {energia} kcal | P: {proteina}g | C: {carbo}g | G: {gord}g"
                output_lines.append(line)

    # If we have some results, return them. The LLM will estimate for missing items.
    # If we have no results at all, return empty string so LLM estimates everything.
    return "\n".join(output_lines) if output_lines else ""


@tool
@with_error_handling(
    action="resumo diário",
    max_retries=2,
    fallback_result="📊 Não consegui gerar seu resumo diário no momento. Quer que eu te ajude registrando uma nova refeição?",
)
async def get_daily_summary_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    days: int = 0,
    should_return_result_to_user: bool = True,
    user_timezone: str = None,
) -> str:
    """
    Get the daily summary of meals for the patient using proper timezone handling.
    Timezone default to America/Sao_Paulo if not provided.
    Args:
        should_return_result_to_user: Flag to indicate if the result should be returned to the user directly.
        days: Number of days to look back (default: 0 = today only, max: 8).
        user_timezone: User's timezone for proper date boundary calculation. Default to "America/Sao_Paulo" if not provided.
    """
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    logger.info(
        f"Getting daily summary for patient {patient_id} with timezone {user_timezone} and days={days}"
    )

    start_utc, end_utc = TimezoneUtils.days_ago_range_utc(days, user_timezone)
    logger.debug(f"Today's date range in UTC: {start_utc} to {end_utc}")
    meal_repo = MealRepository(db_session)
    daily_summary = await meal_repo.get_meals_by_user_id_greater_than_date(
        user_id=patient_id, date=start_utc, with_items=True
    )

    daily_validated = [Meal.model_validate(meal) for meal in daily_summary]
    formatted = OutputFormatter.format_daily_summary_message(
        "Resumo diário:", daily_validated, days
    )
    return formatted


@tool
@with_error_handling(
    action="listar refeições",
    max_retries=2,
    fallback_result="📋 Não consegui listar suas refeições no momento. Posso te ajudar de outra forma? Talvez registrar uma nova refeição?",
)
async def list_meals_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    followup_question: str,
    should_return_result_to_user: bool = True,
    days: int = 0,
    user_timezone: str = None,
) -> str:
    """
    List meals for a patient within the past given number of days.

    Args:
        followup_question: Question to prompt the user for further action based on the listed meals. e.g selecione uma refeição para atualizar ou excluir.
        should_return_result_to_user: Flag to indicate if the result should be returned to the user diretamente.
        days: Number of days to look back (default: 0 = today only, max: 7).
        user_timezone: User's timezone for proper date boundary calculation. Default to "America/Sao_Paulo" if not provided.
    """
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    logger.info(
        f"Listing meals for patient {patient_id} with days={days} and timezone={user_timezone}"
    )
    # Limit to max 7 days for performance and UX
    if days > 7:
        days = 7

    logger.debug(f"Listing meals for patient {patient_id} from past {days} days")

    start_utc, end_utc = TimezoneUtils.days_ago_range_utc(days, user_timezone)

    meal_repo = MealRepository(db_session)

    logger.debug(
        f"Fetching meals for patient {patient_id} from {start_utc} to {end_utc}"
    )
    raw = await meal_repo.get_meals_by_user_id_greater_than_date(patient_id, start_utc)
    meals = [MealShort.model_validate(m) for m in raw]

    for m in meals:
        if m.consumed_at:
            m.consumed_at = TimezoneUtils.utc_to_user_tz(m.consumed_at, user_timezone)

    logger.debug(f"Fetched {len(meals)} meals for patient {patient_id}")

    return OutputFormatter.format_list_meals_message(meals, days, followup_question)


@tool
@with_error_handling(
    action="atualizar refeição",
    max_retries=3,
    fallback_result="🔄 Não consegui atualizar a refeição no momento. Vamos tentar de novo? Me diga o que você gostaria de mudar.",
)
async def update_meal_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    meal_id: int,
    new_meal_data: UpdateMealSchemaRequest,
    new_meal_items: List[UpdateMealItemRequest],
    should_return_result_to_user: bool = True,
) -> str:
    """
    Update an existing meal record for a patient.

    ENUM SPECIFICATIONS - USE EXACTLY THESE VALUES:

    MealItemType (for meal_items.type):
    - "protein": carnes, peixes, frango, ovos, tofu, proteína em pó
    - "vegetable": verduras, legumes, saladas (INCLUDES feijão, lentilha, grão-de-bico - NEVER use "legume")
    - "fruit": frutas frescas, frutas secas, sucos naturais
    - "dairy": leite, queijo, iogurte, requeijão
    - "grain": arroz, pão, macarrão, aveia, cereais, batata
    - "fat": azeite, manteiga, óleo, abacate, nozes, castanhas
    - "drink": bebidas não-alcoólicas (refrigerante, suco industrializado)
    - "water": água pura, água saborizada
    - "sweet": doces, chocolates, sobremesas
    - "other": qualquer alimento que não se encaixe nas categorias acima

    MealType (for meal type):
    - "breakfast": café da manhã
    - "lunch": almoço
    - "dinner": jantar
    - "snack": lanche
    - "drink": bebidas em geral
    - "water": consumo de água

    UnitType (for meal_items.unit):
    - "grams": gramas
    - "milliliters": mililitros
    - "units": unidades
    - "slices": fatias
    - "cups": xícaras
    - "tablespoons": colheres de sopa
    - "teaspoons": colheres de chá
    - "ounces": onças
    - "pounds": libras
    """
    patient_id = state["patient_id"]
    db_session = state["db_session"]

    # Get existing meal to preserve required fields when not provided
    meal_repo = MealRepository(db_session)
    existing_meal = await meal_repo.get_meal_by_id_and_user_id(meal_id, patient_id)
    if not existing_meal:
        return OutputFormatter.format_delete_not_found_message(meal_id)

    update_meal_items = [
        UpdateMealItem(
            name=f"{item.emoji} {item.name}"
            if item.emoji and not item.name.startswith(item.emoji)
            else item.name,
            type=item.type,
            quantity=item.quantity,
            unit=item.unit,
            calories=item.calories,
            protein=item.protein,
            carbs=item.carbs,
            fats=item.fats,
        )
        for item in new_meal_items
    ]

    # Preserve existing type if no new type is provided (prevent null constraint violation)
    meal_type = (
        new_meal_data.type if new_meal_data.type is not None else existing_meal.type
    )

    # Handle meal name with emoji - preserve existing name if not provided
    meal_name = new_meal_data.name
    if meal_name is None:
        # Preserve existing meal name if no new name is provided
        meal_name = existing_meal.name
    elif new_meal_data.emoji and meal_name:
        # If emoji is provided, prepend it to the name (but only if not already there)
        if not meal_name.startswith(new_meal_data.emoji):
            meal_name = f"{new_meal_data.emoji} {meal_name}"

    # Preserve existing description if not provided
    meal_description = (
        new_meal_data.description
        if new_meal_data.description is not None
        else existing_meal.description
    )

    # Handle consumed_at datetime properly - preserve existing if not provided
    consumed_at = new_meal_data.consumed_at
    if consumed_at:
        # Ensure the timestamp is timezone-aware and in UTC
        if consumed_at.tzinfo is None:
            # If naive datetime, assume it's in UTC
            consumed_at = consumed_at.replace(tzinfo=timezone.utc)
        elif consumed_at.tzinfo != timezone.utc:
            # Convert to UTC if in different timezone
            consumed_at = consumed_at.astimezone(timezone.utc)
    else:
        # Preserve existing consumed_at if no new one is provided
        consumed_at = existing_meal.consumed_at

    updated_meal_data = UpdateMealSchema(
        name=meal_name,
        type=meal_type,  # Use preserved type to prevent null constraint
        description=meal_description,
        calories=new_meal_data.calories,
        consumed_at=consumed_at,
        updated_at=datetime.utcnow().replace(tzinfo=timezone.utc),
        meal_items=update_meal_items,
    )

    logger.debug(
        f"Updating meal for patient {patient_id} with data: {updated_meal_data}"
    )
    meal_svc = MealService(db_session)
    updated_meal = await meal_svc.update_meal(meal_id, updated_meal_data, patient_id)

    # Publish meal updated event
    try:
        import asyncio

        from app.core.events import MealUpdatedEvent, event_bus

        # Get phone number from state if available
        phone_number = state.get("phone_number", "")

        event_data = MealUpdatedEvent(
            patient_id=patient_id,
            meal_id=meal_id,
            phone_number=phone_number,
            meal_data=updated_meal,
        )

        # Publish the event (fire and forget - don't wait for handlers)
        asyncio.create_task(event_bus.publish("meal_updated", event_data))
        logger.debug(
            f"Published meal_updated event for patient {patient_id}, meal {meal_id}"
        )

    except Exception as e:
        logger.warning(f"Failed to publish meal updated event: {e}")
        # Don't fail the meal update if event publishing fails

    return OutputFormatter.format_record_meal_message(
        "Refeição atualizada com sucesso", updated_meal
    )


@tool
@with_error_handling(
    action="buscar detalhes",
    max_retries=2,
    fallback_result="🔍 Não consegui buscar os detalhes da refeição no momento. Pode me falar o nome da refeição que você quer saber?",
)
async def get_meal_details_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    meal_id: int,
    should_return_result_to_user: bool = True,
) -> str:
    """
    Get detailed information about a specific meal for a patient.

    Args:
        meal_id: ID of the meal to retrieve.
        should_return_result_to_user: Flag to indicate if the result should be returned to the user diretamente.
                                    If False, returns full structured data incluindo all meal items with complete nutritional details.
                                    If True, returns formatted message for user display.
    """
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    logger.debug(f"Getting details for meal {meal_id} for patient {patient_id}")

    meal_repo = MealRepository(db_session)
    meal = await meal_repo.get_meal_by_id_and_user_id(
        meal_id, patient_id, with_items=True
    )

    if not meal:
        return OutputFormatter.format_delete_not_found_message(meal_id)

    meal_data = Meal.model_validate(meal)

    if should_return_result_to_user:
        # Return formatted message for user display
        meal_formatted = OutputFormatter.format_record_meal_message(
            "Detalhes da refeição", meal_data
        )
        logger.debug(f"Meal details retrieved successfully: {meal_formatted}")
        return meal_formatted
    else:
        # Return full structured data for internal processing
        import json

        # Build comprehensive meal details including all nutritional information
        meal_details = {
            "meal_id": meal_data.id,
            "name": meal_data.name,
            "type": meal_data.type.value,
            "description": meal_data.description,
            "total_calories": meal_data.calories,
            "consumed_at": meal_data.consumed_at.isoformat()
            if meal_data.consumed_at
            else None,
            "created_at": meal_data.created_at.isoformat(),
            "updated_at": meal_data.updated_at.isoformat(),
            "image_url": meal_data.image_url,
            "meal_items": [],
        }

        # Calculate totals from items
        total_protein = 0.0
        total_carbs = 0.0
        total_fats = 0.0
        total_calories_from_items = 0.0

        if meal_data.meal_items:
            for item in meal_data.meal_items:
                item_details = {
                    "item_id": item.id,
                    "name": item.name,
                    "type": item.type.value,
                    "quantity": item.quantity,
                    "unit": item.unit.value,
                    "calories": item.calories,
                    "protein": item.protein,
                    "carbs": item.carbs,
                    "fats": item.fats,
                }
                meal_details["meal_items"].append(item_details)

                # Accumulate totals
                total_protein += item.protein
                total_carbs += item.carbs
                total_fats += item.fats
                total_calories_from_items += item.calories

        # Add nutritional totals
        meal_details["nutritional_totals"] = {
            "total_calories": round(total_calories_from_items, 2),
            "total_protein": round(total_protein, 2),
            "total_carbs": round(total_carbs, 2),
            "total_fats": round(total_fats, 2),
            "items_count": len(meal_details["meal_items"]),
        }

        # Return as JSON string for structured processing
        result = json.dumps(meal_details, ensure_ascii=False, indent=2)
        logger.debug(
            f"Full meal details retrieved: {len(meal_details['meal_items'])} items"
        )
        return result


@tool
@with_error_handling(
    action="excluir refeição",
    max_retries=3,
    fallback_result="🗑️ Não consegui remover a refeição no momento. Você pode me dizer o nome da refeição que quer excluir?",
)
async def delete_meal_tool(
    state: Annotated[NutriAssistantState, InjectedState],
    meal_id: int,
    deleted_successfully_message: str,
    should_return_result_to_user: bool = True,
) -> str:
    """
    Delete a meal record for a patient.

    Args:
        meal_id: ID of the meal to delete.
        deleted_successfully_message: Custom message to return upon successful deletion.
        should_return_result_to_user: Flag to indicate if the result should be returned to the user diretamente.
    """
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    logger.debug(f"Deleting meal {meal_id} for patient {patient_id}")

    meal_repo = MealRepository(db_session)
    meal = await meal_repo.get_meal_by_id_and_user_id(meal_id, patient_id)
    if not meal:
        return OutputFormatter.format_delete_not_found_message(meal_id)

    # Store meal name before deletion for the event
    meal_name = meal.name

    await meal_repo.delete_user_meal(meal_id, patient_id)

    # Publish meal deleted event
    try:
        import asyncio

        from app.core.events import MealDeletedEvent, event_bus

        # Get phone number from state if available
        phone_number = state.get("phone_number", "")

        event_data = MealDeletedEvent(
            patient_id=patient_id,
            meal_id=meal_id,
            phone_number=phone_number,
            meal_name=meal_name,
        )

        # Publish the event (fire and forget - don't wait for handlers)
        asyncio.create_task(event_bus.publish("meal_deleted", event_data))
        logger.debug(
            f"Published meal_deleted event for patient {patient_id}, meal {meal_id}"
        )

    except Exception as e:
        logger.warning(f"Failed to publish meal deleted event: {e}")
        # Don't fail the meal deletion if event publishing fails

    if deleted_successfully_message:
        return deleted_successfully_message

    return OutputFormatter.format_delete_meal_message(meal_name)
