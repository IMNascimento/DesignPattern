"""Interpreter e Visitor no mesmo domínio: expressões aritméticas.

Interpreter: cada nó da gramática sabe se avaliar (eval).
Visitor    : as operações (avaliar, imprimir, simplificar) saem dos nós e viram visitantes.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import singledispatch
from typing import Any


# ------------------------------------------------------------------ Interpreter
class Expr(ABC):
    @abstractmethod
    def eval(self, env: dict[str, float]) -> float: ...

    @abstractmethod
    def accept(self, visitor: "Visitor") -> Any: ...


@dataclass(frozen=True)
class Num(Expr):
    value: float

    def eval(self, env):
        return self.value

    def accept(self, visitor):
        return visitor.visit_num(self)


@dataclass(frozen=True)
class Var(Expr):
    name: str

    def eval(self, env):
        return env[self.name]

    def accept(self, visitor):
        return visitor.visit_var(self)


@dataclass(frozen=True)
class Neg(Expr):
    operand: Expr

    def eval(self, env):
        return -self.operand.eval(env)

    def accept(self, visitor):
        return visitor.visit_neg(self)


@dataclass(frozen=True)
class Add(Expr):
    left: Expr
    right: Expr

    def eval(self, env):
        return self.left.eval(env) + self.right.eval(env)

    def accept(self, visitor):
        return visitor.visit_add(self)


@dataclass(frozen=True)
class Mul(Expr):
    left: Expr
    right: Expr

    def eval(self, env):
        return self.left.eval(env) * self.right.eval(env)

    def accept(self, visitor):
        return visitor.visit_mul(self)


# O parser transforma o texto na árvore da gramática: expr := term ('+' term)* ; term := factor ('*' factor)*
TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-z_]\w*)|(.))")


def tokenize(src: str) -> list[tuple[str, str]]:
    out = []
    for num, name, op in TOKEN.findall(src):
        if num:
            out.append(("num", num))
        elif name:
            out.append(("name", name))
        elif op.strip():
            out.append(("op", op))
    return out


class Parser:
    def __init__(self, src: str) -> None:
        self.tokens, self.pos = tokenize(src), 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, None)

    def take(self):
        tok = self.peek()
        self.pos += 1
        return tok

    def parse(self) -> Expr:
        node = self.expr()
        if self.pos != len(self.tokens):
            raise SyntaxError(f"sobrou texto: {self.peek()[1]!r}")
        return node

    def expr(self) -> Expr:
        node = self.term()
        while self.peek() == ("op", "+"):
            self.take()
            node = Add(node, self.term())
        return node

    def term(self) -> Expr:
        node = self.factor()
        while self.peek() == ("op", "*"):
            self.take()
            node = Mul(node, self.factor())
        return node

    def factor(self) -> Expr:
        kind, text = self.take()
        if kind == "num":
            return Num(float(text))
        if kind == "name":
            return Var(text)
        if (kind, text) == ("op", "-"):
            return Neg(self.factor())
        if (kind, text) == ("op", "("):
            node = self.expr()
            if self.take() != ("op", ")"):
                raise SyntaxError("faltou ')'")
            return node
        raise SyntaxError(f"token inesperado: {text!r}")


def parse(src: str) -> Expr:
    return Parser(src).parse()


# ---------------------------------------------------------------------- Visitor
class Visitor(ABC):
    @abstractmethod
    def visit_num(self, n: Num): ...
    @abstractmethod
    def visit_var(self, n: Var): ...
    @abstractmethod
    def visit_neg(self, n: Neg): ...
    @abstractmethod
    def visit_add(self, n: Add): ...
    @abstractmethod
    def visit_mul(self, n: Mul): ...


class EvalVisitor(Visitor):
    def __init__(self, env: dict[str, float]) -> None:
        self.env = env

    def visit_num(self, n):
        return n.value

    def visit_var(self, n):
        return self.env[n.name]

    def visit_neg(self, n):
        return -n.operand.accept(self)

    def visit_add(self, n):
        return n.left.accept(self) + n.right.accept(self)

    def visit_mul(self, n):
        return n.left.accept(self) * n.right.accept(self)


class PrintVisitor(Visitor):
    def visit_num(self, n):
        return f"{n.value:g}"

    def visit_var(self, n):
        return n.name

    def visit_neg(self, n):
        return f"-{n.operand.accept(self)}"

    def visit_add(self, n):
        return f"({n.left.accept(self)} + {n.right.accept(self)})"

    def visit_mul(self, n):
        return f"({n.left.accept(self)} * {n.right.accept(self)})"


class SimplifyVisitor(Visitor):
    """Dobra constantes e aplica x*1, x*0 e x+0. Devolve uma árvore nova."""

    def visit_num(self, n):
        return n

    def visit_var(self, n):
        return n

    def visit_neg(self, n):
        o = n.operand.accept(self)
        return Num(-o.value) if isinstance(o, Num) else Neg(o)

    def visit_add(self, n):
        l, r = n.left.accept(self), n.right.accept(self)
        if isinstance(l, Num) and isinstance(r, Num):
            return Num(l.value + r.value)
        if isinstance(l, Num) and l.value == 0:
            return r
        if isinstance(r, Num) and r.value == 0:
            return l
        return Add(l, r)

    def visit_mul(self, n):
        l, r = n.left.accept(self), n.right.accept(self)
        if isinstance(l, Num) and isinstance(r, Num):
            return Num(l.value * r.value)
        if (isinstance(l, Num) and l.value == 0) or (isinstance(r, Num) and r.value == 0):
            return Num(0.0)
        if isinstance(l, Num) and l.value == 1:
            return r
        if isinstance(r, Num) and r.value == 1:
            return l
        return Mul(l, r)


class CountVisitor(Visitor):
    def visit_num(self, n):
        return 1

    def visit_var(self, n):
        return 1

    def visit_neg(self, n):
        return 1 + n.operand.accept(self)

    def visit_add(self, n):
        return 1 + n.left.accept(self) + n.right.accept(self)

    def visit_mul(self, n):
        return 1 + n.left.accept(self) + n.right.accept(self)


# Alternativas em Python: a operação como função, sem accept.
@singledispatch
def eval_dispatch(node, env):
    raise TypeError(type(node))


@eval_dispatch.register
def _(node: Num, env):
    return node.value


@eval_dispatch.register
def _(node: Var, env):
    return env[node.name]


@eval_dispatch.register
def _(node: Neg, env):
    return -eval_dispatch(node.operand, env)


@eval_dispatch.register
def _(node: Add, env):
    return eval_dispatch(node.left, env) + eval_dispatch(node.right, env)


@eval_dispatch.register
def _(node: Mul, env):
    return eval_dispatch(node.left, env) * eval_dispatch(node.right, env)


def eval_match(node, env):
    match node:
        case Num(value):
            return value
        case Var(name):
            return env[name]
        case Neg(o):
            return -eval_match(o, env)
        case Add(l, r):
            return eval_match(l, env) + eval_match(r, env)
        case Mul(l, r):
            return eval_match(l, env) * eval_match(r, env)
    raise TypeError(type(node))


class SourceVisitor(Visitor):
    """Gera código Python da expressão, que o próprio Python compila e executa."""

    def visit_num(self, n):
        return repr(n.value)

    def visit_var(self, n):
        return f"env[{n.name!r}]"

    def visit_neg(self, n):
        return f"(-{n.operand.accept(self)})"

    def visit_add(self, n):
        return f"({n.left.accept(self)} + {n.right.accept(self)})"

    def visit_mul(self, n):
        return f"({n.left.accept(self)} * {n.right.accept(self)})"


def compile_expr(tree: Expr):
    return eval("lambda env: " + tree.accept(SourceVisitor()))


# ---------------------------------------------------------------------- Builders
def random_tree(rng, n_nodes: int, names=("x", "y", "z")) -> Expr:
    """Árvore aleatória com cerca de n_nodes nós, de profundidade moderada."""
    if n_nodes <= 1:
        return Num(float(rng.randint(1, 9))) if rng.random() < 0.5 else Var(rng.choice(names))
    r = rng.random()
    if r < 0.1:
        return Neg(random_tree(rng, n_nodes - 1, names))
    left = rng.randint(1, n_nodes - 2) if n_nodes > 2 else 1
    cls = Add if r < 0.55 else Mul
    return cls(random_tree(rng, left, names), random_tree(rng, n_nodes - 1 - left, names))


def chain_tree(depth: int) -> Expr:
    node: Expr = Num(1.0)
    for _ in range(depth):
        node = Add(node, Num(1.0))
    return node
