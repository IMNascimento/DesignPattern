from django.db import models


class Customer(models.Model):
    name = models.CharField(max_length=80)

    class Meta:
        app_label = "loja"


class OrderQuerySet(models.QuerySet):
    def with_totals(self):
        """Fat model: o total é calculado no banco, por quem conhece o modelo."""
        return self.annotate(total=models.Sum(models.F("items__qty") * models.F("items__unit_cents")))


class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="orders")
    number = models.IntegerField()

    objects = OrderQuerySet.as_manager()

    class Meta:
        app_label = "loja"


class Item(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    sku = models.CharField(max_length=20)
    qty = models.IntegerField()
    unit_cents = models.IntegerField()

    class Meta:
        app_label = "loja"
