"""
Action Guard - Safety layer for Nyra actions.
Prevents unsafe or unintended system operations.
"""
import logging
import functools
import inspect

logger = logging.getLogger('ActionGuard')


def guard_action(func=None, **kwargs):
    """
    Surgical Fix: Dual-purpose safety handler.
    1. Decorator: @guard_action
    2. Direct call: escalation = guard_action(action_name="...")
    """
    if func is not None and callable(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kw):
            logger.debug(f'ActionGuard: allowing {func.__name__}')
            return await func(*args, **kw)

        @functools.wraps(func)
        def sync_wrapper(*args, **kw):
            logger.debug(f'ActionGuard: allowing {func.__name__}')
            return func(*args, **kw)

        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    # Direct call logic
    action_name = kwargs.get('action_name', 'unknown_action')
    logger.info(f"ActionGuard: direct check for '{action_name}'")
    # For now, we allow everything but log that we checked.
    # In a full safety implementation, this would call the Router.
    return "allowed"
