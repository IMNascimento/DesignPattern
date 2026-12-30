"""Medições do artigo 1 (arquitetura). Rode: python3 medir.py  (precisa de Django; gera resultados.json)"""
import json, platform, timeit

import configurar

configurar.configurar()

import django
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import resolve
from django.http import HttpResponse

import variantes as v


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


def desenhos(n_orders):
    cid = configurar.popular(n_orders=n_orders, itens=3)
    rf = RequestFactory()
    req = rf.get("/")
    out = {}
    for name, view in (("A_ingenua", v.orders_a), ("A2_otimizada", v.orders_a2), ("B_camadas", v.orders_b), ("C_modelo_gordo", v.orders_c)):
        with CaptureQueriesContext(connection) as q:
            view(req, cid)
        out[name] = {"consultas": len(q), "us_por_requisicao": us(lambda: view(req, cid), 40 if name == "A_ingenua" else 150)}
    return out


def camadas_de_infra():
    """Custo da pilha do Django ao redor da mesma view trivial."""
    from django.conf import settings
    cid = configurar.popular(n_orders=1)
    rf = RequestFactory()
    req = rf.get("/c/%d/" % cid)
    trivial = lambda request: HttpResponse("ok")
    out = {"view_direta_us": us(lambda: trivial(req), 20000)}
    out["resolver_url_us"] = us(lambda: resolve(f"/c/{cid}/"), 20000)
    c = Client()
    for n in (0, 3, 10):
        settings.MIDDLEWARE = ["middlewares.Noop"] * n
        from django.core.handlers.base import BaseHandler
        h = BaseHandler()
        h.load_middleware()
        req_ping = rf.get("/ping/")
        out[f"handler_ping_com_{n}_middlewares_us"] = us(lambda: h.get_response(req_ping), 5000)
    settings.MIDDLEWARE = []
    return out


R = {"ambiente": {"python": platform.python_version(), "django": django.__version__, "so": platform.platform()},
     "desenhos_100_pedidos": desenhos(100), "desenhos_1_pedido": desenhos(1), "infra": camadas_de_infra()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
