"""Algoritmos sobre autômatos: determinização, limpeza, minimização e erro."""

# PAPEL DESTE ARQUIVO: todo o processamento do autômato. Ordem de uso (pipeline):
#   1. determinize                    AFND -> AFD
#   2. remove_unreachable_and_dead    tira inalcançáveis e mortos
#   3. minimize_without_equivalence   AFD mínimo (Brzozowski)
#   4. add_error_state                completa a tabela com ERRO
# Estruturas usadas nos laços:
#   PILHA (list + pop)     -> epsilon_closure, alcançáveis, vivos (profundidade)
#   FILA  (deque + popleft) -> determinize (largura)

from __future__ import annotations

from collections import deque
from typing import Iterable

from .automato import EPSILON, FiniteAutomaton


# epsilon_closure (ε-fecho): todos os estados que dá para alcançar a partir de
# `states` andando SÓ por transições ε. Usa PILHA.
# O teste "not in result" impede loop infinito em ciclos de ε.
def epsilon_closure(nfa: FiniteAutomaton, states: Iterable[str]) -> frozenset[str]:
    """ε-fecho: todos os estados alcançáveis a partir de `states` só por ε."""
    result = set(states)    # todo estado está no próprio ε-fecho
    pending = list(result)  # pilha de estados ainda a explorar
    while pending:
        # desempilha um estado e olha para onde ele vai por ε
        for target in nfa.destinations(pending.pop(), EPSILON):
            if target not in result:  # ainda não visto: guarda e empilha
                result.add(target)
                pending.append(target)
    # frozenset = conjunto imutável; pode ser chave de dicionário (usado no determinize)
    return frozenset(result)


# determinize: construção dos subconjuntos (AFND -> AFD). Usa FILA.
# Cada estado do AFD (D0, D1...) é um CONJUNTO de estados do AFND.
#   Ex.: q0 lendo "s" vai para {q1, q8} -> esse conjunto vira UM estado, D3.
# Se o conjunto calculado já existe, não cria estado novo (só a seta): é isso
# que faz o algoritmo terminar mesmo com laços.
def determinize(nfa: FiniteAutomaton) -> FiniteAutomaton:
    """Construção dos subconjuntos (AFND com ε -> AFD).

    Cada estado do AFD (D0, D1, ...) representa um CONJUNTO de estados do AFND.
    Transições inexistentes são omitidas (o estado de erro vem só no final).
    """
    initial = epsilon_closure(nfa, [nfa.start])         # D0 = ε-fecho de {q0}
    names: dict[frozenset[str], str] = {initial: "D0"}  # conjunto -> nome
    pending = deque([initial])                          # fila (BFS)
    dfa = FiniteAutomaton({"D0"}, set(nfa.alphabet), "D0", set())

    while pending:
        subset = pending.popleft()  # tira o PRIMEIRO da fila
        current = names[subset]
        if subset & nfa.finals:  # basta conter um final do AFND
            dfa.finals.add(current)
        for symbol in sorted(nfa.alphabet):  # ordem fixa -> nomes D1, D2... sempre iguais
            # move(subset, symbol): união dos destinos de cada estado
            moved: set[str] = set()
            for state in subset:
                moved.update(nfa.destinations(state, symbol))
            destination = epsilon_closure(nfa, moved)  # inclui o que vem por ε
            if not destination:  # sem transição: deixa vazio (ERRO entra só no final)
                continue
            if destination not in names:  # conjunto novo -> novo estado
                names[destination] = f"D{len(names)}"
                dfa.states.add(names[destination])
                pending.append(destination)  # entra no FIM da fila
            # um destino só por (estado, símbolo): agora é determinístico
            dfa.add_transition(current, symbol, names[destination])
    return dfa


