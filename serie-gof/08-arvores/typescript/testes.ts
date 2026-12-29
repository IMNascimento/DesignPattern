import assert from "node:assert/strict";
import {
  Directory, File, findFirst, makeBalanced, makeChain, sizeIterative, walkBfs, walkRecursive, walkStack,
} from "./arvore.ts";

// Composite: arquivo e pasta respondem à mesma pergunta
const root = new Directory("raiz");
const docs = new Directory("docs");
docs.add(new File("a.txt", 100)).add(new File("b.txt", 50));
root.add(docs).add(new File("c.txt", 10)).add(new Directory("vazia"));
assert.equal(root.size(), 160);
assert.equal(docs.size(), 150);
assert.equal((root.children[2] as Directory).size(), 0);

// Recursivo e iterativo concordam
for (const [d, f] of [[3, 3], [5, 2], [1, 10]] as const) {
  const t = makeBalanced(d, f);
  assert.equal(t.size(), sizeIterative(t));
}

// Árvore funda: a recursão estoura a pilha, a pilha explícita não
const chain = makeChain(20_000);
assert.throws(() => chain.size(), RangeError);
assert.ok(sizeIterative(chain) > 0);

// Iteradores: mesma ordem em profundidade, e largura por níveis
const tree = makeBalanced(4, 3);
const names = (it: Iterable<{ name: string }>) => [...it].map((n) => n.name);
assert.deepEqual(names(walkRecursive(tree)), names(walkStack(tree)));
assert.deepEqual(names(tree as Directory), names(walkStack(tree))); // for...of na própria pasta
assert.deepEqual(names(walkBfs(root)), ["raiz", "docs", "c.txt", "vazia", "a.txt", "b.txt"]);

// Dois iteradores sobre a mesma árvore são independentes
const i1 = walkStack(root);
const i2 = walkStack(root);
assert.equal(i1.next().value?.name, "raiz");
assert.equal(i1.next().value?.name, "docs");
assert.equal(i2.next().value?.name, "raiz");

// Busca preguiçosa
assert.equal(findFirst(tree, (n) => n.name === "d2")?.name, "d2");
assert.equal(findFirst(tree, () => false), undefined);
console.log("ok: todos os testes de TypeScript passaram");
