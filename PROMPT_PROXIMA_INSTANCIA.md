# Prompt para a próxima instância (atualizado em 03/12/2026)

## ESTADO (03/12/2026, madrugada): relevo do Corcovado instalado, falta o teste em jogo
- **Feito (o usuário dormiu e pediu para adiantar):** relevo visual da Zona Sul no Viewpoint (Etapa 2.7, D-26/D-27). Pedido dele: "ver o Corcovado como morro". Mapa `rsb_rio_piloto` gerado (APROVADO) e instalado com o relevo; addon `rsb_relevo` instalado em `Zomboid\mods\rsb_relevo`.
- **Como funciona:** o Viewpoint 0.1.7 só monta relevo para o Muldraugh e lê a grade a partir do quadrado (0, 0) do mundo (K52). O addon (Java, ZombieBuddy, tudo por reflexão) entrega a nossa grade (`Relief.loaded`) só no nosso mundo (nome da pasta do mapa no arquivo) e desloca as leituras: `Field.metresAt/waterAt` (x - x0), `ReliefData.node` (/4), `blockError` (/64), `top/low` (/256), e o uniforme `uReliefCamera` depois de `FarRelief.apply`. Testado fora do jogo com o Java do jogo (`jre64`) e o Viewpoint.jar: alturas e nomes da reflexão certos (harness no scratchpad, não guardado; refazer se precisar: ler o .bin, `Field.of`, `ReliefData(...)`, `metresAt`).
- **Arquivo de alturas:** `scripts/gerador/relevo.py` (pipeline: `relevo()` na instalação). 1:10 = metros reais / 10 / (0,5 × 0,82). Prédios em patamar quando o desnível é pequeno (K54: prédios achados pelas peças), mirante do Cristo plano (704 m) com encosta em cone (ENCOSTA = 1,0), bordas descendo até o mar (BORDA = 16 pontos). Prévias 3D no Blender: `scripts/blender/previa_relevo.py` (figuras em `saida/relevo/`).
- **1ª tentativa em jogo (03/12/2026, 13h):** o Viewpoint parou na tela de carregamento com IllegalAccessError (K56): o ZombieBuddy copia o corpo dos `@Patch` para dentro das classes do Viewpoint, e os membros da `Relevo` que eles usavam não eram `public`. Corrigido; `addon_relevo.py` agora confere isso no bytecode; addon reinstalado (o ZombieBuddy pede a aprovação de novo).
- **Próximo:** o usuário joga `TESTE_RELEVO_CRISTO.md` (aceitar o `RSB_Relevo.jar` na janela do ZombieBuddy). Depois: `conferente-mapa` lê o `console.txt` (`[RSB Relevo]`, `ZombieBuddy`). Se o relevo aparecer no lugar errado ou deslocado, conferir primeiro o `uReliefCamera` (sinal) e o `IsoWorld.getMap()` (nome da pasta). Ajustes prováveis: forma do Corcovado (cone), Pão de Açúcar fino (DEM + 1,5× de exagero vertical), escala 1:10 × 1:15 (Height). Depois: D-30 (trajeto do Pão de Açúcar).

## ESTADO (03/12/2026, noite): Cristo no mapa, falta o teste T5c
- **T5c, 1ª parte (03/12/2026, madrugada):** o usuário viu o Cristo em 3D no Viewpoint, inteiro, sem emendas, de frente para o leste (print do jogador a leste do mirante). O jogo caía ao ligar o Viewpoint: era o DLSS com o driver da NVIDIA (J5), desligado. Ponto a melhorar: o pedestal sai branco e chapado no 3D (textura de um pedaço só). Falta ver o isométrico e o pedestal sólido.
- **Feito (Rio piloto gerado, APROVADO e INSTALADO em 03/12/2026, noite):** Cristo repartido em 93 peças de 1 tile × 1 andar (K50): `scripts/blender/marco_pecas.py -- kits/modelos3d/rsb_cristo.obj <textura 1024 do Tripo> saida/marcos/cristo/pecas rsb_cristo E` e depois `python -I -X utf8 scripts/gerador/marco_folha.py saida/marcos/cristo/pecas kits/modelos3d/rsb_cristo.png rsb_cristo_01 rsb_marcos` (Python do `.venv` do KnoxMap). Saem a folha `kits/tiles/rsb_cristo_01` e o pacote `kits/viewpoint/rsb_marcos`. `"modelo": "rsb_cristo_01"` no marco do kit; `marcos.py` carimba as peças nos andares 0 a 5; o pipeline instala o pacote e o `RSB_Viewpoint.lua`. Figura: `saida/marcos/cristo_no_mirante.png`.
- Real USA baixado pelo usuário (`steamapps\workshop\content\108600\3829712469`): faz igual (Estátua da Liberdade em peças `rusa_liberty_01_<n>`, registro em Lua com `Viewpoint.ModelPacks.register`). Bom lugar para ver como ele resolve outros marcos.
- **Próximo:** teste T5c: teleporte TESTE "mirante do Cristo", ver a estátua no isométrico (tamanho, frente para o leste, sem emendas) e no Viewpoint (3D inteiro, sem buracos); depois `conferente-mapa` lê o `console.txt` (procurar "rsb_cristo", "Viewpoint", "[RSB]").