# remove_unreachable_and_dead: deixa só os estados úteis.
#   ALCANÇÁVEL = dá para chegar nele a partir do inicial
#   VIVO       = a partir dele dá para chegar num final (o contrário é MORTO)
# Mantém só quem é as duas coisas. As duas buscas usam PILHA.
def remove_unreachable_and_dead(dfa: FiniteAutomaton) -> FiniteAutomaton:
    """Mantém só estados ALCANÇÁVEIS (a partir do início) e VIVOS (chegam a um final)."""
    # 1) Alcançáveis: busca em profundidade a partir do estado inicial.
    reachable: set[str] = set()
    pending = [dfa.start]
    while pending:
        source = pending.pop()
        if source in reachable:  # já visitado
            continue
        reachable.add(source)
        for symbol in dfa.alphabet:
            pending.extend(dfa.destinations(source, symbol))  # empilha os vizinhos

    # 2) Vivos: busca nas arestas INVERTIDAS, partindo dos finais.
    # reverse_edges[X] = estados que têm seta chegando em X (antecessores)
    reverse_edges: dict[str, set[str]] = {state: set() for state in dfa.states}
    for (source, symbol), targets in dfa.transitions.items():
        if symbol in dfa.alphabet:  # ignora ε
            for target in targets:
                reverse_edges[target].add(source)
    productive = set(dfa.finals)  # finais são vivos por definição
    pending = list(productive)
    while pending:
        for predecessor in reverse_edges[pending.pop()]:
            if predecessor not in productive:  # quem chega num vivo também é vivo
                productive.add(predecessor)
                pending.append(predecessor)

    # 3) Monta o autômato só com os estados que sobraram
    keep = reachable & productive  # alcançável E vivo
    keep.add(dfa.start)  # linguagem vazia ainda precisa de estado inicial
    filtered = FiniteAutomaton(keep, set(dfa.alphabet), dfa.start, dfa.finals & keep)
    for (source, symbol), targets in dfa.transitions.items():
        if source in keep:
            for target in targets & keep:  # só setas entre estados mantidos
                filtered.add_transition(source, symbol, target)
    return filtered


# reverse_automaton: inverte o autômato (usado pela minimização).
#   cada seta  A -x-> B  vira  B -x-> A
#   o inicial antigo vira o único final
#   um novo inicial "REV" liga por ε em cada final antigo
# O resultado é um AFND.
def reverse_automaton(automaton: FiniteAutomaton) -> FiniteAutomaton:
    """Autômato reverso: inverte setas; finais viram início, início vira final.

    Como pode haver vários finais, cria-se um novo início "REV" com
    transições ε para cada final antigo.
    """
    new_start = "REV"
    while new_start in automaton.states:  # evita colisão de nome
        new_start += "_"
    reverse = FiniteAutomaton(
        set(automaton.states) | {new_start},
        set(automaton.alphabet),
        new_start,
        {automaton.start},  # o início antigo é o único final
    )
    for (source, symbol), targets in automaton.transitions.items():
        for target in targets:
            reverse.add_transition(target, symbol, source)  # seta invertida
    for final in automaton.finals:
        reverse.add_transition(new_start, EPSILON, final)  # REV -ε-> cada final antigo
    return reverse


# minimize_without_equivalence: minimização de BRZOZOWSKI.
#   reverter -> determinizar -> reverter -> determinizar
# Teorema: determinizar o reverso (só com subconjuntos alcançáveis) dá o AFD
# mínimo. Fazendo duas vezes, volta à linguagem original já mínima.
# Não usa classes de equivalência, como o enunciado exige.
def minimize_without_equivalence(dfa: FiniteAutomaton) -> FiniteAutomaton:
    """Minimização de Brzozowski: (reverter + determinizar) duas vezes.

    O resultado é o AFD mínimo, sem usar classes de equivalência/partições.
    """
    reversed_dfa = determinize(reverse_automaton(dfa))         # 1ª volta
    minimized = determinize(reverse_automaton(reversed_dfa))   # 2ª volta
    return remove_unreachable_and_dead(minimized)              # limpeza por segurança


# add_error_state: completa o AFD. Toda célula vazia da tabela vai para ERRO,
# e ERRO vai para ERRO com qualquer símbolo. ERRO NÃO é final: quem cai nele
# fica preso e a palavra é rejeitada. Fica por último porque ERRO é um estado
# morto (seria removido pela limpeza/minimização).
def add_error_state(dfa: FiniteAutomaton) -> FiniteAutomaton:
    """Completa o AFD: toda transição faltante vai para ERRO (sorvedouro não final)."""
    result = FiniteAutomaton(set(dfa.states) | {"ERRO"}, set(dfa.alphabet),
                             dfa.start, set(dfa.finals))
    # copia as transições que já existem
    for (source, symbol), targets in dfa.transitions.items():
        for target in targets:
            result.add_transition(source, symbol, target)
    # cada (estado, símbolo) sem destino -> ERRO
    for state in dfa.states:
        for symbol in dfa.alphabet:
            if not result.destinations(state, symbol):
                result.add_transition(state, symbol, "ERRO")
    for symbol in dfa.alphabet:  # ERRO nunca sai de ERRO
        result.add_transition("ERRO", symbol, "ERRO")
    return result
