"""
Catalogo das skins: onde ficam, como se chamam e quais imagens
cada estado usa. E o UNICO lugar do codigo que conhece pastas e
nomes de arquivo das skins.

Duas pastas, mesma estrutura:

    assets/skins/<id>/          skins que vem com o MARVIN (vao para
                                o GitHub e para o instalador)
    %USERPROFILE%/.marvin/skins/<id>/
                                skins pessoais deste PC (NUNCA vao
                                para o GitHub nem para o instalador)

Cada skin e uma pasta com um skin.json:

    {
      "nome": "Pedro",                 nome curto ("Tamanho do Pedro")
      "descricao": "gato",             opcional: "MARVIN (gato)"
      "tipo": "personagem",            ou "imagem" (uma imagem so, ex.: logo)
      "pixel_art": true,               opcional (padrao: personagem=sim)
      "estados": {                     caminhos relativos a pasta
        "idle":    ["idle/pedro_idle.png", "idle/pedro_idle_olhos_fechados.png"],
        "yawn":    [...], "alert": [...], "waiting": [...],
        "happy":   [...], "reading": [...], "compact": [...]
      },
      "preview":    [...],             opcional (padrao: os do idle)
      "referencia": "idle/...",        opcional: imagem que mede o tamanho
                                       (padrao: o primeiro do idle)
      "ids_antigos": ["Pedro"],        nomes que a skin ja teve no config
      "ordem": 3                       opcional: posicao na lista (sem ela,
                                       pela data em que a skin chegou)
    }

Estado sem imagem usa o parado (idle). Sem "compact", o modo
compacto fica indisponivel na skin. Para adicionar uma skin nova:
criar a pasta com as imagens e o skin.json. Nada mais.

Formatos antigos continuam funcionando (e somem da lista quando
uma skin nova os declara em "ids_antigos"):
  - .marvin/skins/<nome>.png           (imagem unica)
  - .marvin/skins/<nome>/idle/01.png   (pastas com 01.png, 02.png...)
  - .marvin/skins/nomes.json           ({"arquivo.png": "Nome"})
"""

import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

logger = logging.getLogger("marvin.skins")

RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]
PASTA_PADRAO = RAIZ_DO_PROJETO / "assets" / "skins"
PASTA_PESSOAL = Path.home() / ".marvin" / "skins"

SKIN_PADRAO = "marvin"
MANIFESTO = "skin.json"

ESTADOS = ("idle", "yawn", "alert", "waiting", "happy", "reading", "compact")

# Layout antigo de pasta (01.png, 02.png...) -> estados.
_ARQUIVOS_ANTIGOS = {
    "idle": ("01.png", "02.png"),
    "yawn": ("01.png", "02.png"),
    "alert": ("01.png", "02.png"),
    "waiting": ("01.png", "02.png", "03.png"),
    "happy": ("01.png",),
    "reading": ("01.png", "02.png"),
    "compact": ("01.png", "02.png", "03.png"),
}


@dataclass
class Skin:
    id: str
    nome: str
    pasta: Path
    tipo: str = "personagem"
    pixel_art: bool = True
    descricao: str = ""
    estados: dict = field(default_factory=dict)
    preview: list = field(default_factory=list)
    referencia: Path = None
    ids_antigos: list = field(default_factory=list)
    embutida: bool = False
    ordem: float = float("inf")

    @property
    def rotulo(self):
        """Nome na tela de troca: "MARVIN (gato)", "Pedro"."""
        return f"{self.nome} ({self.descricao})" if self.descricao else self.nome

    @property
    def tem_compacto(self):
        return bool(self.estados.get("compact"))

    @property
    def imagem_unica(self):
        return self.tipo == "imagem"

    def imagens(self, estado):
        """Arquivos do estado; sem imagem propria, os do parado."""
        if self.imagem_unica and estado != "compact":
            return list(self.estados.get("idle", []))[:1]
        return list(self.estados.get(estado) or [])

    def todas_as_imagens(self):
        vistas = []
        for estado in ESTADOS:
            for arquivo in self.estados.get(estado, []):
                if arquivo not in vistas:
                    vistas.append(arquivo)
        return vistas


# ------------------------------------------------------------------
# Leitura das pastas
# ------------------------------------------------------------------

