# Plano e relatório de testes — MARVIN

Data: 04/12/2026 · Versão testada: `main` depois do commit 166081f + correções desta etapa.

## 1. Arquitetura e ferramentas

- **Aplicativo:** Python 3 + Tkinter/CustomTkinter (janelas), Pillow (imagens),
  pystray (ícone da bandeja), SQLite (tarefas). Ponto de entrada: `marvin/main.py`
  (`MarvinCompanion`). Interface em `marvin/ui/`, skins e escala em
  `marvin/sprites.py`, configuração em `marvin/config.py` (`~/.marvin/config.json`).
- **Testes que já existiam:** `pytest` em `tests/` (230 testes de lógica: datas,
  lembretes, banco, manual, parser do B2B…), rodando no GitHub Actions (Windows).
  Não havia teste de interface: cobertura de 19% e 0% nas janelas.
- **Adicionado nesta etapa:**
  - `tests/caixa_preta/`: o MARVIN roda **de verdade** num processo separado,
    com uma pasta de usuário temporária, e o teste só olha o que aparece. Isso
    inclui janelas e posições, textos, o desenho capturado da tela e o
    `config.json`. No Linux ele usa uma tela virtual (xvfb) em várias resoluções;
    no Windows só roda com `MARVIN_TESTES_GUI=1`. Extensões, atalho global e a
    pasta Inicializar ficam desligados no teste.
  - `tests/test_caixa_branca.py`: funções internas, sem abrir janela (roda no CI).
  - `tests/caixa_preta/test_janelas_caixa_branca.py`: eventos da janela de skins
    com Tk real.
  - Cobertura com `coverage`/`pytest-cov`, inclusive dentro do processo do app.

## 2. Plano — cenários

### Caixa-preta (CP)

| ID | Cenário | Como valida |
|----|---------|-------------|
| CP01 | Abre visível, no canto inferior direito, sem erros, em 1024×768, 1280×720, 1366×768, 1600×900 e 1920×1080 | posição da janela, desenho capturado da tela, log |
| CP02 | Clique direito abre **um** painel; clique esquerdo não abre; 2º clique não duplica | janelas abertas e textos |
| CP03 | Com o MARVIN no canto, o painel fica inteiro, do lado esquerdo e afastado da barra de tarefas (5 resoluções) | geometria do painel × área útil |
| CP04 | MARVIN no alto: painel na mesma altura de antes | y do painel = y do MARVIN + 15 |
| CP05 | MARVIN no canto esquerdo: painel abre à direita | geometria |
| CP06 | MARVIN colado no topo: painel não sai da tela | geometria |
| CP07 | Trocar skin pela tela (setas + "Usar esta skin"): aplica, fecha a janela, título vira "Tamanho do LOGO", "Em uso" atualiza, compacto some; Enter/Esc fecham; salvar depois continua funcionando | textos, janelas, config, desenho |
| CP08 | Voltar para o gato: "Tamanho do MARVIN" e o controle de compacto volta | textos |
| CP09 | Mesmo percentual = mesma proporção visual gato × logo em 60/80/100/120% | área do desenho medida na tela |
| CP10 | Tamanho cresce com o percentual (60→120% ≈ 4× a área) | área medida |
| CP11 | Skin, tamanho e opacidade continuam depois de fechar e reabrir | 2 processos com a mesma pasta |
| CP12 | Fechar Configurações sem salvar desfaz a prévia (opacidade) e não grava nada | alpha e config |
| CP13/14 | Skin sem compacto recusa o modo compacto; o gato entra | estado do app |
| CP15 | Skin apagada da pasta → volta para o gato | título e desenho |
| CP16 | `tamanho_normal` inválido no config (`"abc"`, vazio, 500, -3, 85.5) não impede de abrir | app abre, controle na faixa |
| CP17 | `config.json` corrompido → abre com padrões | app abre, sem erros extras |
| CP18 | Posição salva fora da tela (monitor que sumiu / outra resolução) → MARVIN volta para a tela | posição da janela |

| CP19 | Trocar para uma skin de **pasta** (personagem completo): aplica, fecha, "Tamanho do <nome>", compacto disponível | textos, config |
| CP20 | Cada estado usa o desenho certo: parado, manual aberto (leitura), feliz, compacto; quantos quadros cada estado carregou | cor do desenho na tela (boneco de teste com uma cor por estado) |
| CP21 | O desenho do manual (sentado) não aparece fora do manual | cor na tela |
| CP22 | Skin de pasta tem a mesma altura visual do gato em 60/100/120% | altura medida |
| CP23 | Skin de pasta continua depois de reabrir | 2 processos |
| CP24 | Trocar entre as três skins em sequência | textos, janela fecha |
| CP25 | Cada skin guarda o próprio tamanho (trocar e voltar, fechar e reabrir) | valor do controle e config |

### Caixa-branca (CB)

