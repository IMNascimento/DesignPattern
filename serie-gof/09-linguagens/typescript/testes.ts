import assert from "node:assert/strict";
import {
  Add, CountVisitor, EvalVisitor, Mul, Num, PrintVisitor, SimplifyVisitor, Var, evalTree, parse, type Env, type Expr, type Tree,
} from "./expressoes.ts";

const ENV: Env = { x: 3, y: -2, z: 0.5 };

// Parser: precedência e parênteses
assert.equal(parse("2 + 3 * 4").eval({}), 14);
assert.equal(parse("(2 + 3) * 4").eval({}), 20);
assert.equal(parse("-x * 2 + y").eval(ENV), -8);
for (const bad of ["2 +", "(1 + 2", "1 2", "* 3"]) assert.throws(() => parse(bad), SyntaxError);

// Interpreter e Visitor concordam; imprimir e analisar de novo preserva o valor
let seed = 5;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const randomExpr = (n: number): Expr => {
  if (n <= 1) return rnd() < 0.5 ? new Num(Math.floor(rnd() * 9) + 1) : new Var(["x", "y", "z"][Math.floor(rnd() * 3)] as string);
  const left = n > 2 ? 1 + Math.floor(rnd() * (n - 2)) : 1;
  const cls = rnd() < 0.5 ? Add : Mul;
  return new cls(randomExpr(left), randomExpr(n - 1 - left));
};
for (let i = 0; i < 200; i++) {
  const t = randomExpr(1 + Math.floor(rnd() * 40));
  const expected = t.eval(ENV);
  assert.equal(t.accept(new EvalVisitor(ENV)), expected);
  assert.equal(parse(t.accept(new PrintVisitor())).eval(ENV), expected);
  const simple = t.accept(new SimplifyVisitor());
  assert.equal(simple.eval(ENV), expected);
  assert.ok(simple.accept(new CountVisitor()) <= t.accept(new CountVisitor()));
}
const s = parse("x * 1 + 0 * y + 2 * 3").accept(new SimplifyVisitor());
assert.equal(s.accept(new PrintVisitor()), "(x + 6)");

// União discriminada: o mesmo cálculo, sem accept
const tree: Tree = { kind: "add", left: { kind: "num", value: 2 }, right: { kind: "mul", left: { kind: "var", name: "x" }, right: { kind: "num", value: 4 } } };
assert.equal(evalTree(tree, ENV), 14);
console.log("ok: todos os testes de TypeScript passaram");