## ESTADO (03/12/2026): Etapa 2.4 (marcos) começou pelo Cristo
- Escolha do usuário: marcos agora, começando pelo Cristo; o 2º teste em jogo e o teste do Cristo ficam para quando houver relevo e Viewpoint.
- **Feito (Rio piloto gerado e APROVADO, não instalado):** mirante de 15 × 15 no topo do Corcovado (`scripts/gerador/marcos.py`, chamado pelo pipeline depois de compilar; `"marcos"` no `kits/cidades/rio_piloto.json`; regra `marcos` no conferidor). Acesso: Estrada das Paineiras (`"vias_extras"` com `"pontos"`, tipo `service`) do Túnel Rebouças até um estacionamento de 20 vagas desenhado pelo `marcos.py` (o do KnoxMap saía pequeno e com os batentes na boca da vaga; D-51: marcos com destaque, acima da escala); dali **trilha de terra** de 2 tiles em zigue-zague até a entrada (`"trilha"` no marco). Sem carro até o topo (decisão do usuário, 03/12/2026). K48 (prédios entortados pelo KnoxMap: agora andam inteiros, troca do `octilinear._carry` no `knoxmap_pipeline.py`) e K49 (rua fina não existe no modo 2: carimbar). 3 pontos TESTE novos (18 ao todo).
- Ferramentas: Blender 4.5.17 LTS portátil em `ferramentas\blender\blender-4.5.17-windows-x64\blender.exe`; Viewpoint 0.1.7 instalado em `C:\Program Files (x86)\Steam\steamapps\workshop\content\108600\3809306528\mods\Viewpoint\` (pacote 3D: `media/modelpacks/<pasta>/pack.properties` com `model.<nome>=<arquivo.obj>` e `bind.<sprite>=<modelo>,graus,x,y,z,escala`; registrar em Lua com `Viewpoint.ModelPacks.register` no `OnGameBoot`; .obj com Z para cima, 1.0 = 1 tile; `require=\Viewpoint` no mod.info). Exemplo completo: `C:\Users\yanbe\Zomboid\Workshop\ViewpointLivingProps`.
- **Cristo do Tripo recebido e preparado (03/12/2026):** `scripts/blender/preparar_cristo.py` → `kits/viewpoint/rsb_marcos/rsb_cristo.obj/.mtl/.png` (11 tiles de braços, 13,07 de altura, pedestal novo 4 × 4, 8.036 triângulos). Vistas: `saida/marcos/cristo/medida_pronto/vistas.png`. Medir qualquer modelo: `scripts/blender/medir_modelo.py`.
- **Próximo:** sprite isométrico com o filtro D-46, peça `rsb_cristo_01`, pacote do Viewpoint no nosso mod (sem mexer em mods de outros), teste T5c. Candelária: ilha reservada na Av. Presidente Vargas. Pão de Açúcar: D-30 (Etapa 2.7).
- Para olhar o mapa sem o jogo: `saida/rio_piloto/conferencia/relatorio.html` (pontos TESTE 16 a 18 são o Corcovado).

## ESTADO (02/12/2026): 2º teste em jogo ainda não jogado; relatório em página e tamanho do T6 feitos
- O usuário ainda não jogou o `TESTE_RIO_PILOTO.md` (o `console.txt` era de antes da instalação de 29/11). O mapa instalado continua o mesmo.
- **D-50, 2ª parte (feita):** `RSB.bat gerar|conferir <mapa>` agora também roda `scripts/figuras_teste.py` (figura de cada ponto do grupo TESTE, do compilado) e `scripts/pagina_conferencia.py` (página `saida/<mapa>/conferencia/relatorio.html` com laudo e figuras). Mostre essa página ao usuário antes de pedir teste em jogo. Publicar como link do claude.ai foi bloqueado pelo app: mande o arquivo.
- **T6, tamanho (feito):** `scripts/t6_tamanho.py` → `saida/t6/t6_tamanho.json`. Célula cheia de chão ~0,88 MB, toda urbana ~1,7 MB, comprimida 9%. RJ 0,3–1,5 GB; Sudeste 1,7–12,5 GB; jogo base 4,0 GB. Falta: **T6b** (célula só em parte preenchida: o jogo aceita?), desempenho em jogo junto com o 2º teste (U29), refazer com o Kit Brasil.
- Próximo: o usuário jogar o 2º teste (com a página aberta); `conferente-mapa` ler o `console.txt`; juntar o ramo ao `main` com o OK dele; depois T6b e o teste automático dentro do jogo (D-50, 3ª parte).
- No PowerShell, `.\RSB.bat ...` (K46).

## ESTADO: correções do 1º teste feitas e instaladas; falta o 2º teste em jogo
- **D-50 (novo):** `RSB.bat gerar|conferir|instalar <mapa>` (na pasta do projeto) faz tudo e roda o conferidor automático `scripts/conferir_mapa.py`; o `instalar` recusa com o jogo aberto, conferência reprovada ou compilado diferente do conferido. Ponto do Forte corrigido (U51) e reinstalado com `RSB.bat instalar rio_piloto` (29/11/2026). Próximas partes da automação (combinadas, ainda não feitas): relatório em página com as figuras dos pontos TESTE e teste automático dentro do jogo (mod de debug que percorre os pontos e mede a travada, U29).
- Feito e conferido (laudo + script): U41 (entrada de asfalto do estacionamento das delegacias até a pista, `scripts/gerador/saidas.py`, chamado pelo pipeline com `saidasEstacionamento`), U45 (cores das quadras (237,19,x)), U46 (`semFaixasPedestre`), U47 (passada 1b de lojas copiadas no `cidade.py` + zona 3 tiles maior no `kit_lojas.py`: 28 de 28 plantas usadas), U48 + D-49 (`"reservas"` no kit `rio_piloto.json` e `BORDA_AGUA`), U50 (quadras longe do calçadão). Detalhes em `PROBLEMAS_CONHECIDOS.md`.
- Mapa compilado em `ferramentas/knoxmap-1.8.7.2/output/rsb_rio_piloto` (sem instalar); teleporte já gerado em `saida/teleporte` (grupo TESTE novo). Figuras em `saida/rio_piloto/conferencia_2o_teste/`.
- **Instalado em 29/11/2026 (23:41), com o jogo fechado e o OK do usuário** (mod `rsb_rio_piloto`, teleporte novo, satélite; arquivos do mapa iguais aos conferidos). Próximo: o usuário joga o `TESTE_RIO_PILOTO.md` (anota horário e tempo de cada travada, U29) e o `conferente-mapa` lê o `console.txt`. Para reinstalar: de dentro de `ferramentas\knoxmap-1.8.7.2`, `.venv\Scripts\python -I -X utf8 ..\..\scripts\knoxmap_pipeline.py . ..\..\scripts\testes\rio_piloto.json --so-instalar` (K44).
io_piloto.json --so-instalar` (rodar de dentro da pasta do KnoxMap, como nas outras vezes). Depois o usuário joga o `TESTE_RIO_PILOTO.md` (anota horário e tempo de cada travada, U29) e o `conferente-mapa` lê o `console.txt`.
- Ideias que ficaram para depois: reservar os outros marcos do D-49 no Rio piloto (Forte do Leme, Forte de São João, Aterro do Flamengo, Museu da República etc.; a lista sai dos dados e é mostrada ao usuário antes); faixas de pedestre próprias só nos cruzamentos reais (Kit Brasil, se o usuário quiser).

