from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Union

class MacronutrientesSchema(BaseModel):
    carboidratos: float
    proteinas: float
    gorduras: float

class PlanoAlimentarSchema(BaseModel):
    calorias: float
    macronutrientes: MacronutrientesSchema
    estrutura_base: str
    alimentos_inteiros: str = ""
    alimentos_fracionaveis: str = ""

class DietRequest(BaseModel):
    plano: str
    metas: List[float]
    alimentos_inteiros: str
    alimentos_fracionaveis: str

class AlimentoSchema(BaseModel):
    nome: str
    cal: float
    carb: float
    prot: float
    gord: float
    tipo: str
    quantidade: Optional[float] = None

# Schema para os limites
class LimitesSchema(BaseModel):
    limites: Dict[str, List[int]]

# Schema para alimentos classificados
class AlimentosClassificadosSchema(BaseModel):
    inteiros: Dict[str, AlimentoSchema] = Field(default_factory=dict)
    fracionaveis: Dict[str, AlimentoSchema]

# Schema para a estrutura de alimentos
class DadosAlimentosSchema(BaseModel):
    alimentos_classificados: AlimentosClassificadosSchema
    limites: LimitesSchema

class AlimentoOtimizacaoSchema(BaseModel):
    nome: str
    calorias: float
    proteinas: float
    carboidratos: float
    gorduras: float
    min_qty: float
    max_qty: float

# Schema para as metas da dieta
class MetasOtimizacaoSchema(BaseModel):
    calorias_total: float
    carboidratos_total: float
    proteinas_total: float
    gorduras_total: float

# Schema principal para a entrada da otimização
class OtimizacaoDietaSchema(BaseModel):
    metas: MetasOtimizacaoSchema
    alimentos: List[AlimentoOtimizacaoSchema]

class PayloadOtimizacaoSchema(BaseModel):
    metas: MetasOtimizacaoSchema
    alimentos_inteiros: Dict[str, AlimentoOtimizacaoSchema] = Field(default_factory=dict)
    alimentos_porcionados: Dict[str, AlimentoOtimizacaoSchema]
    limites_inteiros: Dict[str, List[int]] = Field(default_factory=dict)
    limites_porcionados: Dict[str, List[int]]

class ResultadoOtimizacaoSchema(BaseModel):
    status: str
    alimentos_inteiros: Dict[str, float]
    alimentos_porcionados: Dict[str, float]
    totais_nutricionais: Dict[str, float]
    totais_calculados: Dict[str, float]
    dieta_otimizada: Dict[str, float]

    class Config:
        orm_mode = True