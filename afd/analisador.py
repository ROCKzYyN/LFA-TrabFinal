"""Análise (parsing) do texto de entrada: tokens e gramáticas regulares em BNF.

Formato da entrada:
    - Linha comum         -> token (palavra reservada, ex.: "se")
    - Linhas "<A> ::= ..." -> uma gramática regular (GR)
    - Linha em branco     -> separa uma GR da próxima
    - A primeira variável de cada GR é o símbolo inicial dela.
"""

# PAPEL DESTE ARQUIVO: ler o TEXTO e validar. Aqui ainda NÃO existe autômato.
# Ele devolve (lista de tokens, lista de gramáticas) já conferidos, e para tudo
# com ValueError se algo estiver errado.

from __future__ import annotations

import re

# "<S> ::= corpo"  -> grupo 1 = nome da variável, grupo 2 = corpo da produção
BNF_LINE = re.compile(r"^<([^<>\s]+)>\s*::=\s*(.*)$")
# "<A>" sozinho
NONTERMINAL = re.compile(r"^<([^<>\s]+)>$")


# parse_symbols: quebra UMA alternativa em uma lista de símbolos.
#   "ab<A>" -> ["a", "b", "<A>"]     (cada terminal tem 1 caractere)
#   "ε"     -> []                    (lista vazia = cadeia vazia)
# Também é usada depois pelo carregador.
def parse_symbols(text: str) -> list[str]:
    """Quebra uma alternativa em símbolos: terminais (1 char) e variáveis '<N>'.

    Exemplo: "ab<A>" -> ["a", "b", "<A>"].  "ε" -> [] (cadeia vazia).
    """
    compact = "".join(text.split())  # ignora espaços
    if compact == "ε":
        return []
    if not compact:
        raise ValueError("Alternativa vazia: use ε para representar a cadeia vazia.")

    symbols: list[str] = []
    position = 0
    # Anda caractere por caractere
    while position < len(compact):
        char = compact[position]
        if char == "<":
            # Começo de variável: acha o ">" e pega "<...>" inteiro como UM símbolo
            end = compact.find(">", position + 1)
            if end < 0:
                raise ValueError(f"Variável BNF sem '>': {text!r}")
            token = compact[position : end + 1]
            if not NONTERMINAL.fullmatch(token):
                raise ValueError(f"Variável BNF inválida: {token!r}")
            symbols.append(token)
            position = end + 1  # pula para depois do ">"
        elif char == ">" or char == "ε":
            # ">" solto ou ε misturado com outros símbolos ("aε") não vale
            raise ValueError(f"Símbolo inválido na produção {text!r}. Use ε isoladamente.")
        else:
            symbols.append(char)  # terminal
            position += 1
    return symbols


# split_alternatives: separa o corpo da regra pelo "|".
#   "a<A> | b | ε" -> ["a<A>", "b", "ε"]
# Dá erro se alguma alternativa ficou vazia ("a | | b").
def split_alternatives(body: str) -> list[str]:
    """Separa "a<A> | b | ε" nas alternativas por '|'."""
    alternatives = [part.strip() for part in body.split("|")]
    if not all(alternatives):  # all() é falso se alguma string estiver vazia
        raise ValueError("Produção com alternativa vazia; escreva ε explicitamente.")
    return alternatives


