"""Erros esperados chegam ao Claude com a mensagem, e não como falha genérica."""

import functools

from mcp.server.mcpserver.exceptions import ToolError


def tool(server):
    def decorate(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except ValueError as error:
                raise ToolError(str(error)) from error

        return server.tool()(wrapper)

    return decorate
