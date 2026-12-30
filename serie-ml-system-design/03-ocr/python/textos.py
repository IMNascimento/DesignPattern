"""Fontes de texto de referencia: docstrings da biblioteca padrao (ingles) e frases em portugues escritas de forma neutra."""
import ast
import random
import re
from pathlib import Path

FRASES_PT = [
    "O armazém recebeu na segunda-feira três caminhões com caixas de papelão, e a conferência terminou antes do almoço.",
    "A biblioteca municipal abre às oito horas e fecha às dezoito, de segunda a sexta, com horário reduzido aos sábados.",
    "Para renovar o contrato, o responsável deve apresentar o comprovante de residência atualizado e um documento com foto.",
    "A reunião da diretoria foi adiada porque dois conselheiros não conseguiram chegar a tempo por causa da chuva forte.",
    "Os relatórios mensais de consumo de energia mostram uma queda de oito por cento depois da troca das lâmpadas.",
    "O aluno que faltar a mais de um quarto das aulas deverá justificar a ausência por escrito até o fim do bimestre.",
    "A equipe de manutenção verificou os extintores, as saídas de emergência e a iluminação dos corredores do segundo andar.",
    "Segundo o regulamento interno, nenhuma alteração no cadastro pode ser feita sem a assinatura do gerente da unidade.",
    "A estação meteorológica registrou ventos de intensidade moderada e temperatura mínima de doze graus durante a madrugada.",
    "O catálogo de produtos foi revisado em março, e os preços das peças de reposição passaram a incluir o frete.",
    "Todos os visitantes devem se identificar na portaria, receber um crachá e devolvê-lo na saída do edifício.",
    "O laboratório de química guarda os reagentes em armários ventilados, etiquetados com o nome, a data e a validade.",
    "Após a auditoria, foram corrigidas as divergências entre o estoque físico e o saldo registrado no sistema da empresa.",
    "A prefeitura informou que a coleta seletiva passará a ocorrer às terças e quintas, em todos os bairros da região.",
    "O curso de formação tem duração de quarenta horas, divididas em dez encontros semanais de quatro horas cada um.",
    "Na ficha de inscrição constam o nome completo, a data de nascimento, o endereço e dois telefones para contato.",
    "A ponte sobre o rio ficará fechada para obras entre as vinte e duas horas de sábado e as cinco horas de domingo.",
    "Os pacientes aguardam na sala de espera enquanto a recepção confere os convênios e organiza as fichas de atendimento.",
    "O orçamento aprovado para o próximo exercício prevê investimentos em transporte, saneamento e reforma das escolas.",
    "Cada item da encomenda foi embalado individualmente, pesado e registrado antes de seguir para a expedição.",
    "A coordenadora explicou que os prazos de entrega dependem da disponibilidade do material e da agenda dos fornecedores.",
    "O jardim da escola recebeu quarenta mudas de árvores nativas, plantadas pelos alunos com a ajuda de dois jardineiros.",
    "Em caso de dúvida sobre o preenchimento do formulário, procure o atendimento na sala cento e doze, no térreo.",
    "A balança foi calibrada na quarta-feira e o certificado de aferição ficou arquivado na pasta de qualidade.",
    "O trem das sete e quinze partiu com cinco minutos de atraso, mas chegou à estação final no horário previsto.",
    "As despesas de viagem serão reembolsadas mediante a apresentação das notas fiscais originais em até trinta dias.",
    "O museu recebeu mais de doze mil visitantes durante o mês de julho, o maior número desde a reabertura das salas.",
    "A numeração das páginas começa na introdução, e os anexos são identificados por letras maiúsculas em ordem alfabética.",
    "Depois da leitura do edital, os candidatos puderam tirar dúvidas com a comissão organizadora em sessão pública.",
    "A padaria da esquina aumentou a produção de pães para atender à procura dos moradores nos fins de semana.",
    "O motorista conferiu os pneus, o nível do óleo e os documentos do veículo antes de iniciar a viagem de longa distância.",
    "As cadeiras foram dispostas em semicírculo para que todos pudessem enxergar o quadro e participar da discussão.",
    "Conforme combinado, o pagamento será dividido em três parcelas iguais, com vencimento no dia dez de cada mês.",
    "O inventário das ferramentas inclui chaves, alicates, serras, furadeiras e uma bancada de madeira com duas morsas.",
    "A professora distribuiu os textos, pediu que sublinhassem as palavras desconhecidas e anotassem as dúvidas na margem.",
    "O sistema de ventilação passou por limpeza completa, e os filtros serão trocados a cada seis meses, sem exceção.",
    "A feira de ciências reuniu cento e vinte projetos de escolas públicas e particulares, avaliados por uma banca mista.",
    "A fatura detalha os serviços prestados no período, os impostos retidos e o valor líquido a ser depositado em conta.",
    "No segundo semestre, a oficina de fotografia ocupará o auditório às quintas-feiras, das dezenove às vinte e uma horas.",
    "O mapa da região indica as estradas principais, os rios, os pontos de abastecimento e as áreas de preservação.",
]
NOMES = ["Ana Souza", "Bruno Lima", "Carla Dias", "Daniel Rocha", "Eduarda Alves", "Felipe Costa", "Gabriela Nunes", "Hugo Martins"]
ITENS = ["Parafuso sextavado", "Cabo de rede", "Papel sulfite", "Caneta azul", "Pasta suspensa", "Fita adesiva", "Bateria recarregável", "Etiqueta adesiva"]