# grammar_direction: VALIDA se a gramática é regular e diz a orientação.
#   variável no FIM    ("a<A>") -> linear à DIREITA ("right")
#   variável no INÍCIO ("<A>a") -> linear à ESQUERDA ("left")
# Erros: 2 variáveis na alternativa, variável no meio, variável não definida,
# ou mistura de direita e esquerda no MESMO bloco.
def grammar_direction(productions: dict[str, list[str]]) -> str:
    """Valida que a gramática é regular e devolve 'right' ou 'left'.

    Regras de uma GR linear:
      - no máximo UMA variável por alternativa;
      - a variável fica no fim (linear à direita: aA)
        ou no início (linear à esquerda: Aa);
      - não se pode misturar as duas orientações na mesma GR.
    Produções unitárias (<A> ::= <B>) valem nas duas orientações.
    """
    direction = None  # ainda não sabemos a orientação
    for name, alternatives in productions.items():
        for alternative in alternatives:
            symbols = parse_symbols(alternative)
            # lista de (posição, nome) de cada variável; s[1:-1] tira os "< >"
            variables = [(index, s[1:-1]) for index, s in enumerate(symbols)
                         if NONTERMINAL.fullmatch(s)]
            # Regra 1: no máximo uma variável
            if len(variables) > 1:
                raise ValueError(
                    f"Produção <{name}> ::= {alternative} não é regular: "
                    "cada alternativa pode conter no máximo uma variável."
                )
            if variables:
                index, target = variables[0]
                # Regra 2: a variável tem que estar definida em alguma linha
                if target not in productions:
                    raise ValueError(f"Variável <{target}> usada, mas não definida na gramática.")
                # Regra 3: a variável fica no início (0) ou no fim (último índice)
                if index not in (0, len(symbols) - 1):
                    raise ValueError(
                        f"Produção <{name}> ::= {alternative} não é regular: "
                        "a variável deve ficar no início ou no final."
                    )
                # Regra 4: não misturar orientações (unitária "<B>" não conta)
                if len(symbols) > 1:  # unitária não define orientação
                    current = "left" if index == 0 else "right"
                    if direction is not None and current != direction:
                        raise ValueError(
                            "A gramática mistura produções lineares à esquerda e à direita. "
                            "Use uma única orientação em cada bloco de GR."
                        )
                    direction = current
    return direction or "right"  # se nada definiu (só ε/unitárias), assume direita


# parse_regular_grammar: transforma UM bloco de linhas BNF em dicionário.
#   "<S> ::= a<A>\n<A> ::= a<A> | ε"  ->  {"S": ["a<A>"], "A": ["a<A>", "ε"]}
# O dicionário mantém a ordem de inserção: a 1ª chave é a variável INICIAL.
def parse_regular_grammar(text: str) -> dict[str, list[str]]:
    """Lê UM bloco de GR e devolve {variável: [alternativas]}. 1ª variável = inicial."""
    productions: dict[str, list[str]] = {}
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        match = BNF_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"Linha {line_number}: produção BNF inválida: {line!r}.")
        name, body = match.groups()  # name = "S", body = "a<A> | b"
        try:
            alternatives = split_alternatives(body)
        except ValueError as exc:
            # relança o erro acrescentando o número da linha
            raise ValueError(f"Linha {line_number}: {exc}") from exc
        # setdefault permite definir a mesma variável em várias linhas
        productions.setdefault(name, []).extend(alternatives)
    if productions:
        grammar_direction(productions)  # só valida; levanta ValueError se inválida
    return productions


# parse_source: lê o ARQUIVO INTEIRO e separa tokens de gramáticas.
#   linha "<X> ::= ..." -> vai para o bloco de gramática atual
#   linha em branco     -> fecha o bloco de gramática atual
#   qualquer outra      -> é um token
# Devolve (tokens, gramáticas). É a função chamada pelo pipeline.
def parse_source(text: str) -> tuple[list[str], list[dict[str, list[str]]]]:
    """Separa o arquivo inteiro em (lista de tokens, lista de GRs)."""
    tokens: list[str] = []
    grammars: list[dict[str, list[str]]] = []
    grammar_lines: list[str] = []  # linhas BNF do bloco atual

    # Função interna: fecha o bloco de gramática em andamento (se houver)
    def finish_grammar() -> None:
        """Fecha o bloco de GR em andamento (se houver)."""
        if grammar_lines:
            grammars.append(parse_regular_grammar("\n".join(grammar_lines)))
            grammar_lines.clear()

    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:  # linha em branco encerra a GR atual
            finish_grammar()
            continue
        if BNF_LINE.fullmatch(line):
            grammar_lines.append(line)  # linha de gramática: guarda no bloco
        else:
            finish_grammar()
            # parece BNF mas está malformada (ex.: "<S ::= a"): erro em vez de virar token
            if "::=" in line and line.startswith("<"):
                raise ValueError(f"Linha {line_number}: regra BNF inválida: {line!r}.")
            tokens.append(line)  # qualquer outra linha é um token
    finish_grammar()  # fecha a última gramática, se o arquivo acabar sem linha em branco

    if not tokens and not grammars:
        raise ValueError("Arquivo vazio: informe pelo menos um token ou uma GR em BNF.")
    return tokens, grammars
