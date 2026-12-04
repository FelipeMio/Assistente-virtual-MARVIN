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
LOGO = "Logo Teste.png"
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
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    x0, y0, x1, y1 = caixa
    faixa = Image.new("RGBA", (x1 - x0, y1 - y0), (190, 150, 40, 255))
    img.paste(faixa, (x0, y0))
    img.save(caminho)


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

        logo = pasta / "skins" / LOGO
        if not logo.exists():
            criar_logo(logo)
            (pasta / "skins" / "nomes.json").write_text(
                json.dumps({LOGO: NOME_LOGO}), "utf-8"
            )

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