def _ler_json(arquivo):
    try:
        with open(arquivo, encoding="utf-8-sig") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def _skin_do_manifesto(pasta, embutida):
    dados = _ler_json(pasta / MANIFESTO)
    if dados is None:
        logger.warning("skin.json invalido em %s", pasta)
        return None

    tipo = "imagem" if dados.get("tipo") == "imagem" else "personagem"

    estados = {}
    for estado, arquivos in (dados.get("estados") or {}).items():
        if estado not in ESTADOS:
            continue
        if isinstance(arquivos, str):
            arquivos = [arquivos]
        existentes = []
        for nome in arquivos or []:
            caminho = (pasta / str(nome)).resolve()
            # nada fora da pasta da skin
            if pasta.resolve() not in caminho.parents:
                continue
            if caminho.is_file():
                existentes.append(caminho)
            else:
                logger.warning("Skin %s: imagem nao encontrada: %s", pasta.name, nome)
        if existentes:
            estados[estado] = existentes

    if not estados.get("idle"):
        logger.warning("Skin %s sem imagem de idle; ignorada.", pasta.name)
        return None

    preview = [
        (pasta / str(p)).resolve()
        for p in (dados.get("preview") or [])
        if (pasta / str(p)).is_file()
    ]
    referencia = dados.get("referencia")
    referencia = (pasta / referencia).resolve() if referencia else None
    if referencia is not None and not referencia.is_file():
        referencia = None

    return Skin(
        # id sempre em minusculas, sem espaco/acento: no Windows
        # "Pedro" e "pedro" sao a mesma pasta.
        id=id_para(pasta.name),
        nome=str(dados.get("nome") or pasta.name).strip() or pasta.name,
        pasta=pasta,
        tipo=tipo,
        pixel_art=bool(dados.get("pixel_art", tipo == "personagem")),
        descricao=str(dados.get("descricao") or "").strip(),
        estados=estados,
        preview=preview or estados["idle"][:2],
        referencia=referencia or estados["idle"][0],
        ids_antigos=[str(i) for i in (dados.get("ids_antigos") or [])],
        embutida=embutida,
        ordem=_numero(dados.get("ordem")),
    )


def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return float("inf")


def _skin_antiga(item, nomes):
    """Formatos antigos de .marvin/skins (sem skin.json)."""
    if item.is_file() and item.suffix.lower() == ".png":
        return Skin(
            id=item.name, nome=nomes.get(item.name, item.stem), pasta=item.parent,
            tipo="imagem", pixel_art=False, estados={"idle": [item]},
            preview=[item], referencia=item,
        )

    if item.is_dir() and (item / "idle" / "01.png").is_file():
        estados = {}
        for estado, arquivos in _ARQUIVOS_ANTIGOS.items():
            existentes = [item / estado / a for a in arquivos if (item / estado / a).is_file()]
            if existentes:
                estados[estado] = existentes
        return Skin(
            id=item.name, nome=nomes.get(item.name, item.name), pasta=item,
            estados=estados, preview=estados["idle"][:2], referencia=estados["idle"][0],
        )

    return None


def _ordem_de_chegada(item):
    """Data em que a skin foi adicionada (criacao no Windows)."""
    try:
        info = item.stat()
        quando = getattr(info, "st_birthtime", None) or info.st_mtime
    except OSError:
        quando = 0.0
    return (quando, item.name.lower())


def _skins_da_pasta(pasta, embutida):
    pasta = Path(pasta)
    try:
        itens = sorted(pasta.iterdir(), key=_ordem_de_chegada)
    except OSError:
        return []

    nomes = {}
    if not embutida:
        dados = _ler_json(pasta / "nomes.json") or {}
        nomes = {str(k): str(v).strip() for k, v in dados.items() if str(v).strip()}

    skins = []
    for item in itens:
        if item.is_dir() and (item / MANIFESTO).is_file():
            skin = _skin_do_manifesto(item, embutida)
        elif not embutida:
            skin = _skin_antiga(item, nomes)
        else:
            skin = None
        if skin is not None:
            skins.append(skin)

    # "ordem" do skin.json primeiro; depois, ordem de chegada
    # (o sort e estavel).
    skins.sort(key=lambda s: s.ordem)
    return skins


def todas_as_skins(pasta_pessoal=None, pasta_padrao=None):
    """
    Skins disponiveis: o MARVIN primeiro, depois as que vem com o
    app e as pessoais na ordem em que foram adicionadas.
    """
    embutidas = _skins_da_pasta(pasta_padrao or PASTA_PADRAO, True)
    pessoais = _skins_da_pasta(pasta_pessoal or PASTA_PESSOAL, False)

    embutidas.sort(key=lambda s: s.id != SKIN_PADRAO)

    vistas = {s.id for s in embutidas}
    antigos = {i for s in embutidas + pessoais for i in s.ids_antigos}

    resultado = list(embutidas)
    for skin in pessoais:
        # skin pessoal com o mesmo id de uma do app, ou formato
        # antigo que uma skin nova ja substitui: fica de fora
        if skin.id in vistas or (not (skin.pasta / MANIFESTO).exists() and skin.id in antigos):
            continue
        vistas.add(skin.id)
        resultado.append(skin)
    return resultado


def achar_skin(skin_id, skins=None):
    """Skin pelo id atual ou por um nome antigo; None se nao existe."""
    skins = skins if skins is not None else todas_as_skins()
    for skin in skins:
        if skin.id == skin_id:
            return skin
    for skin in skins:
        if skin_id in skin.ids_antigos:
            return skin
    return None


