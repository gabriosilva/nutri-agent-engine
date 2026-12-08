from crewai.tools import BaseTool
import pandas as pd
from rapidfuzz import fuzz
import os
import json
from typing import Dict, List

# Supondo que a localização do CSV está correta
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "..", "docs", "Alimentos_Normalizados_em_Min_sculas.csv")

class FindAllFoodsTool(BaseTool):
    name: str = "buscar_todos_alimentos_em_lote"
    description: str = (
        "Recebe uma LISTA de nomes de alimentos e busca as informações nutricionais para CADA UM deles. "
        "Retorna um objeto JSON com duas chaves: 'alimentos_encontrados' e 'alimentos_nao_encontrados'."
    )

    def _find_best_match(self, consulta: str, df: pd.DataFrame, limiar_fuzzy: int = 70) -> dict | None:
        """Lógica interna para encontrar a melhor correspondência para um único alimento."""
        alimentos_orig = df['alimento'].astype(str).tolist()
        alimentos_norm = [a.lower() for a in alimentos_orig]
        consulta_norm = consulta.lower().strip()
        tokens_consulta = consulta_norm.split()

        best_candidate = None
        max_score = -1

        for idx, norm in enumerate(alimentos_norm):
            fuzzy_score = fuzz.token_set_ratio(consulta_norm, norm)
            tokens_match = [t for t in tokens_consulta if t in norm]

            if not tokens_match and fuzzy_score < limiar_fuzzy:
                continue

            pct_tokens = len(tokens_match) / len(tokens_consulta) if tokens_consulta else 0
            bonus_seq = 0
            if len(tokens_consulta) >= 2:
                for i in range(len(tokens_consulta) - 1):
                    if ' '.join(tokens_consulta[i:i + 2]) in norm:
                        bonus_seq += 10

            score = pct_tokens * 100 + bonus_seq + (fuzzy_score * 0.2)
            
            if score > max_score:
                max_score = score
                # Pega a linha do dataframe original pelo índice
                best_candidate = df.iloc[idx].to_dict()

        if best_candidate and max_score >= limiar_fuzzy: # Um limiar mínimo para considerar "encontrado"
             # Adicionamos o nome da consulta original para referência
            best_candidate['consulta_original'] = consulta
            return best_candidate
        return None

    def _run(self, consultas: List[str]) -> str:
        """
        Argumentos:
            consultas (List[str]): Uma lista de nomes de alimentos a serem buscados.
                                   Exemplo: ["arroz", "peito de frango", "batata doce"]
        """
        try:
            df = pd.read_csv(CSV_PATH)
        except FileNotFoundError:
            return json.dumps({"erro": f"Arquivo CSV não encontrado em {CSV_PATH}"})

        alimentos_encontrados = []
        alimentos_nao_encontrados = []

        for consulta in consultas:
            if not isinstance(consulta, str) or not consulta.strip():
                continue

            melhor_achado = self._find_best_match(consulta, df)
            
            if melhor_achado:
                alimentos_encontrados.append(melhor_achado)
            else:
                alimentos_nao_encontrados.append(consulta)

        resultado = {
            "alimentos_encontrados": alimentos_encontrados,
            "alimentos_nao_encontrados": alimentos_nao_encontrados
        }

        return json.dumps(resultado, ensure_ascii=False, indent=2)