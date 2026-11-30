import datetime
import json
import logging
import time
from pathlib import Path


logger = logging.getLogger(
    "marvin.config"
)


HOME = Path.home() / ".marvin"
HOME.mkdir(exist_ok=True)

CFG_F = HOME / "config.json"


CFG_DEFAULTS = {
    "tema": "escuro",
    "pos_x": None,
    "pos_y": None,
    "pos_compact_x": None,
    "pos_compact_y": None,
    "nao_perturbe": False,
    "som": True,
    "opacidade": 1.0,
    "tamanho_normal": 90,
    "tamanho_compacto": 85,
    "idle_interval_seconds": 300,
    "atalho_captura": "Ctrl+Alt+M",
    "resumo_ausencia": True,
    "ausencia_minutos": 10,
    "ultimo_resumo_dia": None,
    "frases_idle": [
        "Clique com botao esquerdo para o menu.",
        "Clique com botao direito para o menu.",
    ],
    "frases_waiting": [
        "Ei... {tarefa}",
        "Vai fazer ou adiar? {tarefa}",
        "Ainda estou esperando: {tarefa}",
    ],
}


def _guardar_corrompido():
    """
    Copia o config.json ilegivel antes que o proximo
    save_cfg() o sobrescreva com os valores padrao.
    """
    carimbo = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    copia = CFG_F.with_name(f"config.corrompido-{carimbo}.json")

    try:
        copia.write_bytes(CFG_F.read_bytes())
        return copia

    except OSError:
        logger.exception("Nao foi possivel guardar o config.json corrompido.")
        return None


def load_cfg():
    if CFG_F.exists():
        try:
            # utf-8-sig: aceita o arquivo salvo pelo Bloco de Notas (BOM).
            data = json.loads(CFG_F.read_text("utf-8-sig"))

            if not isinstance(data, dict):
                raise ValueError("config.json nao contem um objeto JSON")

            return {**CFG_DEFAULTS, **data}

        except Exception:
            copia = _guardar_corrompido()

            logger.exception(
                "config.json invalido; usando configuracoes padrao. "
                "Copia do arquivo original: %s",
                copia,
            )

    return dict(CFG_DEFAULTS)


def save_cfg(cfg):
    """
    Grava de forma atomica: escreve num arquivo temporario e
    so entao substitui o config.json. Se o PC desligar no meio,
    o arquivo anterior continua intacto.
    """
    conteudo = json.dumps(cfg, ensure_ascii=False, indent=2)
    temp = CFG_F.with_name(CFG_F.name + ".tmp")

    temp.write_text(conteudo, encoding="utf-8")

    # No Windows o replace falha se outro processo (antivirus,
    # indexador) estiver com o arquivo aberto naquele instante.
    for tentativa in range(3):
        try:
            temp.replace(CFG_F)
            return

        except PermissionError:
            if tentativa == 2:
                logger.exception("Nao foi possivel salvar o config.json.")
                raise

            time.sleep(0.05)