def skin_padrao(skins=None):
    skin = achar_skin(SKIN_PADRAO, skins)
    if skin is None:
        raise FileNotFoundError(PASTA_PADRAO / SKIN_PADRAO / MANIFESTO)
    return skin


def skin_em_uso(cfg, skins=None):
    """A skin do config (ou o MARVIN, se ela nao existe mais)."""
    skins = skins if skins is not None else todas_as_skins()
    pedida = cfg.get("skin") or cfg.get("personagem") or SKIN_PADRAO
    return achar_skin(pedida, skins) or skin_padrao(skins)


def skin_configurada(cfg):
    """Id da skin em uso."""
    return skin_em_uso(cfg).id


def nome_curto_da_skin(skin_id):
    skin = achar_skin(skin_id)
    return skin.nome if skin else skin_padrao().nome


def skin_tem_compacto(skin_id):
    skin = achar_skin(skin_id)
    return bool(skin and skin.tem_compacto)


def lista_skins():
    """[(id, rotulo)] para a janela de troca."""
    return [(s.id, s.rotulo) for s in todas_as_skins()]


# ------------------------------------------------------------------
# Config: skin escolhida e tamanho de cada skin
# ------------------------------------------------------------------

def tamanho_da_skin(cfg, skin_id):
    """Tamanho (%) salvo para essa skin; sem registro, o atual."""
    tamanhos = cfg.get("tamanhos_por_skin") or {}
    return tamanhos.get(skin_id, cfg.get("tamanho_normal", 90))


def guardar_tamanho_da_skin(cfg):
    """Registra o tamanho atual como o tamanho da skin em uso."""
    tamanhos = dict(cfg.get("tamanhos_por_skin") or {})
    tamanhos[skin_configurada(cfg)] = cfg.get("tamanho_normal", 90)
    cfg["tamanhos_por_skin"] = tamanhos


def escolher_skin(cfg, skin_id):
    """
    Troca a skin no config. Cada skin tem o proprio tamanho: o da
    que sai fica guardado e o da que entra volta (na primeira vez,
    ela comeca com o tamanho atual).
    """
    guardar_tamanho_da_skin(cfg)
    cfg["skin"] = skin_id
    cfg.pop("personagem", None)
    cfg["tamanho_normal"] = tamanho_da_skin(cfg, skin_id)


def migrar_config(cfg, skins=None):
    """
    Atualiza ids antigos no config ("gato" -> "marvin",
    "Pedro" -> "pedro"...), inclusive os tamanhos guardados.
    Retorna True se mudou algo.
    """
    skins = skins if skins is not None else todas_as_skins()
    mudou = False

    pedida = cfg.get("skin") or cfg.get("personagem") or SKIN_PADRAO
    skin = achar_skin(pedida, skins)
    novo = skin.id if skin else SKIN_PADRAO
    if cfg.get("skin") != novo or "personagem" in cfg:
        cfg["skin"] = novo
        cfg.pop("personagem", None)
        mudou = True

    tamanhos = cfg.get("tamanhos_por_skin") or {}
    novos = {}
    for antigo, valor in tamanhos.items():
        destino = achar_skin(antigo, skins)
        chave = destino.id if destino else antigo
        if chave not in novos or antigo == chave:
            novos[chave] = valor
    if novos != tamanhos:
        cfg["tamanhos_por_skin"] = novos
        mudou = True

    return mudou


# ------------------------------------------------------------------
# Adicionar skin (botao "Adicionar skin...")
# ------------------------------------------------------------------

def id_para(nome):
    """'Mendes & Cunha 2' -> 'mendes_cunha_2' (minusculas, sem acento)."""
    texto = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto or "skin"


def preparar_skin(origem, pasta=None, nome=None):
    """
    Cria uma skin de imagem unica a partir de um arquivo: pasta
    pessoal <id>/idle/<id>.png + skin.json. A imagem e copiada
    exatamente como e (so vira PNG se vier em outro formato).
    Retorna o id.
    """
    pasta = Path(pasta) if pasta else PASTA_PESSOAL
    origem = Path(origem)
    nome = (nome or origem.stem).strip() or "Skin"

    base = id_para(nome)
    skin_id, n = base, 2
    while (pasta / skin_id).exists() or skin_id == SKIN_PADRAO:
        skin_id = f"{base}_{n}"
        n += 1

    destino = pasta / skin_id / "idle" / f"{skin_id}.png"
    destino.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(origem) as imagem:
        if imagem.format == "PNG":
            destino.write_bytes(origem.read_bytes())
        else:
            imagem.save(destino, "PNG")

    manifesto = {
        "nome": nome,
        "tipo": "imagem",
        "estados": {"idle": [f"idle/{skin_id}.png"]},
    }
    (pasta / skin_id / MANIFESTO).write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2), "utf-8"
    )
    return skin_id