---

## (FEITO em 29/11/2026, noite) Tarefa anterior: corrigir o que o 1º teste no PC potente achou
O usuário jogou o Rio piloto (jogo 42.22.2) e aprovou a correção de tudo. Detalhes e causas em `PROBLEMAS_CONHECIDOS.md` (U45 a U49, U41, U29) e a lista em ordem no plano ("Próxima sessão: correções do 1º teste no PC potente"). Decisão nova: **D-49** (fortes, museus e parques ambientais são marcos, com área reservada; o Forte de Copacabana não sai do mapa).
1. **U45, redes de vôlei nas calçadas:** `scripts/gerador/praia_quadras.py` usa as cores (12,41,200)–(12,41,209); o KnoxMap usa 200–203 para bancos. Escolher cores livres (conferir `ferramentas/knoxmap-1.8.7.2/generator/pz_colors.py` e o `Rules.txt` das ferramentas) e apagar as regras antigas "RSB praia".
2. **U46, faixas de pedestre fora do lugar:** desligar no `scripts/knoxmap_pipeline.py` trocando `generator.rendering.roads.paint_crossings` (o `roads.py` importa o nome; troque no módulo `roads`, ver K42).
3. **U47, lojas copiadas não usadas:** o KnoxMap só usa a planta se ela couber inteira no lote, sem girar (`knoxbuild/presets.py: fitting`). Em `scripts/gerador/cidade.py`, dar às lojas com cópia (`kits/lojas/lojas.json`) um lote do tamanho da planta e virado para a rua, como já se faz com delegacia e quartel (`rsb_copia`). Tamanhos: mercado_52_8 11×14, farmacia_pharmahug 14×19, RSB Farmacia N/S 8×12. Relatório: quantas plantas foram usadas (comparar o `.tbx` do prédio com o do preset).
4. **U41, delegacias sem saída:** deixar livre a faixa da saída do estacionamento até a rua (nenhum lote na frente) e ligar com rampa/concreto.
5. **U48 + D-49, Arpoador:** reservar no gerador a Pedra do Arpoador e o Parque Garota de Ipanema (parque/rocha) e a área do Forte de Copacabana (marco futuro), e a regra "nenhum lote encostado na água sem praia, calçada, parque ou marco no meio". Coordenadas do jogo: Pedra (69687, 66299), Forte (69724, 66278), posto Shell (69684, 66272).
6. **Quadras de vôlei cortadas por calçada:** conferir `afastar_quadras()` em `cidade.py`.
Depois: gerar (`cidade.py` + `knoxmap_pipeline.py --sem-instalar`), laudo do `conferente-mapa`, mostrar as figuras ao usuário e, com o OK dele e o jogo fechado (J4), instalar com o teleporte (pontos novos no grupo TESTE de `kits/marcos/teleporte.json`, gerar com `teleporte_debug.py` ANTES de instalar). Atualizar `TESTE_RIO_PILOTO.md` com o novo teste (inclui os eventos U43 e D-40 que faltaram; pedir ao usuário o horário de cada teleporte e o tempo de cada travada, U29). Registrar tudo no plano e nos problemas; commit e push no ramo.