PERMITIDOS = re.compile(r"[^A-Za-z0-9ÁÀÂÃÉÊÍÓÔÕÚÇáàâãéêíóôõúç .,;:!?()'\"%$/+=#*&@<>_\[\]-]")


def limpar(s: str) -> str:
    s = s.replace("\u2014", "-").replace("\u2013", "-").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = PERMITIDOS.sub("", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def paragrafos_docstrings(pasta="/usr/lib/python3.12", minimo=180, maximo=900):
    """Paragrafos em ingles tirados das docstrings de modulos da biblioteca padrao (ordem fixa, reprodutivel)."""
    saida = []
    for arq in sorted(Path(pasta).glob("*.py")):
        try:
            doc = ast.get_docstring(ast.parse(arq.read_text(errors="ignore")))
        except (SyntaxError, ValueError):
            continue
        if not doc:
            continue
        for par in re.split(r"\n\s*\n", doc):
            if par.startswith((" ", "\t")) or ">>>" in par or "::" in par or "\n  " in par:
                continue
            p = limpar(" ".join(par.split()))
            if minimo <= len(p) <= maximo and p.isascii() and sum(c.isalpha() for c in p) > 0.75 * len(p):
                saida.append(p)
    return saida


def paragrafos_licenca(caminho="/usr/share/common-licenses/Apache-2.0", minimo=180, maximo=900):
    if not Path(caminho).exists():
        return []
    saida = []
    for par in re.split(r"\n\s*\n", Path(caminho).read_text(errors="ignore")):
        p = limpar(" ".join(par.split()))
        if minimo <= len(p) <= maximo and p.isascii():
            saida.append(p)
    return saida


def paragrafos_pt(rng: random.Random, n: int):
    """n paragrafos em portugues montados de 3 a 5 frases do banco, mais uma linha de fatura com valores."""
    out = []
    for _ in range(n):
        out.append(" ".join(rng.sample(FRASES_PT, rng.randint(3, 5))))
    return out


def linha_fatura(rng: random.Random):
    item = rng.choice(ITENS)
    qtd = rng.randint(1, 40)
    unit = rng.randint(150, 99900) / 100
    tot = qtd * unit
    fmt = lambda v: f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{item}: {qtd} unidades a R$ {fmt(unit)} totalizam R$ {fmt(tot)}, pedido {rng.randint(1000, 9999)}/{rng.randint(20, 26)}."


def montar_texto_pagina(rng: random.Random, lingua: str, alvo_chars: int):
    """Concatena paragrafos ate passar do alvo; devolve lista de paragrafos."""
    base = paragrafos_docstrings() + paragrafos_licenca()
    pars, total = [], 0
    while total < alvo_chars:
        if lingua == "en":
            p = rng.choice(base)
        else:
            p = paragrafos_pt(rng, 1)[0] if rng.random() < 0.75 else linha_fatura(rng)
        pars.append(p)
        total += len(p)
    return pars
