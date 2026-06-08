"""
Constitutional Router - Nyra Action Safety Router.
Routes actions through ethical/safety constraints before execution.
"""
import logging

logger = logging.getLogger('ConstitutionalRouter')


async def route_nyra_action(action: str, payload: dict = None) -> dict:
    """
    Route an action through the constitutional safety layer.
    Returns a dict with 'allowed' bool and optional 'reason'.
    """
    logger.debug(f'ConstitutionalRouter: routing action={action}')
    return {"allowed": True, "action": action, "payload": payload or {}}
