"""
synvox_invoice.categorize
Smart categories for bills and income, in two layers:

  1. learned: what you chose before for the same name wins (see Ledger.suggest_category);
  2. rules:   Brazilian-aware keyword rules below (Enel → Utilities, iFood → Dining, DARF → Taxes…).

Matching is accent- and case-insensitive and works on whole words, so "Claro" matches the
carrier but "esclarecimento" does not. No GUI code here.
"""
import re
import unicodedata

BILL, INCOME = "bill", "income"

# (category, keywords). Order matters: the first category with a hit wins, so the more
# specific groups come first (a "fatura Vivo" is a phone bill, not a credit card).
_RULES = {
    ("personal", BILL): [
        ("Utilities", "enel cpfl elektro energisa cemig light copel celesc coelba neoenergia equatorial "
                      "sabesp copasa sanepar cedae embasa saae agua luz energia eletrica gas comgas "
                      "ultragaz liquigas supergasbras vivo claro tim oi internet fibra telefone celular "
                      "net banda_larga"),
        ("Subscriptions", "netflix spotify disney hbo max prime_video amazon_prime youtube_premium "
                          "icloud google_one deezer globoplay paramount crunchyroll chatgpt openai "
                          "anthropic xbox game_pass playstation_plus psn sky assinatura"),
        ("Housing", "aluguel rent condominio iptu imobiliaria landlord moradia "
                    "financiamento_habitacional quinto_andar quintoandar"),
        ("Education", "faculdade universidade usf mensalidade escola colegio curso cursos udemy "
                      "alura coursera livro livros livraria material_escolar matricula ead"),
        ("Health", "farmacia drogasil droga_raia drogaria pague_menos panvel unimed amil hapvida "
                   "sulamerica bradesco_saude notredame plano_de_saude hospital clinica laboratorio "
                   "dentista odonto medico consulta exame smartfit smart_fit academia"),
        ("Groceries", "mercado supermercado atacadao assai carrefour pao_de_acucar hortifruti "
                      "sacolao feira padaria acougue savegnago tenda_atacado"),
        ("Dining", "ifood rappi restaurante lanchonete pizzaria hamburgueria burger mcdonalds "
                   "mc_donalds burger_king subway outback cafeteria starbucks delivery"),
        ("Transport", "uber 99app 99_taxi cabify posto combustivel gasolina etanol shell ipiranga petrobras "
                      "br_mania estacionamento pedagio sem_parar conectcar onibus metro cptm "
                      "bilhete_unico ipva licenciamento detran seguro_auto mecanica oficina pneu"),
        ("Leisure", "cinema cinemark ingresso ingressos steam show teatro viagem hotel airbnb booking "
                    "bar balada passagem latam gol azul"),
        ("Credit card", "fatura cartao credit_card nubank itaucard mastercard visa c6_bank "
                        "picpay_card ourocard"),
    ],
    ("personal", INCOME): [
        ("Salary", "salario salary folha holerite payroll adiantamento "
                   "13o decimo_terceiro ferias plr employer empregador"),
        ("Investments", "dividendo dividendos rendimento rendimentos juros cdb lci lca tesouro fii "
                        "caixinha investimento investimentos xp rico btg corretora resgate"),
        ("Refund", "reembolso estorno refund cashback restituicao devolucao"),
        ("Freelance", "freela freelance projeto job cliente client upwork fiverr workana 99freelas "
                      "servico servicos consultoria"),
        ("Gift", "presente gift mesada aniversario"),
    ],
    ("company", BILL): [
        ("Freight", "cte ct-e frete fretes transportadora transportes transporte logistica cargo "
                    "express expresso correios jadlog braspress tnt fedex dhl rodoviario"),
        ("Taxes", "darf gps icms iss pis cofins irpj csll simples_nacional das gare inss imposto "
                  "impostos tributo tributos sefaz receita_federal"),
        ("Payroll", "folha salarios salario pro-labore pro_labore fgts vale_transporte vt vr "
                    "beneficio beneficios rescisao ferias"),
        ("Rent", "aluguel locacao condominio iptu imobiliaria"),
        ("Utilities", "enel cpfl elektro energisa cemig light copel sabesp copasa sanepar agua energia "
                      "eletrica gas comgas vivo claro tim oi internet telefone telefonia"),
        ("Services", "consultoria servico servicos manutencao limpeza seguranca vigilancia "
                     "contabilidade contabil advocacia juridico software licenca sistema saas aws "
                     "azure google microsoft totvs sap marketing"),
    ],
    ("company", INCOME): [
        ("Financial", "rendimento rendimentos juros aplicacao cdb resgate banco estorno"),
        ("Services", "servico servicos consultoria honorarios nfs-e nfse"),
        ("Sales", "venda vendas nf-e nfe pedido cliente faturamento"),
    ],
}


def normalize(text):
    """lower case, no accents, punctuation turned into spaces."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return " " + re.sub(r"[^a-z0-9-]+", " ", t).strip() + " "


def _compile():
    out = {}
    for key, groups in _RULES.items():
        out[key] = []
        for cat, words in groups:
            # a_b_c in the lists is the phrase "a b c": it only matches as a whole
            phrases = [w.replace("_", " ") for w in words.split()]
            out[key].append((cat, phrases))
    return out


_COMPILED = _compile()


def rule_category(name, kind, mode, extra=""):
    """Category from the keyword rules, or None. `extra` (notes, document type…) is a weaker hint:
    it is only read when the name itself says nothing."""
    groups = _COMPILED.get((mode, kind), [])
    for text in (name, extra):
        hay = normalize(text)
        if not hay.strip():
            continue
        for cat, words in groups:
            if any(f" {w} " in hay for w in words):
                return cat
    return None


def name_key(name):
    """Stable key to learn from: 'ENEL Distribuição SP' and 'enel distribuicao sp' are the same."""
    return normalize(name).strip()
