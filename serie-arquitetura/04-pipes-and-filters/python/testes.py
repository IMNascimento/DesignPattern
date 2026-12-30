import tracemalloc
import pipeline as p

N = 5000
ref = p.run_fused(p.gen_lines(N))
assert p.run_generators(p.gen_lines(N)) == p.run_lists(p.gen_lines(N)) == ref
assert len(ref) == 50 and sum(ref.values()) > 0

# registro inválido: derruba o pipeline inteiro, ou vai para a fila de rejeitados
try:
    p.run_generators(p.gen_lines(100, bad_every=10)); raise SystemExit("deveria falhar")
except ValueError:
    pass
dead = []
out = p.run_generators(p.gen_lines(100, bad_every=10), dead)
assert len(dead) == 10 and sum(out.values()) == sum(p.run_fused(p.gen_lines(100, bad_every=10), []).values())

# preguiça: pegar só os 5 primeiros lê só 5 linhas da fonte
read = []
def src():
    for ln in p.gen_lines(10**6):
        read.append(1)
        yield ln
import itertools
first = list(itertools.islice(p.enrich(p.validate(p.parse(src()))), 5))
assert len(first) == 5 and len(read) == 5

# memória: o pipeline de geradores guarda uma linha por vez; o de listas guarda tudo
def peak(fn):
    tracemalloc.start()
    fn(p.gen_lines(50_000))
    cur, pk = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return pk
assert peak(p.run_lists) > 20 * peak(p.run_generators)

# cadeias de identidade preservam os dados
assert list(p.chain_generators(range(10), 5)) == list(p.chain_map(range(10), 5)) == list(range(10))
print("OK")
