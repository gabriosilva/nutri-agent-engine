import logging
import re
import unicodedata
from typing import Dict, List

from crewai import Agent, Task, Crew, Process, LLM
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# Presumindo que a classe FindFoodTool no arquivo importado
# foi atualizada com a lógica de busca em lote.
from app.agents.meal_plan_assistant.tools.plan_find_food_tool import FindAllFoodsTool
from app.core.config import settings

# ========== CONFIG ==========
logging.getLogger('openai').setLevel(logging.WARNING)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
router = APIRouter()

llm_search = LLM(
    model="openai/gpt-4.1-mini-2025-04-14",
    api_key=settings.MEAL_CALCULATOR_OPENAI_KEY,
    temperature=0.7,
)

llm_nano = LLM(
    model="openai/gpt-4.1-nano",
    api_key=settings.MEAL_CALCULATOR_OPENAI_KEY,
    temperature=1,
)
llm_mini = LLM(
    model="openai/gpt-4.1-mini-2025-04-14",
    api_key=settings.MEAL_CALCULATOR_OPENAI_KEY,
    temperature=1,
)


def normalizar_texto(texto):
    texto = unicodedata.normalize('NFKD', texto)
    texto = texto.encode('ASCII', 'ignore').decode('ASCII')
    texto = re.sub(r'[^a-zA-Z0-9 ,%]', '', texto)
    texto = texto.lower().strip()
    texto = re.sub(r'\s+', ' ', texto)
    return texto


# ========== MODELOS ==========
class Alimento(BaseModel):
    nome: str
    quantidade: float = 100.0
    cal: float
    carb: float
    prot: float
    gord: float


class Limites(BaseModel):
    limites: Dict[str, List[int]]


class AlimentosClassificados(BaseModel):
    inteiros: Dict[str, Alimento]
    fracionaveis: Dict[str, Alimento]


class ResultadoFinal(BaseModel):
    alimentos_classificados: AlimentosClassificados
    limites: Limites


class ListaDeAlimentos(BaseModel):
    alimentos: List[Alimento]


class ResultadoBusca(BaseModel):
    alimentos_encontrados: List[Alimento]
    alimentos_nao_encontrados: List[str]


# ========== TOOLS ==========
tool_buscar_alimento_em_lote = FindAllFoodsTool()


# ========== AGENTES ==========
agente_busca_macros = Agent(
    role="Pesquisador Nutricional Eficiente",
    goal="Encontrar informações nutricionais para uma lista inteira de alimentos de uma só vez.",
    backstory=(
        "Você é um especialista em otimização de buscas em grandes bases de dados nutricionais "
        "e usa ferramentas que processam dados em lote para máxima eficiência."
    ),
    tools=[tool_buscar_alimento_em_lote],
    llm=llm_search,
    max_iter=2,
    verbose=True
)

agente_completa_taco = Agent(
    role="Nutricionista Estimador",
    goal="Completar informações nutricionais de alimentos não encontrados na busca inicial.",
    backstory="Você conhece profundamente a tabela TACO e sabe estimar valores nutricionais precisos para alimentos que não foram encontrados na base de dados primária.",
    llm=llm_nano,
    max_iter=1,
    verbose=True
)

agent_nutri = Agent(
    role="Nutri Classificador",
    goal="Classificar alimentos e montar a estrutura de plano alimentar final.",
    backstory="Você é um nutricionista meticuloso que recebe uma lista completa de alimentos e a organiza em um plano estruturado, definindo os limites de quantidade para cada um.",
    llm=llm_mini,
    max_iter=2,
    verbose=True
)

# ========== TASKS ==========
task_busca_macros = Task(
    description=(
        "Sua primeira tarefa é pegar as listas de alimentos dos campos de input 'inteiros' e 'fracionados' e combiná-las em uma única lista de consulta. "
        "Ignore os outros campos do input como 'plano' ou 'metas'.\n"
        "Listas de alimentos recebidas:\n"
        "- Inteiros: {inteiros}\n"
        "- Fracionados: {fracionados}\n\n"
        "Use a ferramenta 'buscar_informacoes_nutricionais' UMA ÚNICA VEZ, passando a lista combinada, para encontrar os dados de todos os alimentos."
    ),
    expected_output="Um objeto JSON com duas chaves: 'alimentos_encontrados' (uma lista de objetos 'Alimento') e 'alimentos_nao_encontrados' (uma lista de strings).",
    output_pydantic=ResultadoBusca,
    agent=agente_busca_macros,
)

