"""Junta todas as etapas: texto -> AFND -> AFD -> mínimo -> final com ERRO."""

# PAPEL DESTE ARQUIVO: é o "maestro". Os outros arquivos não se chamam entre si:
# quem chama cada etapa, na ordem certa, é o generate_steps daqui.

from __future__ import annotations

from dataclasses import dataclass

from .algoritmos import (add_error_state, determinize,
                         minimize_without_equivalence, remove_unreachable_and_dead)
from .analisador import parse_source
from .automato import FiniteAutomaton
from .carregador import LanguageLoader


# GenerationResult: guarda as 4 versões do autômato, para a GUI e o --etapas
# mostrarem o passo a passo.
@dataclass
class GenerationResult:
    """Guarda o autômato de cada etapa (útil para exibir passo a passo)."""
    nfa: FiniteAutomaton        # 1. AFND
    dfa: FiniteAutomaton        # 2. AFD determinizado
    minimized: FiniteAutomaton  # 3. AFD mínimo (sem ERRO)
    final: FiniteAutomaton      # 4. AFD mínimo + estado ERRO


# generate_steps: o fluxo completo do programa.
def generate_steps(source_text: str) -> GenerationResult:
    # 1. Analisador: texto -> (tokens, gramáticas). Se houver erro, para aqui.
    tokens, grammars = parse_source(source_text)

    # 2. Carregador: monta o AFND (primeiro os tokens, depois cada gramática)
    loader = LanguageLoader()
    loader.load_tokens(tokens)
    for grammar in grammars:
        loader.load_grammar(grammar)

    # 3. Algoritmos, nesta ordem:
    dfa = determinize(loader.nfa)                    # AFND -> AFD
    useful = remove_unreachable_and_dead(dfa)        # tira inalcançáveis e mortos
    minimized = minimize_without_equivalence(useful) # AFD mínimo
    final = add_error_state(minimized)               # completa com ERRO
    return GenerationResult(loader.nfa, dfa, minimized, final)


# generate: atalho que devolve só (AFND, AFD final).
def generate(source_text: str) -> tuple[FiniteAutomaton, FiniteAutomaton]:
    """Compatibilidade com a interface do projeto original: (AFND, AFD final)."""
    result = generate_steps(source_text)
    return result.nfa, result.final
