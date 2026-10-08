from ongfinder import config


def describe_ambito(ambito: str) -> str:
    """TODO: llamar a una API de IA para obtener información sobre un ámbito."""
    if not config.ANTHROPIC_API_KEY:
        return "Configura ANTHROPIC_API_KEY en .env para activar la información por IA."
    raise NotImplementedError("Pendiente de implementar")