task_completa_macros = Task(
    description=(
        "Você recebeu o resultado de uma busca em lote que contém 'alimentos_encontrados' e 'alimentos_nao_encontrados'.\n"
        "Para cada alimento na lista 'alimentos_nao_encontrados', use seu conhecimento da Tabela TACO para estimar seus valores nutricionais (cal, prot, carb, gord).\n"
        "Combine os alimentos da lista 'alimentos_encontrados' com suas novas estimativas para criar uma única lista final "
        "de todos os alimentos com seus dados completos."
    ),
    expected_output="Um objeto 'ListaDeAlimentos' contendo a lista unificada e completa de todos os alimentos com seus respectivos dados nutricionais.",
    output_pydantic=ListaDeAlimentos,
    agent=agente_completa_taco,
    context=[task_busca_macros],
)

task_nutri = Task(
    description=(
        """
        # CONTEXTO
        Você recebeu uma lista completa com todos os alimentos e seus macros nutricionais.
        Você também recebeu as listas originais de alimentos 'inteiros' e 'fracionados' do input inicial para saber como classificá-los.
        - Lista de Inteiros Original: {inteiros}
        - Lista de Fracionados Original: {fracionados}

        # REGRAS OBRIGATÓRIAS
        1. Percorra a lista de alimentos completa que você recebeu da tarefa anterior.
        2. Se o nome de um alimento (após normalização) estiver na lista de 'inteiros', coloque-o no dicionário `inteiros` do resultado final, com `quantidade` = **1.0** e um limite de `[0, 100]`.
        3. Se o nome de um alimento estiver na lista de 'fracionados', coloque-o no dicionário `fracionaveis`, com `quantidade` = **100.0** e um limite de `[0, 10000]`.
        4. Monte o objeto **ResultadoFinal** EXATAMENTE conforme o esquema, com as chaves corretas.
        5. Responda **somente** com o JSON válido final. Nenhum texto ou comentário fora do JSON.
        """
    ),
    expected_output="Objeto ResultadoFinal contendo os dicionários de alimentos classificados e seus respectivos limites.",
    output_pydantic=ResultadoFinal,
    agent=agent_nutri,
    context=[task_completa_macros],
)

# ========== CREW ==========
crew = Crew(
    agents=[agente_busca_macros, agente_completa_taco, agent_nutri],
    tasks=[task_busca_macros, task_completa_macros, task_nutri],
    process=Process.sequential,
    verbose=True
)


# ========== SERVIÇO PRINCIPAL ==========
# <--- MUDANÇA: Bloco mantido exatamente como no original.
class DietCalculatorService:
    def __init__(self):
        pass

    async def calculate_diet_macros(self, diet_input):
        try:
            entrada_raw = diet_input.estrutura_base
            metas_array = [
                diet_input.calorias,
                diet_input.macronutrientes.carboidratos,
                diet_input.macronutrientes.proteinas,
                diet_input.macronutrientes.gorduras,
            ]

            inteiros_raw = (
                diet_input.alimentos_inteiros
                if isinstance(diet_input.alimentos_inteiros, list)
                else [diet_input.alimentos_inteiros]
            )
            fracionados_raw = (
                diet_input.alimentos_fracionaveis
                if isinstance(diet_input.alimentos_fracionaveis, list)
                else [diet_input.alimentos_fracionaveis]
            )

            entrada = normalizar_texto(entrada_raw)
            inteiros = [normalizar_texto(item) for item in inteiros_raw if item]
            fracionados = [normalizar_texto(item) for item in fracionados_raw if item]

            payload = {
                "plano": entrada,
                "metas": metas_array,
                "inteiros": inteiros,
                "fracionados": fracionados,
            }

            result = crew.kickoff(inputs=payload)

            # <--- MUDANÇA: Retorno revertido para .raw para manter compatibilidade.
            return {"response": result.raw}
        except Exception as e:
            logger.error(f"Error starting diet plan: {e}", exc_info=True)
            raise HTTPException(
                status_code=500,
                detail="Erro Interno do Servidor. Tente novamente mais tarde.",
            )