// Composite e Iterator no mesmo domínio: uma árvore de arquivos e pastas.

// ------------------------------------------------------------------ Composite
export abstract class Node {
  readonly name: string;
  parent: Directory | null = null;
  constructor(name: string) { this.name = name; }
  abstract size(): number;
}

export class File extends Node {
  sizeBytes: number;
  constructor(name: string, sizeBytes: number) { super(name); this.sizeBytes = sizeBytes; }
  size(): number { return this.sizeBytes; }
}

export class Directory extends Node {
  readonly children: Node[] = [];

  add(child: Node): this {
    child.parent = this;
    this.children.push(child);
    return this;
  }

  // Recursivo: a pasta soma os filhos sem saber se são arquivos ou pastas.
  size(): number {
    let total = 0;
    for (const c of this.children) total += c.size();
    return total;
  }

  // O protocolo de iteração do JavaScript: for...of funciona direto na pasta.
  [Symbol.iterator](): Iterator<Node> {
    return walkStack(this);
  }
}

export function sizeIterative(root: Node): number {
  let total = 0;
  const stack: Node[] = [root];
  while (stack.length > 0) {
    const n = stack.pop() as Node;
    if (n instanceof Directory) stack.push(...n.children);
    else total += n.size();
  }
  return total;
}

// ------------------------------------------------------------------- Iterator
export function* walkRecursive(node: Node): Generator<Node> {
  yield node;
  if (node instanceof Directory) for (const c of node.children) yield* walkRecursive(c);
}

export function* walkStack(node: Node): Generator<Node> {
  const stack: Node[] = [node];
  while (stack.length > 0) {
    const n = stack.pop() as Node;
    yield n;
    if (n instanceof Directory) for (let i = n.children.length - 1; i >= 0; i--) stack.push(n.children[i] as Node);
  }
}

export function* walkBfs(node: Node): Generator<Node> {
  const todo: Node[] = [node];
  for (let i = 0; i < todo.length; i++) {
    const n = todo[i] as Node;
    yield n;
    if (n instanceof Directory) todo.push(...n.children);
  }
}

export function findFirst(root: Node, predicate: (n: Node) => boolean): Node | undefined {
  for (const n of walkStack(root)) if (predicate(n)) return n; // para no primeiro que casar
  return undefined;
}

// --------------------------------------------------------------------- Builders
export function makeBalanced(depth: number, fanout: number): Node {
  let counter = 0;
  const build = (d: number): Node => {
    counter += 1;
    if (d === 0) return new File(`f${counter}`, (counter % 100) + 1);
    const node = new Directory(`d${counter}`);
    for (let i = 0; i < fanout; i++) node.add(build(d - 1));
    return node;
  };
  return build(depth);
}

export function makeChain(depth: number): Directory {
  const root = new Directory("d0");
  let cur = root;
  for (let i = 1; i <= depth; i++) {
    const next = new Directory(`d${i}`);
    cur.add(new File(`f${i}`, (i % 100) + 1));
    cur.add(next);
    cur = next;
  }
  cur.add(new File("leaf", 1));
  return root;
}
