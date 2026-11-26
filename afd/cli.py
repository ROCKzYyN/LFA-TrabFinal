"""Interface de linha de comando."""

# PAPEL DESTE ARQUIVO: a versão TERMINAL (CLI). Usada quando se passa um arquivo:
#   python main.py exemplo.txt              -> imprime a tabela final
#   python main.py exemplo.txt -o saida.txt -> salva a tabela final
#   python main.py exemplo.txt --etapas     -> mostra as 4 tabelas

from __future__ import annotations

import sys
from pathlib import Path

from .formatacao import format_transition_table
from .pipeline import generate_steps


# run_cli: lê a entrada, roda o pipeline e mostra/salva o resultado.
# Devolve 0 se deu certo e 1 se deu erro (vira o código de saída do programa).
def run_cli(source_path: str | None, output_path: str | None,
            show_steps: bool = False) -> int:
    """Lê a entrada (arquivo ou stdin), gera o AFD e imprime/salva a tabela.

    Retorna 0 em sucesso e 1 em erro (usado como código de saída do programa).
    """
    try:
        # lê o arquivo (utf-8-sig remove o BOM do Bloco de Notas) ou a entrada padrão
        source = (Path(source_path).read_text(encoding="utf-8-sig") if source_path
                  else sys.stdin.read())
        result = generate_steps(source)  # todo o processamento acontece aqui
        if show_steps:
            # --etapas: as 4 tabelas, uma embaixo da outra (só o AFND mostra ε)
            stages = (
                ("AFND de carga", result.nfa, True),
                ("AFD determinizado", result.dfa, False),
                ("AFD mínimo, sem ERRO", result.minimized, False),
                ("AFD final com ERRO", result.final, False),
            )
            text = "\n\n".join(f"== {name} ==\n{format_transition_table(af, nfa=is_nfa)}"
                               for name, af, is_nfa in stages)
        else:
            text = format_transition_table(result.final)  # só a tabela final
        if output_path:
            Path(output_path).write_text(text + "\n", encoding="utf-8")  # -o: salva
        else:
            print(text)  # sem -o: imprime no terminal
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        # arquivo não encontrado, encoding errado ou entrada inválida
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
