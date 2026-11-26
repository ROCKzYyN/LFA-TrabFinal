"""Estrutura de dados do autômato finito (serve para AFND e AFD)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Uma transição ε (vazia) é representada internamente por string vazia.
EPSILON = ""


# FiniteAutomaton: o "molde" do autômato. É uma dataclass: declaro só os campos
# e o Python gera o construtor sozinho. Por isso, nos outros arquivos, dá para
# criar um autômato assim: FiniteAutomaton(estados, alfabeto, inicial, finais).
# A MESMA classe serve para AFND e AFD: a diferença está só no conteúdo das
# transições (vários destinos ou ε = AFND; um destino só = AFD).
@dataclass
class FiniteAutomaton:
    """Autômato finito M = (Q, Σ, δ, q0, F).

    transitions mapeia (estado, símbolo) -> CONJUNTO de destinos.
    Num AFD cada conjunto tem 1 elemento; num AFND pode ter vários
    e o símbolo EPSILON ("") é permitido.
    """

    states: set[str]                 # Q: estados
    alphabet: set[str]               # Σ: alfabeto (nunca contém ε)
    start: str                       # q0: estado inicial
    finals: set[str]                 # F: estados finais
    # δ: dicionário (estado, símbolo) -> conjunto de destinos.
    # Ex.: {("q0", "s"): {"q1", "q8"}}  -> q0 lendo "s" vai para q1 OU q8.
    # default_factory=dict: cada autômato ganha o SEU dicionário (se fosse "= {}",
    # todos os autômatos dividiriam o mesmo).
    transitions: dict[tuple[str, str], set[str]] = field(default_factory=dict)  # δ

    # add_transition: cria a seta  source --symbol--> destination.
    # É AQUI que o não-determinismo pode surgir: o destino é ACRESCENTADO ao
    # conjunto (.add), não substitui o que já existia.
    def add_transition(self, source: str, symbol: str, destination: str) -> None:
        """Adiciona δ(source, symbol) ∋ destination, registrando estados/alfabeto."""
        self.states.update((source, destination))  # garante que os dois estados existem
        if symbol:  # ε não faz parte do alfabeto
            self.alphabet.add(symbol)
        # setdefault: se a chave ainda não existe, cria um conjunto vazio; depois adiciona
        self.transitions.setdefault((source, symbol), set()).add(destination)

    # destinations: "estando em source e lendo symbol, para onde vou?"
    # Devolve uma CÓPIA do conjunto, para quem chamar não estragar o autômato.
    def destinations(self, source: str, symbol: str) -> set[str]:
        """Destinos de (source, symbol); conjunto vazio se não houver transição."""
        return set(self.transitions.get((source, symbol), set()))


# sort_state: define a ORDEM das linhas na tabela. Sem isso a ordem seria
# alfabética (D1, D10, D11, D2...). O Python compara tuplas elemento a elemento:
#   q1, D7 ...  -> (0, número, nome)  => vêm primeiro, ordenados pelo NÚMERO
#   outros nomes -> (1, 0, nome)       => no meio
#   ERRO         -> (2, 0, "")         => sempre por último
def sort_state(name: str) -> tuple[int, int, str]:
    """Chave de ordenação: q1, q2, ..., q10 (numérica), depois outros, ERRO por último."""
    if name == "ERRO":
        return (2, 0, "")
    match = re.fullmatch(r"[qD](\d+)", name)  # "q12" ou "D7": captura o número
    if match:
        return (0, int(match.group(1)), name)
    return (1, 0, name)
