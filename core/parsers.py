# core/parsers.py
"""
Request-body parsers shared by every API view.

DRF's JSONParser only turns ValueError into a 400. A body that is nested deeper than the interpreter's recursion limit
(an array of 9,999 `[` is 20 KB) makes json.loads raise RecursionError, which is not a ValueError, so every endpoint
that reads request.data answered 500. SafeJSONParser makes that a 400 like any other malformed body.
"""
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser


class SafeJSONParser(JSONParser):
    """JSONParser that answers a too deeply nested body with a plain 400 (never echoing the body)."""

    def parse(self, stream, media_type=None, parser_context=None):
        try:
            return super().parse(stream, media_type, parser_context)
        except RecursionError:
            raise ParseError('The request body is nested too deeply.') from None
