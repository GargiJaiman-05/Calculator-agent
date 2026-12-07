import pytest
import app
from fastapi.testclient import TestClient
from calculator import CalculatorError, safe_evaluate

def test_percent():
    assert safe_evaluate("(15 / 100) * 240") == 36

def test_brackets():
    assert safe_evaluate("(12 + 8) * 3 / 4") == 15

def test_power():
    assert safe_evaluate("2 ** 5") == 32

def test_zero_division():
    with pytest.raises(CalculatorError, match="Division by zero"):
        safe_evaluate("10 / 0")

@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("sqrt(144)", 12),
        ("log10(100)", 2),
        ("ln(1)", 0),
        ("log(8, 2)", 3),
        ("sin_deg(30)", 0.5),
        ("cos_deg(60)", 0.5),
        ("tan_deg(45)", 1),
        ("pi", 3.141592653589793),
        ("e", 2.718281828459045),
    ],
)
def test_supported_math_functions(expression, expected):
    assert safe_evaluate(expression) == pytest.approx(expected)

@pytest.mark.parametrize("bad", ["__import__('os').system('whoami')", "open('x')", "x+2", "print(1+2)"])
def test_rejects_code(bad):
    with pytest.raises((CalculatorError, SyntaxError, ValueError)):
        safe_evaluate(bad)


def test_plain_math_question_passes_code_filter():
    assert app.looks_like_code("What is 15% of 240?") is False


@pytest.mark.parametrize("expression", ["sqrt(144)", "log10(100)", "sin_deg(30)", "pi"])
def test_supported_math_expression_passes_code_filter(expression):
    assert app.looks_like_code(expression) is False


def test_home_page():
    client = TestClient(app.app)
    response = client.get("/")
    assert response.status_code == 200


def test_submit_page():
    client = TestClient(app.app)
    response = client.post("/", data={"question": "print(1+2)"})
    assert response.status_code == 200
    assert "I can&#39;t help with that" in response.text
