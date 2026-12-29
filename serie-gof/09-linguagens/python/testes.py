"""Testes de comportamento. Rode: python3 testes.py"""
import random

import expressoes as e

ENV = {"x": 3.0, "y": -2.0, "z": 0.5}


def test_parser_respects_precedence_and_parentheses():
    assert e.parse("2 + 3 * 4").eval({}) == 14
    assert e.parse("(2 + 3) * 4").eval({}) == 20
    assert e.parse("-x * 2 + y").eval(ENV) == -8
    assert e.parse("2 * (x + 3)").eval(ENV) == 12


def test_parser_reports_errors():
    for bad in ("2 +", "(1 + 2", "1 2", "* 3"):
        try:
            e.parse(bad)
        except SyntaxError:
            continue
        raise AssertionError(bad)


def test_every_evaluation_strategy_agrees_on_random_trees():
    rng = random.Random(5)
    for _ in range(200):
        tree = e.random_tree(rng, rng.randint(1, 40))
        expected = tree.eval(ENV)
        assert tree.accept(e.EvalVisitor(ENV)) == expected
        assert e.eval_dispatch(tree, ENV) == expected
        assert e.eval_match(tree, ENV) == expected
        assert e.compile_expr(tree)(ENV) == expected


def test_print_then_parse_round_trips():
    rng = random.Random(9)
    for _ in range(100):
        tree = e.random_tree(rng, rng.randint(1, 30))
        text = tree.accept(e.PrintVisitor())
        assert e.parse(text).eval(ENV) == tree.eval(ENV)


def test_simplify_keeps_the_value_and_shrinks_the_tree():
    rng = random.Random(2)
    smaller = 0
    for _ in range(200):
        tree = e.random_tree(rng, rng.randint(2, 40))
        simple = tree.accept(e.SimplifyVisitor())
        assert simple.eval(ENV) == tree.eval(ENV)
        smaller += tree.accept(e.CountVisitor()) > simple.accept(e.CountVisitor())
    assert smaller > 0
    assert e.parse("x * 1 + 0 * y + 2 * 3").accept(e.SimplifyVisitor()) == e.Add(e.Var("x"), e.Num(6.0))


def test_all_recursive_walkers_hit_the_recursion_limit_on_deep_trees():
    deep = e.chain_tree(1500)
    for fn in (lambda: deep.eval({}), lambda: deep.accept(e.EvalVisitor({})), lambda: e.eval_dispatch(deep, {}),
               lambda: e.eval_match(deep, {})):
        try:
            fn()
        except RecursionError:
            continue
        raise AssertionError("deveria estourar")


def test_adding_a_node_forces_every_visitor_to_change():
    class Sub(e.Expr):
        def __init__(self, l, r):
            self.l, self.r = l, r

        def eval(self, env):
            return self.l.eval(env) - self.r.eval(env)

        def accept(self, v):
            return v.visit_sub(self)   # nenhum Visitor existente tem visit_sub

    # o Interpreter ganha o nó novo sem mexer nos outros...
    assert Sub(e.Num(5.0), e.Num(2.0)).eval({}) == 3.0
    # ...mas todo Visitor precisa aprender o nó novo
    try:
        Sub(e.Num(5.0), e.Num(2.0)).accept(e.EvalVisitor({}))
    except AttributeError:
        pass
    else:
        raise AssertionError


def test_compiling_to_python_source_fails_earlier_than_walking_the_tree():
    tree = e.chain_tree(250)
    assert tree.eval({}) == 251.0                     # o percurso recursivo ainda resolve
    try:
        e.compile_expr(tree)
    except SyntaxError as err:
        assert "nested parentheses" in str(err)       # o compilador do Python recusa 200+ parênteses aninhados
    else:
        raise AssertionError("deveria recusar")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
