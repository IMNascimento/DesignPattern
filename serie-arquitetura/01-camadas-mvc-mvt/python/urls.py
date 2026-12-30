from django.urls import path

import variantes as v
from django.http import HttpResponse


def ping(request):
    return HttpResponse("ok")


urlpatterns = [
    path("ping/", ping),
    path("a/<int:customer_id>/", v.orders_a),
    path("a2/<int:customer_id>/", v.orders_a2),
    path("b/<int:customer_id>/", v.orders_b),
    path("c/<int:customer_id>/", v.orders_c),
]
