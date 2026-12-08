from crewai.tools import BaseTool
from typing import Dict, Union, List, Any, ClassVar
from math import ceil
import pulp
import copy
import json

class OptimizerTool_real_time(BaseTool):
    """Ferramenta de otimização nutricional.

    Sempre devolve uma solução: se a meta não puder ser atingida, devolve a
    combinação que minimiza o desvio absoluto ponderado dos nutrientes.
    - Alimentos porcionáveis são múltiplos de 5 g.
    - Alimentos inteiros podem ser contínuos ou inteiros, definindo-se
      cat="Integer" ou "Continuous" de acordo com a necessidade.
    - Entrada **NÃO** é modificada in-place.
    """

    PESO_NUTRIENTE: ClassVar[float] = 100    
    PESO_BALANCEAMENTO: ClassVar[float] = 1   

    name: str = "Ferramenta de otimização (v2)"
    description: str = (
        "Recebe dicionários de alimentos e limites e devolve a melhor "
        "aproximação possível às metas calóricas e de macro‑nutrientes, "
        "mesmo que não exista solução exata."
    )

    def optimize(
        self,
        alimentos_inteiros: Dict[str, Dict[str, Union[float, int]]],
        alimentos_porcionados: Dict[str, Dict[str, Union[float, int]]],
        metas: Dict[str, float],
        limites_inteiros: Dict[str, List[float]],
        limites_porcionados: Dict[str, List[float]],
        continuo_inteiros: bool = False,
        verbose: bool = False,
    ) -> Dict[str, Any]:
        """Interface externa (chamada pelo agente)."""
        return self._run(
            alimentos_inteiros,
            alimentos_porcionados,
            metas,
            limites_inteiros,
            limites_porcionados,
            continuo_inteiros,
            verbose,
        )

    # ---------------------------------------------------------------------
    def _run(
        self,
        alimentos_inteiros: Dict[str, Dict[str, Union[float, int]]],
        alimentos_porcionados: Dict[str, Dict[str, Union[float, int]]],
        metas: Dict[str, float],
        limites_inteiros: Dict[str, List[float]],
        limites_porcionados: Dict[str, List[float]],
        continuo_inteiros: bool,
        verbose: bool,
    ) -> Dict[str, Any]:
        ints = copy.deepcopy(alimentos_inteiros)
        pors = copy.deepcopy(alimentos_porcionados)

        for alimento, dados in pors.items():
            for chave in ("calorias", "carboidratos", "proteinas", "gorduras"):
                dados[chave] = dados[chave] / 100

        prob = pulp.LpProblem("DietaPersonalizada", pulp.LpMinimize)

        cat_int = "Continuous" if continuo_inteiros else "Integer"

        q_int = {
            a: pulp.LpVariable(
                f"qtd_{a}",
                lowBound=limites_inteiros.get(a, [0, None])[0],
                upBound=limites_inteiros.get(a, [0, None])[1],
                cat=cat_int,
            )
            for a in ints
        }

        y = {}
        q_porc = {}
        for a in pors:
            min_lim, max_lim = limites_porcionados.get(a, [0, None])
            min_y = ceil(min_lim / 5)
            max_y = None if max_lim is None else max_lim // 5
            y[a] = pulp.LpVariable(f"y_{a}", lowBound=min_y, upBound=max_y, cat="Integer")
            q_porc[a] = 5 * y[a]

        def total(nutr):
            return (
                pulp.lpSum(q_int[a] * ints[a][nutr] for a in ints) +
                pulp.lpSum(q_porc[a] * pors[a][nutr] for a in pors)
            )

        tot_cal = total("calorias")
        tot_carb = total("carboidratos")
        tot_prot = total("proteinas")
        tot_gord = total("gorduras")

        desv = {
            "calorias": pulp.LpVariable("desv_cal", lowBound=0),
            "carboidratos": pulp.LpVariable("desv_carb", lowBound=0),
            "proteinas": pulp.LpVariable("desv_prot", lowBound=0),
            "gorduras": pulp.LpVariable("desv_gord", lowBound=0),
        }
        for nutr, tot in zip(desv.keys(), [tot_cal, tot_carb, tot_prot, tot_gord]):
            meta = metas[f"{nutr}_total"]
            prob += tot - meta <= desv[nutr]
            prob += meta - tot <= desv[nutr]

        balance_desv = {
            a: pulp.LpVariable(f"desv_bal_{a}", lowBound=0) for a in q_porc
        }
        if q_porc:
            media_porc = pulp.lpSum(q_porc.values()) / len(q_porc)
            for a, q in q_porc.items():
                prob += q - media_porc <= balance_desv[a]
                prob += media_porc - q <= balance_desv[a]
        else:
            media_porc = 0

        prob += (
            self.PESO_NUTRIENTE * pulp.lpSum(desv.values()) +
            self.PESO_BALANCEAMENTO * pulp.lpSum(balance_desv.values())
        )

        try:
            prob.solve(pulp.PULP_CBC_CMD(msg=verbose))
        except pulp.PulpSolverError as e:
            return {"status": "error", "mensagem": str(e)}

        status_txt = pulp.LpStatus[prob.status]
        resultado = {
            "status": status_txt,
            "alimentos_inteiros": {a: var.value() for a, var in q_int.items()},
            "alimentos_porcionados": {a: y[a].value() * 5 for a in y},
            "desvios": {k: v.value() for k, v in desv.items()},
        }
        resultado["totais_nutricionais"] = {
            "calorias": pulp.value(tot_cal),
            "carboidratos": pulp.value(tot_carb),
            "proteinas": pulp.value(tot_prot),
            "gorduras": pulp.value(tot_gord),
        }
        if verbose:
            resultado["solver_mensagem"] = prob.status
        return resultado
