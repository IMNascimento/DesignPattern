class Noop:
    """Middleware que só repassa a requisição (para medir o custo de cada camada da pilha)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)
