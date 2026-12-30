"""Configura o Django em memória (SQLite), sem projeto nem manage.py, e cria os dados do exemplo."""
import django
from django.conf import settings


def configurar(n_middlewares_extras: int = 0):
    if settings.configured:
        return
    settings.configure(
        DEBUG=False,
        SECRET_KEY="x",
        ALLOWED_HOSTS=["*"],
        ROOT_URLCONF="urls",
        INSTALLED_APPS=["loja"],
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        MIDDLEWARE=[],
        TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": False, "OPTIONS": {}}],
        USE_TZ=True,
    )
    django.setup()
    from django.db import connection
    from loja.models import Customer, Item, Order
    with connection.schema_editor() as ed:
        for m in (Customer, Order, Item):
            ed.create_model(m)


def popular(n_orders: int = 100, itens: int = 3):
    from loja.models import Customer, Item, Order
    Customer.objects.all().delete()
    c = Customer.objects.create(name="Ana")
    Customer.objects.bulk_create([Customer(name=f"c{i}") for i in range(20)])
    orders = Order.objects.bulk_create([Order(customer=c, number=i) for i in range(n_orders)])
    Item.objects.bulk_create([Item(order=o, sku=f"s{k}", qty=k + 1, unit_cents=100 * (k + 1)) for o in orders for k in range(itens)])
    return c.id
