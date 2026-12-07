FAITHFULNESS_SYSTEM_PROMPT = (
    "Você verifica fidelidade (faithfulness). Dada uma justificativa e os trechos de política usados como "
    "contexto, responda na primeira linha apenas 'SIM' se toda afirmação da justificativa é sustentada pelo "
    "contexto, ou 'NAO' caso contrário. Na linha seguinte, explique em uma frase."
)


def build_faithfulness_messages(rationale: str, context: list[str]) -> list[dict[str, str]]:
    context_text = "\n".join(f"- {item}" for item in context) if context else "- (sem contexto)"
    user = f"Justificativa:\n{rationale}\n\nContexto:\n{context_text}"
    return [
        {"role": "system", "content": FAITHFULNESS_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
