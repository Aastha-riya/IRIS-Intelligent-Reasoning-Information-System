"""
tools/calculator.py

Evaluates arithmetic expressions from natural language queries.

Only queries that really are arithmetic are handled
("calculate 6 * 7", "15% of 2400", "(3 + 4) ** 2"). Anything else — such as
a question containing a hyphen or slash ("state-of-the-art", "TCP/IP") — is
left for the LLM. Evaluation uses a restricted AST walker, never eval(), so
user text can't execute code.
"""

import ast
import operator
import re

from tools.base_tool import BaseTool
from utils.logger import logger

_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

_LEAD_IN   = re.compile(r"^(?:please\s+)?(?:calculate|compute|evaluate|what\s+is|what's|solve)\s*:?\s*")
_PERCENT   = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)")
_ARITHMETIC = re.compile(r"[\d\s+\-*/().%]+")
_MAX_EXPONENT = 100

_NUM = r"(-?\d[\d,]*(?:\.\d+)?)"
_WORDED = re.compile(
    r"(?:(?:please\s+)?(?:what\s+is|what's|find|calculate|compute)\s+)?(?:the\s+)?"
    r"(sum|product|difference)\s+(?:of|between)\s+" + _NUM + r"\s+and\s+" + _NUM + r"\s*[?.]?"
)
_WORD_OPS = {"sum": "+", "product": "*", "difference": "-"}


def _eval_node(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
            and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval_node(node.left), _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError("exponent too large")
        return _BIN_OPS[type(node.op)](left, right)
    raise ValueError("unsupported expression")


class Calculator(BaseTool):
    """Solves arithmetic expressions provided in the user query."""

    name: str = "calculator"
    description: str = "Evaluate mathematical expressions."

    KEYWORDS: tuple = ("calculate", "+", "-", "*", "/")

    @staticmethod
    def _extract_expression(query: str) -> str | None:
        """Return a clean arithmetic expression, or None if the query isn't one."""
        worded = _WORDED.fullmatch(query.lower().strip())
        if worded:
            op, a, b = worded.groups()
            a, b = a.replace(",", ""), b.replace(",", "")
            if op == "difference" and float(a) < float(b):
                a, b = b, a   # "difference between" is never negative
            return f"{a} {_WORD_OPS[op]} {b}"

        text = _LEAD_IN.sub("", query.lower().strip()).strip().rstrip("?=. ")
        text = text.replace(",", "").replace("^", "**").replace("×", "*").replace("÷", "/")

        percent = _PERCENT.fullmatch(text)
        if percent:
            return f"({percent.group(1)} / 100) * {percent.group(2)}"

        probe = text.replace("**", "*")
        if text and re.search(r"\d", text) and _ARITHMETIC.fullmatch(probe):
            return text
        return None

    def can_handle(self, query: str) -> bool:
        """Return True only if the query is an arithmetic expression."""
        return self._extract_expression(query) is not None

    def execute(self, query: str) -> str:
        """
        Evaluate the arithmetic expression in the query.
        Returns the result as a string, or an error message on failure.
        """
        expression = self._extract_expression(query)
        if expression is None:
            return "Invalid expression."
        logger.info(f"Calculator expression: {expression}")

        try:
            result = _eval_node(ast.parse(expression, mode="eval"))
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            logger.info(f"Calculator result: {result}")
            return str(result)

        except ZeroDivisionError:
            logger.error("Calculator failed — division by zero.")
            return "Error: Division by zero."

        except Exception as e:
            logger.warning(f"Calculator could not evaluate '{expression}': {e}")
            return "Invalid expression."
