"""
Rotina do dia: liga o checklist do MARVIN ao manual.

A rotina fica no manuais.json (so no PC), na chave "rotina":

    "rotina": [
        {"texto": "Baixas do dia", "manual": "id-da-tarefa",
         "frequencia": "Seg a Sex"},
        ...
    ],
    "lembrete_fim_do_dia": "17:00"      (opcional; "" desliga)

No checklist, "Importar rotina" cria esses itens (com o botao
"Como fazer"). Depois disso, no primeiro momento de cada dia o
MARVIN abre o checklist, e no fim do dia lembra o que faltou.

Modulo puro: sem Tk.
"""

import datetime
import json
from pathlib import Path


ARQUIVO_ESTADO = "rotina_estado.json"
HORA_LEMBRETE_PADRAO = "17:00"


def ler_rotina(dados):
    """Itens validos da rotina, na ordem."""
    itens = []

    for item in (dados or {}).get("rotina") or []:
        if not isinstance(item, dict):
            continue

        texto = str(item.get("texto") or "").strip()

        if not texto:
            continue

        itens.append({
            "texto": texto,
            "frequencia": str(item.get("frequencia") or "Seg a Sex").strip(),
            "manual": str(item.get("manual") or "").strip() or None,
        })

    return itens


def hora_do_lembrete(dados):
    """(hora, minuto) do lembrete de fim de dia, ou None se desligado."""
    valor = (dados or {}).get("lembrete_fim_do_dia", HORA_LEMBRETE_PADRAO)

    if not valor:
        return None

    try:
        hora, minuto = str(valor).strip().split(":")
        return datetime.time(int(hora), int(minuto))
    except (TypeError, ValueError):
        return datetime.time(17, 0)


def ler_estado(pasta):
    try:
        estado = json.loads(
            (Path(pasta) / ARQUIVO_ESTADO).read_text(encoding="utf-8")
        )
        return estado if isinstance(estado, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_estado(pasta, estado):
    try:
        (Path(pasta) / ARQUIVO_ESTADO).write_text(
            json.dumps(estado, ensure_ascii=False), encoding="utf-8",
        )
    except OSError:
        pass


def pendentes_da_rotina(itens_hoje, textos_rotina=()):
    """
    Itens de hoje que sao da rotina (ligados ao manual ou com o
    mesmo texto de um item da rotina) e ainda nao foram marcados.
    Itens pessoais do checklist nao entram.
    """
    textos = {str(t).strip().lower() for t in textos_rotina}

    return [
        item
        for item in itens_hoje or []
        if not item.get("concluido")
        and (
            item.get("manual_id")
            or str(item.get("texto", "")).strip().lower() in textos
        )
    ]


def decidir(agora, estado, itens_hoje, hora_lembrete, textos_rotina=()):
    """
    O que fazer agora:
      "abrir"   -> primeira vez no dia: abrir o checklist
      "lembrar" -> passou da hora e ainda falta algo
      None      -> nada
    So considera os itens da rotina (veja pendentes_da_rotina).
    """
    pendentes = pendentes_da_rotina(itens_hoje, textos_rotina)

    if not pendentes:
        return None

    hoje = agora.date().isoformat()

    if estado.get("aberto_em") != hoje:
        return "abrir"

    if (
        hora_lembrete is not None
        and agora.time() >= hora_lembrete
        and estado.get("lembrado_em") != hoje
    ):
        return "lembrar"

    return None


def frase_do_lembrete(pendentes, limite=3):
    nomes = [p["texto"] for p in pendentes]
    n = len(nomes)

    lista = ", ".join(nomes[:limite])
    if n > limite:
        lista += f" e mais {n - limite}"

    if n == 1:
        return f"Ainda falta 1 item da rotina de hoje: {lista}."

    return f"Ainda faltam {n} itens da rotina de hoje: {lista}."
