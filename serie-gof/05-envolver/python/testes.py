"""Testes de comportamento. Rode: python3 testes.py"""
import usuarios as u


def test_decorators_keep_the_interface_and_the_result():
    plain = u.SlowRepo(10)
    stacked = u.LoggingRepo(u.CachingRepo(u.RetryRepo(u.SlowRepo(10))), [])
    assert plain.get(7) == stacked.get(7)


def test_cache_decorator_avoids_second_call():
    real = u.SlowRepo(10)
    repo = u.CachingRepo(real)
    repo.get(1); repo.get(1); repo.get(2)
    assert real.calls == 2


def test_retry_decorator_recovers_from_transient_failure():
    flaky = u.FlakyRepo(fail_times=2)
    assert u.RetryRepo(flaky, attempts=3).get(5)["id"] == 5 and flaky.calls == 3
    flaky2 = u.FlakyRepo(fail_times=5)
    try:
        u.RetryRepo(flaky2, attempts=3).get(5)
    except ConnectionError:
        assert flaky2.calls == 3
    else:
        raise AssertionError("deveria desistir")


def test_order_of_decorators_changes_what_is_logged():
    log1, log2 = [], []
    outer_log = u.LoggingRepo(u.CachingRepo(u.SlowRepo(10)), log1)    # log por fora do cache
    inner_log = u.CachingRepo(u.LoggingRepo(u.SlowRepo(10), log2))    # log por dentro do cache
    for repo in (outer_log, inner_log):
        repo.get(1); repo.get(1); repo.get(1)
    assert len(log1) == 3 and len(log2) == 1   # por fora vê todas; por dentro vê só as faltas


def test_wraps_keeps_metadata_and_missing_wraps_loses_it():
    def lookup(x):
        """consulta"""
        return x
    assert u.cached(lookup).__name__ == "lookup" and u.cached(lookup).__doc__ == "consulta"
    assert u.cached_without_wraps(lookup).__name__ == "wrapper" and u.cached_without_wraps(lookup).__doc__ is None


def test_lazy_proxy_builds_once_on_first_use():
    u.BigIndex.built = 0
    p = u.LazyProxy(lambda: u.BigIndex(1000))
    assert u.BigIndex.built == 0
    assert p.lookup(10) == 20 and p.lookup(11) == 22
    assert u.BigIndex.built == 1


def test_proxy_breaks_isinstance_unless_class_is_forwarded():
    plain = u.LazyProxy(lambda: u.BigIndex(10))
    smart = u.LazyProxyWithClass(lambda: u.BigIndex(10))
    assert isinstance(plain, u.BigIndex) is False
    assert isinstance(smart, u.BigIndex) is True


def test_protection_proxy():
    real = u.SlowRepo(10)
    assert u.ProtectedRepo(real, "admin").get(1)["id"] == 1
    try:
        u.ProtectedRepo(real, "guest").get(1)
    except PermissionError:
        assert real.calls == 1   # o objeto real nem foi chamado
    else:
        raise AssertionError("deveria negar")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