| IDs | Alvo | O que verifica |
|-----|------|----------------|
| CB01–06 | `config.load_cfg/_normalizar/save_cfg` | números sempre válidos e na faixa (texto, vazio, NaN, ∞, bool), posição só inteira, config válido intacto, ida-e-volta, BOM do Bloco de Notas |
| CB07 | `posicao_visivel` | dentro / meio fora / monitor sumido / segundo monitor à esquerda (coordenada negativa) / valores inválidos |
| CB08–12 | `posicao_vertical_do_painel` | 7 alturas de tela × centenas de posições: sempre dentro e com folga; nunca mais baixo que antes; painel maior que a tela; monitor que não começa em 0; caso do canto inferior |
| CB13–21 | Escala das skins (`quadro_imagem_unica`, `referencia_do_gato`, cache, `normal_sprite_size`) | 6 proporções × 5 tamanhos: cabe, centralizado e com a mesma "linha do chão" do gato; razão de área constante; imagem transparente; 1 pixel; referência sem o desenho; cache recarrega quando o arquivo muda |
| CB22–26 | Lista/nome das skins e título do tamanho | ignora arquivos que não são skin, pasta inexistente, `nomes.json` vazio/quebrado, skin desconhecida, opção antiga `personagem` |
| CB27–29 | `MouseInteractionController` | clique parado aciona botão do balão; arrastar move e salva a posição sem "clicar"; tremidinha < 4 px ainda é clique |
| CB30 | `_panel_destroyed` | destruir um widget de dentro do painel não libera um segundo painel |
| CB31 | `_gravar_inicializacao` | só grava o `MARVIN.cmd` quando o conteúdo muda (antivírus) |
| CB32 | Frases padrão | dica não manda usar o botão errado |
| SK01–30 | `tests/test_skins.py` (substitui CB13–26 e CB37–44 depois da reorganização) | catálogo (`skin.json`, formatos antigos, ids antigos, ordem, segurança de caminho), escala padronizada (mesma área visível no mesmo percentual, proporção mantida, pés na mesma linha, mesma escala entre poses, limite da janela), compacto, tamanho por skin |
| CB37–39 | Skin de pasta | aparece uma vez só com o nome da pasta, na ordem; pasta sem `idle/01.png` não é skin; quadro que falta numa pasta não vira aviso no log (no gato, vira) |
| CB40–44 | Ordem e tamanho por skin | skins na ordem em que foram adicionadas (desempate pelo nome); cada skin guarda o próprio tamanho (`escolher_skin`); a opção antiga `personagem` é apagada; `tamanhos_por_skin` inválido é limpo |
| CB33–36 | `TrocarSkinWindow` (Tk real) | fecha **antes** de recarregar; skin em uso só fecha; setas dão a volta; erro ao recarregar não deixa a janela aberta |

## 3. Resultados

Execução final (Linux, Python 3.12, tela virtual):

| Conjunto | Aprovados | Reprovados | Não executados |
|----------|-----------|------------|----------------|
| Testes que já existiam | 229 | 0 | 1 (mutex só existe no Windows) |
| Caixa-branca sem janela (CB01–32) | 101 | 0 | 0 |
| Caixa-branca com Tk (CB33–36) | 4 | 0 | 0 |
| Caixa-preta (CP01–18, com variações) | 32 | 0 | 0 |
| **Total** | **366** | **0** | **1** |

Os mesmos testes de caixa-preta rodados no código **antes** das correções:
13 reprovados (CP03 ×5, CP06, CP16 ×4, CP18 ×3), confirmando os problemas abaixo.

### Cobertura (linhas)

| Módulo | Antes | Depois |
|--------|-------|--------|
| `marvin/sprites.py` (skins/escala) | 57% | 90% |
| `marvin/ui/skins.py` (trocar skin) | 0% | 84% |
| `marvin/config.py` | 81% | 88% |
| `marvin/mouse_interaction.py` | 0% | 80% |
| `marvin/ui/settings.py` | 0% | 66% |
| `marvin/ui/interaction_panel.py` | 0% | 61% |
| `marvin/main.py` | 0% | 50% |
| **Projeto todo** | **19%** | **42%** |

## 4. Problemas encontrados e correções

| # | Problema | Gravidade | Correção |
|---|----------|-----------|----------|
| 1 | Painel do clique abria colado na barra de tarefas quando o MARVIN está no canto de baixo (pedido) | média | `posicao_vertical_do_painel`: mesma regra de antes, mas com folga de 6% da altura útil da tela (16–72 px) em cima e embaixo; horizontal e posição do MARVIN intactos |
| 2 | `tamanho_normal`/`tamanho_compacto` inválido no `config.json` (texto, vazio) **impedia o MARVIN de abrir**; fora da faixa (500, -3) mostrava o controle errado | alta | `config._normalizar`: números voltam para a faixa válida ao carregar (também NaN/∞/bool e posição) |
| 3 | Posição salva fora da tela (outro monitor/resolução) deixava o MARVIN **invisível** | alta | `posicao_visivel` + `areas_dos_monitores`: se menos da metade aparece em algum monitor, volta para o canto; funciona com vários monitores |
| 4 | Skin de imagem alta (retrato) encostava no chão do quadro, sem a margem do gato | baixa | escala limitada pela altura menos a "linha do chão" |
| 5 | Destruir qualquer widget de dentro do painel marcava o painel como fechado (permitiria abrir dois) | baixa (latente) | `_panel_destroyed` só conta o fechamento da própria janela |
| 6 | Frase padrão "Clique com botão esquerdo para o menu" — o menu abre com o **direito** | baixa | frase removida dos padrões (configs existentes não mudam) |

