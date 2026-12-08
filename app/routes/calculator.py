from fastapi import APIRouter, HTTPException, Depends

import app.schemas.calculator as calculator_schema
import app.services.diet_calculator_service as diet_service
from app.agents.meal_plan_assistant.tools.optimizer_tool_real_time import OptimizerTool_real_time
from app.core.config import logger
from app.dependencies.database import DBSessionDep
from app.schemas.auth import TokenData
from app.services.auth_service import AuthUtils

logger.debug("Importing calculator routes")

router = APIRouter(
    prefix="/calculator",
    tags=["calculator"],
)


@router.post("/calculate-diet")
async def calculate_diet_macros(diet_input: calculator_schema.PlanoAlimentarSchema, db: DBSessionDep,
                                token_data: TokenData = Depends(AuthUtils.get_token_dt)):
    diet_svc = diet_service.DietCalculatorService()
    result = await diet_svc.calculate_diet_macros(diet_input)
    return result


@router.post(
    "/optimize-diet",
    response_model=calculator_schema.ResultadoOtimizacaoSchema,
    summary="Otimiza uma dieta",
    description="Calcula as quantidades ótimas de alimentos para atingir as metas nutricionais."
)
async def optimize_diet_plan(
        diet_input: calculator_schema.PayloadOtimizacaoSchema,
        db: DBSessionDep, token_data: TokenData = Depends(AuthUtils.get_token_dt)
) -> calculator_schema.ResultadoOtimizacaoSchema:
    """
    Otimiza uma dieta com base nas metas e alimentos fornecidos.
    """
    optimizer = OptimizerTool_real_time()

    try:
        # Converter os dados do schema para dicionários
        metas_dict = diet_input.metas.dict()
        alimentos_inteiros_dict = {nome: alimento.dict() for nome, alimento in diet_input.alimentos_inteiros.items()}
        alimentos_porcionados_dict = {nome: alimento.dict() for nome, alimento in
                                      diet_input.alimentos_porcionados.items()}
        limites_inteiros = diet_input.limites_inteiros
        limites_porcionados = diet_input.limites_porcionados

        # Chama a ferramenta de otimização passando os dados no formato esperado
        resultado_otimizacao_raw = optimizer.optimize(
            alimentos_inteiros=alimentos_inteiros_dict,
            alimentos_porcionados=alimentos_porcionados_dict,
            metas=metas_dict,
            limites_inteiros=limites_inteiros,
            limites_porcionados=limites_porcionados
        )

        if not resultado_otimizacao_raw or resultado_otimizacao_raw.get("status") != "Optimal":
            raise HTTPException(
                status_code=400,
                detail=f"Não foi possível otimizar a dieta. Status: {resultado_otimizacao_raw.get('status', 'Desconhecido')}"
            )

        # Criar um campo dieta_otimizada combinando alimentos inteiros e porcionados
        dieta_otimizada = {}
        if resultado_otimizacao_raw.get("alimentos_inteiros"):
            dieta_otimizada.update(resultado_otimizacao_raw["alimentos_inteiros"])
        if resultado_otimizacao_raw.get("alimentos_porcionados"):
            dieta_otimizada.update(resultado_otimizacao_raw["alimentos_porcionados"])

        # Usar os totais nutricionais calculados pelo otimizador para o campo totais_calculados
        totais_calculados = resultado_otimizacao_raw.get("totais_nutricionais", {})

        # Montar o resultado formatado com todos os campos necessários
        resultado_formatado = calculator_schema.ResultadoOtimizacaoSchema(
            status=resultado_otimizacao_raw.get("status", "Desconhecido"),
            alimentos_inteiros=resultado_otimizacao_raw.get("alimentos_inteiros", {}),
            alimentos_porcionados=resultado_otimizacao_raw.get("alimentos_porcionados", {}),
            totais_nutricionais=resultado_otimizacao_raw.get("totais_nutricionais", {}),
            totais_calculados=totais_calculados,  # campo esperado pelo frontend
            dieta_otimizada=dieta_otimizada  # campo esperado pelo frontend
        )
        return resultado_formatado

    except Exception as e:
        print(f"Erro durante a otimização: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Ocorreu um erro interno ao tentar otimizar a dieta: {str(e)}"
        )
