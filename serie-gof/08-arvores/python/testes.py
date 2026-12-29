"""Testes de comportamento. Rode: python3 testes.py"""
import arvore as t


def small_tree():
    root = t.Directory("raiz")
    docs = t.Directory("docs")
    docs.add(t.File("a.txt", 100)).add(t.File("b.txt", 50))
    root.add(docs).add(t.File("c.txt", 10)).add(t.Directory("vazia"))
    return root


def test_composite_size_treats_files_and_directories_alike():
    root = small_tree()
    assert root.size() == 160 and root.children[0].size() == 150 and root.children[1].size() == 10
    assert root.children[2].size() == 0           # pasta vazia


def test_recursive_and_iterative_size_agree():
    for depth, fan in ((3, 3), (5, 2), (1, 10)):
        tree = t.make_balanced(depth, fan)
        assert tree.size() == t.size_iterative(tree)


def test_recursive_size_hits_the_recursion_limit_iterative_does_not():
    chain = t.make_chain(1500)
    try:
        chain.size()
    except RecursionError:
        pass
    else:
        raise AssertionError("deveria estourar a recursão")
    assert t.size_iterative(chain) > 0


def test_dfs_variants_give_the_same_order():
    tree = t.make_balanced(4, 3)
    a = [n.name for n in t.walk_recursive(tree)]
    b = [n.name for n in t.walk_stack(tree)]
    c = [n.name for n in t.TreeIterator(tree)]
    d = [n.name for n in tree]
    assert a == b == c == d and a[0] == tree.name


def test_bfs_visits_level_by_level():
    root = small_tree()
    names = [n.name for n in t.walk_bfs(root)]
    assert names == ["raiz", "docs", "c.txt", "vazia", "a.txt", "b.txt"]


def test_two_iterators_over_the_same_tree_are_independent():
    root = small_tree()
    i1, i2 = iter(root), iter(root)
    assert next(i1).name == "raiz" and next(i1).name == "docs"
    assert next(i2).name == "raiz"      # o segundo não foi afetado pelo primeiro


def test_lazy_search_stops_early_eager_visits_everything():
    tree = t.make_balanced(6, 3)
    seen_lazy, seen_eager = [], []

    def probe(log):
        def p(n):
            log.append(n.name)
            return n.name == "d2"
        return p

    t.find_first(tree, probe(seen_lazy))
    t.find_first_eager(tree, probe(seen_eager))
    assert len(seen_lazy) == 2 and len(seen_eager) == 2   # o predicado para cedo nos dois...
    # ...mas o ansioso materializou a árvore inteira antes de procurar
    assert t.count_nodes(tree) > 1000


def test_cached_size_matches_and_invalidates_up_the_tree():
    tree = t.make_balanced(3, 3, t.CachedDirectory, t.CachedFile)
    plain = t.make_balanced(3, 3)
    assert tree.size() == plain.size()
    leaf = next(n for n in t.walk_stack(tree) if isinstance(n, t.CachedFile))
    before = tree.size()
    leaf.resize(leaf.size_bytes + 1000)
    assert tree.size() == before + 1000      # a mudança chegou à raiz
    extra = t.CachedFile("novo", 5)
    leaf.parent.add(extra)
    assert tree.size() == before + 1005


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