### Atualização: skin de pasta (personagem completo)

Depois desta etapa entraram CP19–25 e CB37–44: **381 aprovados, 0 reprovados,
1 não executado** (o mutex que só existe no Windows).

Também mudou: as skins aparecem na ordem em que foram adicionadas, e cada skin
tem o próprio tamanho (`tamanhos_por_skin` no config; na primeira vez, uma skin
começa com o tamanho atual).

Mapa usado para um personagem completo (mesmas pastas do gato em `assets/marvin`):

| Pasta | Quando aparece | Mecanismo que já existia |
|-------|----------------|--------------------------|
| `idle/01.png` | parado (padrão) | idle |
| `idle/02.png` | piscada rápida | piscar do idle |
| `yawn/01.png`, `yawn/02.png` | de vez em quando, parado | "bocejo" (variação do idle) |
| `happy/01.png` | "Configurações salvas!", skin trocada… | estado feliz |
| `alert/01.png`, `waiting/01.png` | lembrete chegando / esperando | alerta e espera |
| `reading/01.png` | enquanto o manual está aberto | leitura do manual |
| `compact/01.png` | modo compacto | modo compacto |

Estado sem desenho usa o parado. Com menos quadros que o gato, o estado usa os
que tem.

### Atualização: reorganização das skins (05/12)

- Skins em pastas com `skin.json` (`assets/skins/<id>/` no app, `~/.marvin/skins/<id>/` no PC).
- Escala única para todas as skins (`marvin/skins/escala.py`): no mesmo percentual,
  a parte visível de qualquer skin ocupa a mesma área que o MARVIN.
- Novos: SK01–30, CP22 (área igual + pés na mesma linha), CP26 (migração do config
  e das pastas antigas). Medido na tela, com as skins reais, em 60/80/100/120%:
  MARVIN 1,00 · Pedro 0,96–0,99 · Leandro 0,90–0,91 · MCA 0,83–0,84 (logo largo,
  limitado pela largura da janela). A diferença do Pedro e do Leandro na tela vem do
  contorno preto, que a medição pela foto da tela confunde com o fundo; pela imagem
  (canal alfa) a área é igual (SK15).

## 5. Pontos de atenção

- **Teste no Windows real:** a caixa-preta roda em tela virtual Linux. Com
  `MARVIN_TESTES_GUI=1` ela roda no Windows, mas não foi executada lá nesta etapa.
  A detecção de vários monitores (`EnumDisplayMonitors`) só existe no Windows e tem
  plano B (área de todos os monitores).
- **Opacidade:** no Linux a transparência depende do gerenciador de janelas, por
  isso o CP11 só confere o alpha da janela no Windows (o valor salvo é conferido sempre).
- **Logos muito largos:** um logo bem mais largo que alto (ex.: 2,4:1) fica
  limitado pela largura do espaço do gato. A proporção entre os tamanhos é mantida,
  mas a área fica em torno de 65–80% da área do gato.
- **Sem cobertura:** janelas do manual (`janela.py`, `editor.py`), tarefas,
  adiar, histórico e a extensão do Telegram continuam sem teste de interface.
- **Código parado/sobrando** (não alterado, para não mexer no que funciona):
  imports sem uso em `main.py`, `home.py`, `interaction_panel.py`,
  `away_summary.py`; variáveis sem uso em `home.py`, `task_list.py` e
  `notifications_history.py`; `MONITORINFO` repetido em 3 arquivos.
- Cada clique simples no MARVIN regrava o `config.json` (posição), mesmo sem
  arrastar. Não é erro, mas é escrita desnecessária no disco.

## 6. Sugestões

1. Ligar a caixa-preta no GitHub Actions (o runner Windows tem tela):
   `MARVIN_TESTES_GUI=1` num passo separado.
2. Juntar as cópias de "achar o monitor" (`main.py`, `compact_mode.py`,
   `interaction_panel.py`, `window_position.py`) numa função só.
3. Estender o executor da caixa-preta às janelas do manual e de tarefas.
4. Só gravar a posição quando o MARVIN realmente foi arrastado.
5. Rodar `pyflakes` no CI para pegar imports e variáveis sem uso.

## Como rodar

```powershell
pip install -r requirements-dev.txt
python -m pytest                                   # lógica + caixa-branca
$env:MARVIN_TESTES_GUI = "1"; python -m pytest tests/caixa_preta   # abre janelas
python -m pytest --cov=marvin --cov=extensions     # cobertura
```
