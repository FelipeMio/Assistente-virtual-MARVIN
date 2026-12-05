"""
Testes de caixa-preta: o MARVIN roda de verdade num processo
separado, numa pasta de usuario falsa, e os testes so olham o que
aparece (janelas, posicoes, textos, desenho na tela, config salvo).

Rodam sozinhos no Linux com xvfb (tela virtual, em varias
resolucoes). No Windows abrem janelas na sua tela, por isso so
rodam se voce pedir:  set MARVIN_TESTES_GUI=1  e depois pytest.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

EXECUTOR = Path(__file__).with_name("executor_marvin.py")
LOGO = "logo_teste"          # id (pasta) da skin de logo
NOME_LOGO = "LOGO"


def _modo():
    if sys.platform == "win32":
        return "direto" if os.environ.get("MARVIN_TESTES_GUI") == "1" else None
    if shutil.which("xvfb-run"):
        return "xvfb"
    if os.environ.get("DISPLAY"):
        return "direto"
    return None


MODO = _modo()


def criar_logo(caminho, lado=1000, caixa=(180, 400, 820, 600)):
    """Logo neutro: faixa larga (3,2:1) com muita margem transparente."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    x0, y0, x1, y1 = caixa
    faixa = Image.new("RGBA", (x1 - x0, y1 - y0), (190, 150, 40, 255))
    img.paste(faixa, (x0, y0))
    img.save(caminho)


PASTA_BONECO = "boneco"      # id (pasta) da skin de personagem
NOME_BONECO = "Boneco"

# Cada estado com uma cor so, para o teste saber qual desenho esta
# na tela. Chave: estado/quadro; arquivo: estrutura nova de skin.
CORES_BONECO = {
    "idle/01.png": (40, 160, 60),
    "idle/02.png": (40, 120, 200),
    "alert/01.png": (220, 120, 30),
    "happy/01.png": (200, 60, 160),
    "yawn/01.png": (40, 120, 200),
    "yawn/02.png": (230, 200, 40),
    "reading/01.png": (120, 80, 40),
    "compact/01.png": (90, 200, 200),
}


ARQUIVOS_BONECO = {
    "idle/01.png": "idle/boneco_idle.png",
    "idle/02.png": "idle/boneco_idle_olhos_fechados.png",
    "alert/01.png": "poses/boneco_alerta.png",
    "happy/01.png": "poses/boneco_feliz.png",
    "yawn/01.png": "idle/boneco_idle_olhos_fechados.png",
    "yawn/02.png": "expressions/boneco_careta.png",
    "reading/01.png": "poses/boneco_lendo.png",
    "compact/01.png": "compact/boneco_compacto.png",
}


def criar_boneco(pasta):
    """Skin de personagem neutra no formato novo (skin.json + pastas)."""
    estados = {}
    for chave, nome in ARQUIVOS_BONECO.items():
        estado = chave.split("/")[0]
        estados.setdefault(estado, []).append(nome)
        arquivo = pasta / nome
        if arquivo.exists():
            continue
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        img = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
        if estado == "compact":
            caixa = (170, 160, 470, 430)          # so a cabeca
        elif estado == "reading":
            caixa = (140, 40, 500, 630)           # sentado: mais largo
        else:
            caixa = (170, 35, 460, 630)           # de pe, como o gato
        cor = CORES_BONECO[chave]
        img.paste(Image.new("RGBA", (caixa[2] - caixa[0], caixa[3] - caixa[1]), cor + (255,)),
                  caixa[:2])
        img.save(arquivo)
    (pasta / "skin.json").write_text(json.dumps(
        {"nome": NOME_BONECO, "estados": estados, "ordem": 3}), "utf-8")


def criar_skin_logo(pasta):
    """Skin de logo (imagem unica) no formato novo."""
    criar_logo(pasta / "idle" / "logo_teste.png")
    (pasta / "skin.json").write_text(json.dumps({
        "nome": NOME_LOGO, "tipo": "imagem", "ordem": 2,
        "estados": {"idle": ["idle/logo_teste.png"]},
    }), "utf-8")


@pytest.fixture
def marvin(tmp_path):
    """
    marvin(cenario, params={}, config={}, resolucao=(w, h), home=None)
    -> dict com o que o executor observou.
    """

    def rodar(cenario, params=None, config=None, resolucao=(1366, 768), home=None,
              config_texto=None):
        if home is None:
            home = tmp_path / "marvin_teste_home"
        pasta = home / ".marvin"
        (pasta / "skins").mkdir(parents=True, exist_ok=True)

        if not (pasta / "skins" / PASTA_BONECO).exists():
            criar_boneco(pasta / "skins" / PASTA_BONECO)
        if not (pasta / "skins" / LOGO).exists():
            criar_skin_logo(pasta / "skins" / LOGO)

        if config is not None:
            atual = {}
            arquivo = pasta / "config.json"
            if arquivo.exists():
                atual = json.loads(arquivo.read_text("utf-8"))
            atual.update(config)
            arquivo.write_text(json.dumps(atual), "utf-8")

        if config_texto is not None:
            (pasta / "config.json").write_text(config_texto, "utf-8")

        saida = tmp_path / f"saida_{cenario}_{os.getpid()}_{len(list(tmp_path.iterdir()))}.json"

        env = dict(os.environ)
        env.update({
            "HOME": str(home),
            "USERPROFILE": str(home),
            "APPDATA": str(home / "AppData"),
            "PYSTRAY_BACKEND": "dummy" if sys.platform != "win32" else env.get("PYSTRAY_BACKEND", ""),
        })
        if not env["PYSTRAY_BACKEND"]:
            env.pop("PYSTRAY_BACKEND")

        cmd = [sys.executable, str(EXECUTOR), cenario, str(saida), json.dumps(params or {})]
        if MODO == "xvfb":
            w, h = resolucao
            cmd = ["xvfb-run", "-a", "-s", f"-screen 0 {w}x{h}x24"] + cmd

        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
        if not saida.exists():
            raise AssertionError(
                f"MARVIN nao terminou o cenario (codigo {proc.returncode}).\n"
                f"{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}"
            )

        r = json.loads(saida.read_text("utf-8"))
        r["_home"] = str(home)
        assert r.get("ok"), r.get("excecao")
        return r

    return rodar


def exige_resolucao():
    """No Windows (modo direto) a resolucao e a da sua tela."""
    if MODO != "xvfb":
        pytest.skip("resolucao fixa so com tela virtual (xvfb)")
