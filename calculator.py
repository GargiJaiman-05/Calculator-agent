
import ast
import operator
import math
from langchain_core.tools import tool


class CalculatorError(ValueError):
    pass


BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow
}

UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg
}

MATH_FUNCTIONS = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "ln": math.log
}


def safe_evaluate(expression: str):

    if not isinstance(expression, str) or not expression.strip():
        raise CalculatorError("Please provide an arithmetic expression.")

    if len(expression) > 160:
        raise CalculatorError("Expression is too long.")

    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise CalculatorError("Invalid arithmetic expression.") from exc

    def visit(node):

        if isinstance(node, ast.Expression):
            return visit(node.body)

        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:

            left = visit(node.left)
            right = visit(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise CalculatorError("Exponent is too large.")

            result = BINARY[type(node.op)](left, right)

            if not math.isfinite(result) or abs(result) > 10**100:
                raise CalculatorError("Result is too large.")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            return UNARY[type(node.op)](visit(node.operand))

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):

            function_name = node.func.id

            if function_name not in MATH_FUNCTIONS:
                raise CalculatorError("Unsupported mathematical function.")

            if node.keywords:
                raise CalculatorError("Keyword arguments are not supported.")

            arguments = [visit(argument) for argument in node.args]

            # Logarithm with a specified base
            if function_name == "log" and len(arguments) == 2:
                result = math.log(arguments[0], arguments[1])

            # All other supported functions accept one argument
            elif len(arguments) == 1:
                result = MATH_FUNCTIONS[function_name](arguments[0])

            elif function_name == "log":
                raise CalculatorError(
                    "log expects one argument or two arguments (number, base)."
                )

            else:
                raise CalculatorError(
                    f"{function_name} expects exactly one argument."
                )

            if not math.isfinite(result):
                raise CalculatorError("Result is not finite.")

            return result

        raise CalculatorError("Unsupported expression.")

    try:
        return visit(tree)

    except CalculatorError:
        raise

    except ZeroDivisionError as exc:
        raise CalculatorError("Division by zero is not allowed.") from exc

    except OverflowError as exc:
        raise CalculatorError("Result is too large.") from exc

    except (ValueError, TypeError) as exc:
        raise CalculatorError(
            "Invalid value for the requested function."
        ) from exc


@tool
def calculate_expression(expression: str) -> str:
    """Safely calculate an arithmetic expression with supported math functions."""
    return str(safe_evaluate(expression))
