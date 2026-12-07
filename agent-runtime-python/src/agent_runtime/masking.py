def mask_identifier(value: str, visible: int = 3) -> str:
    """Mascara identificadores sensíveis na borda, antes do envio ao LLM."""
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]
