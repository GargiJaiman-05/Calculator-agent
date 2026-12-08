import ast
import os, re, threading, webbrowser
from pathlib import Path
from instructions import INSTRUCTIONS
from dotenv import load_dotenv
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
import uvicorn
from calculator import calculate_expression, CalculatorError

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE / "templates"))
app = FastAPI(title="Calculator Agent")
SUPPORTED_MATH_FUNCTIONS = {
    "sqrt", "log", "log10", "ln"
}

class MathInterpretation(BaseModel):
    is_math: bool = Field(description="True only for basic arithmetic")
    expression: str = Field(default="", description="Arithmetic expression only; empty if not math")
    message: str = Field(default="", description="Short out-of-scope or clarification message")

def looks_like_code(text: str) -> bool:
    patterns = [
        r"__", r"\b(import|from|def|class|lambda|eval|exec|open|print|while|for|return)\b",
        r"[;{}[\]`]", r"\b[A-Za-z_]\w*\s*=", r"""['"]"""
    ]
    if any(re.search(p, text, re.I) for p in patterns):
        return True

    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        return False

    called_names = [
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    return any(name not in SUPPORTED_MATH_FUNCTIONS for name in called_names)

def get_interpreter():
    load_dotenv(BASE / ".env")
    key, model = os.getenv("OPENAI_API_KEY"), os.getenv("MODEL_NAME")
    base_url = os.getenv("OPENAI_BASE_URL") or None
    if not key or not model:
        raise RuntimeError("Set OPENAI_API_KEY and MODEL_NAME in your .env file.")
    llm = ChatOpenAI(model=model, api_key=key, base_url=base_url,
    temperature=0, timeout=20, max_retries=1)
    return llm.with_structured_output(MathInterpretation)

def is_calculation_restricted(text: str) -> bool:
    patterns = [
        r"\bdon't\s+calculate\b",
        r"\bdo\s+not\s+calculate\b",
        r"\bdont\s+calculate\b",
        r"\bdon't\s+solve\b",
        r"\bdo\s+not\s+solve\b",
        r"\bdont\s+solve\b",
        r"\bwithout\s+calculating\b",
        r"\bwithout\s+solving\b"
    ]

    return any(re.search(pattern, text, re.I) for pattern in patterns)

def answer_question(question: str) -> str:
    question = question.strip()

    if not question:
        return "Please enter a math question."

    # Step 1: Reject code-like inputs
    if looks_like_code(question):
        return "I can't help with that. Please enter a basic math question, not code."

    # Step 2: Check whether the user has restricted calculation
    if is_calculation_restricted(question):
        return "Calculation was restricted because you requested not to calculate or solve it."

    try:
        parsed = get_interpreter().invoke([
            ("system", INSTRUCTIONS +
            """
            Translate the user's mathematical question into a valid mathematical expression.
            Do not calculate the result yourself.

            Support all mathematical operations and functions defined in INSTRUCTIONS, including:
            - Addition, subtraction, multiplication and division.
            - Powers and exponentiation.
            - Percentages.
            - Parentheses.
            - Square roots using sqrt().
            - Base-10 logarithms using log10().
            - Natural logarithms using ln().
            - Logarithms with specified bases using log(number, base).

            For X percent of Y, return (X / 100) * Y.

            IMPORTANT:
            1. Accept both direct mathematical expressions and natural-language math questions.
            2. Use only supported mathematical operations and functions.
            3. Return only the mathematical expression in the expression field.
            4. Never calculate the result yourself.
            5. Do not invent missing numbers or operations.
            6. Set is_math=false for algebra, calculus, graphing, programming, unsupported mathematics, or unrelated requests.
            7. For division by zero, return the expression so the calculator can handle the error.
            8. For unclear mathematical questions, ask the user to clarify.
            """),
            ("human", question)
        ])

    except Exception as exc:
        return f"Sorry, the language model is unavailable or returned an error: {exc}"

    if not parsed.is_math:
        return parsed.message.strip() or "I can help with calculations. Please enter a math question or expression."

    expression = parsed.expression.strip()

    if not expression:
        return "I couldn't identify a valid arithmetic expression. Please rephrase."

    try:
        value = calculate_expression.invoke({"expression": expression})
        return f"{expression} = {value}"

    except CalculatorError as exc:
        return f"Calculation error: {exc}"

    except Exception:
        return "I couldn't safely evaluate that expression."


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"question": "", "answer": None},
    )

@app.post("/", response_class=HTMLResponse)
async def submit(request: Request, question: str = Form(default="")):
    answer = answer_question(question)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"question": question, "answer": answer},
    )

def open_browser():
    webbrowser.open("http://127.0.0.1:8004")

if __name__ == "__main__":
    threading.Timer(1.2, open_browser).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8004, reload=False)