## Novo em 29/11/2026 (PC potente, 1ª sessão)
Siga o "Roteiro do arquiteto" no `AGENTS.md` e use os subagentes de `.claude/agents/`. Leia D-48 e, em `PROBLEMAS_CONHECIDOS.md`, A10 e K41 a K43.
- **Máquina:** PC potente (Ryzen 7 5700X3D). Projeto em `C:\Users\yanbe\Zomboid\RealSudesteBrasil\`, ramo `claude/knoxmap-1872-pc-potente` (enviado ao GitHub, **não juntado ao `main`**: perguntar ao usuário). GitHub CLI logado na conta `yanbernardo`.
- **KnoxMap 1.8.7.2** (D-48) em `ferramentas\knoxmap-1.8.7.2\`, `.venv` com Python 3.12.
- **Dados neste PC:** `dados/ibge/` (áreas urbanizadas, municípios do RJ, localidades 2022, população 2022), `dados/osm_rj/`, `dados/osm_rio_piloto/`, `dados/geofabrik/sudeste-latest.osm.pbf` (825 MB, MD5 conferido; ainda não usado pelo KnoxMap). Internet sem limite.
- **Rio piloto instalado em 29/11** (jogo fechado) com o teleporte e **jogado** pelo usuário no mesmo dia (resultado no `TESTE_RIO_PILOTO.md` e no Registro do plano). Aprovados e que podem sair do grupo TESTE do teleporte: quartéis copiados, calçadão (3 pontos), praias de Flamengo, Botafogo e Vermelha, orla sem casas (3 pontos), Leblon emendado, Santa Clara e túnel Zuzu Angel.
- **Jogo atualizado para a 42.22.2** (D-12): setup do KnoxMap rodado de novo sem erro. O "crash" do teste foi do jogo (U49).
- **Repositório público** no GitHub, mas o plano diz privado (D-25): perguntar ao usuário se muda.
- Próximo grande passo: T6 (tamanho e desempenho, RJ inteiro) agora que o PC potente está pronto.

## Novo desde 08/11/2026 (sessão "Etapa 2.2 – zonas de estrada nas diagonais")
Leia também `KIT_BRASIL_LISTA.md` e, em `PROBLEMAS_CONHECIDOS.md`, K37 a K40, U43 e U44; decisão nova D-45.
- **Instalado no Rio piloto, sem teste em jogo:** zonas de estrada nas avenidas diagonais (U43); calçadão de Copacabana em pedra portuguesa (D-45; grupo TESTE do teleporte: "Calcadao de Copacabana - meio / troca de direcao / perto do Leme"); Kit Brasil (404 peças, 11 folhas). Ao testar: jogo novo, só o mod `rsb_rio_piloto` ativo.
- **Kit Brasil:** folhas em `kits/tiles/` (cada uma com `.json`: peças, propriedades, entradas do BuildingEd e grupos de móveis). Geradores: `calcadao.py`, `kit_favela.py` (paredes limpas e desgastadas, pisos, escadas), `kit_laje.py` (lajes, muretas, objetos), `kit_muros.py`, `kit_desgaste.py` (sujeira que sai com limpeza: nome com "overlay_grime"; desgaste fixo), texturas em `texturas_favela.py`. `kit_tiles.py` empacota tudo e registra no BuildingEd (Kit Brasil primeiro nas listas e em grupos de móveis "Kit Brasil - ..."; cópia original dos arquivos de config em `.antes_rsb`). O pipeline empacota e instala sozinho quando o config tem `"calcadao"`.
- **Pedidos do usuário a lembrar:** favela tem laje plana (não fazer telha inclinada para favela); evitar desenhos grandes que repetem em todo tile (usar peças avulsas ou variações, K39); ele escolhe a ordem dos grupos do Kit Brasil; o lugar da assinatura do KnoxMap é escolha dele (D-37).
- **Próximos passos:** o usuário testar em jogo o que está instalado; escolher o próximo grupo do Kit Brasil; escolher o lugar da assinatura; teste do Viewpoint (T5a) com as peças novas, só com autorização.

---

## Texto anterior (08/11/2026)

Leia primeiro `AGENTS.md`, `PLANO_BRASIL_ZOMBOID.md` (as decisões D-41 a D-44 são as mais novas) e `PROBLEMAS_CONHECIDOS.md` (U18 a U42, J4, K35, K36).

Regras de trabalho: o usuário não programa; explique em português simples. **Feche o jogo antes de instalar o mapa** (J4: instalar com o jogo aberto quebra o mapa). Só instale quando ele pedir; use `--sem-instalar` do `knoxmap_pipeline.py` para compilar sem instalar. Todo local novo a testar entra no grupo TESTE do teleporte debug (`kits/marcos/teleporte.json`) até o OK dele.

## Kit Brasil e construções (09/11/2026, fim da semana; o usuário volta na sexta)
- Ramo `claude/kit-brasil-construcoes-4e4308`, enviado ao GitHub, **não juntado ao `main`**: perguntar ao usuário se junta.
- Feito: 21 folhas do Kit Brasil (tabela em "Etapa 5" no plano), guia com editor do KnoxMap x BuildingEd, ordem de prioridade e regra de nomes (`GUIA_CONSTRUCOES_BRASILEIRAS.md`, seções 1.1, 2, 5.6 a 5.10), CIEP escrito à mão em .tbx.
- Regras do usuário: D-46 (filtro de estilo), D-47 (paredes limpas; sujeira removível em folha `overlay_grime`, desgaste permanente em outra); prédios escritos à mão com `tbx_mao.py`, **nunca** com o desenhador do KnoxMap; janelas e arcos largos em 2 tiles (WindowShape 1/2), com as versões de 1 tile mantidas.
- A conferir com o usuário: abrir `ciep_01_S.tbx` no BuildingEd (ferramentas\knoxmap-1.8.7.2\vendor\PZMappingTools\bin\BuildingEd.exe) e ver em jogo: arcos vazados passáveis, janela larga (quebra, sem vidro), loot das salas, portões da casa de laje, tanque com água, limpeza da sujeira (removeGrime).
- O `TileZed.ini` das ferramentas agora lista `saida\kit_tiles\rsb_kitbrasil.tiles` em TilePropertiesFiles (para o BuildingEd achar o WindowShape); refazer o pacote com `kit_tiles.montar` antes de abrir o BuildingEd se as folhas mudarem.

## Estado do Rio piloto (`rsb_rio_piloto`, Centro + Zona Sul)
Feito e aprovado pelo usuário em jogo: legenda do mapa como a original (D-42), visão de satélite (D-41), ruas internas moldadas em trechos retos com calçada e avenidas no traçado real (D-43), ruas soltas ligadas (túneis), orla sem casas, quadra de vôlei na areia, quartel de Louisville, delegacias copiadas com estacionamento.

## Instalado em 08/11/2026 (jogo fechado), ainda sem feedback do usuário em jogo
- Praias de Flamengo, Botafogo e Vermelha (D-44) e ponta de areia afinando em todas as praias (U42).
- Quadra de vôlei com contorno de linhas brancas.
- Meios-tiles em triângulo nas diagonais desligados (`semCalcadaDiagonal` falso): o usuário não gostou; avenida diagonal fica com calçada em degraus até o Kit Brasil.
- Casa de laje de exemplo removida do mapa (U40).

Para instalar de novo no futuro: o usuário fecha o jogo; regere o desenho com `scripts/gerador/cidade.py <KnoxMap> dados kits/cidades/rio_piloto.json scripts/testes/rio_piloto.json saida/rio_piloto/desenho.png`; rode `scripts/knoxmap_pipeline.py <KnoxMap> scripts/testes/rio_piloto.json` (sem `--sem-instalar`); depois `scripts/gerador/teleporte_debug.py dados saida/teleporte --instalar <pasta do mod>`. Tudo com o Python do `.venv` do KnoxMap, `-I`.

## Pedidos e observações do usuário a lembrar
1. **Todas as praias com areia na vida real** do Rio devem ter faixa de areia (D-44). Copacabana foi só o teste. Ao gerar o RJ inteiro, tirar as praias dos dados (OSM `natural=beach`), não só dos pontos escritos no kit.
2. **Túneis:** as ruas hoje só ligadas (`ligar_ilhas` em `cidade.py`) devem virar túneis de concreto de verdade no acabamento final (Etapa 5).
3. **Ruas que acabam em morro:** serão tratadas com o Terrain Relief do Viewpoint (Etapa 2.7); lembrar o usuário disso sempre que o assunto voltar.
4. **Estacionamento das delegacias copiadas sem saída** (U41): na versão definitiva (delegacia da Polícia Militar feita pelo usuário), reservar a saída do estacionamento e ligá-la à rua com rampa de concreto; não gerar lote em frente à saída.
5. **Casas e comércios brasileiros:** o usuário os faz no BuildingEd (`GUIA_CONSTRUCOES_BRASILEIRAS.md`: lista, direções, fotos). O script `predio_desenhado.py` não serve para casas (paredes invisíveis por dentro, U40). Ele quer variar só a cor das paredes (fora e dentro) e a decoração de parede (plantas, quadros, fotos) por sorteio em script: ver a resposta dada na conversa (troca de peças no `.tbx`).
6. O hotel inspirado no Copacabana Palace (`kits/marcos/hotel_atlantida*.tbx`) saiu do mapa; o usuário vai reformá-lo.
7. O teste do Viewpoint (T5a) ainda não foi feito: o mod não está instalado no notebook, e não instalar sem autorização.
8. O usuário disse que a pista em degraus é melhor que a com triângulos; não reintroduzir triângulos.

## Próximos passos sugeridos
Zonas de estrada nas avenidas diagonais (histórias de carro); assinatura do KnoxMap uma vez só (D-37); a 3ª delegacia do Rio piloto ficou genérica (não coube nenhuma cópia); estacionamentos e calçadão de Copacabana (peça nova do Kit Brasil, que passa pelo caminho TileSetZ → Viewpoint).
