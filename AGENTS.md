# Real Sudeste Brasil — instruções para agentes de IA

Mod de mapa para Project Zomboid, inspirado no Real USA, que recria o Sudeste do Brasil. Gratuito, publicado na Steam Workshop.

## Leia antes de qualquer tarefa
- `PLANO_BRASIL_ZOMBOID.md`: plano completo, decisões (D-xx) e etapas. É a fonte da verdade. Se este arquivo e o plano discordarem, siga o plano e avise o usuário.
- `PROBLEMAS_CONHECIDOS.md`: erros que já aconteceram e como evitá-los. **Leia antes de qualquer tarefa** e, sempre que resolver um erro novo (mesmo pequeno), acrescente uma entrada (problema, causa, solução, status) na mesma sessão, antes do commit. Se um erro da lista voltar, a solução registrada falhou: corrija a entrada.
- Nunca mude uma decisão marcada como DECIDIDO no plano sem perguntar ao usuário.
- Ao mudar uma decisão no plano, atualize também este arquivo.
- **Estado atual (03/12/2026, PC potente):** Etapa 2.4 começou pelo Cristo (Rio piloto gerado e APROVADO, **não instalado**): mirante no topo do Corcovado (`scripts/gerador/marcos.py`, `"marcos"` no kit da cidade), rua das Paineiras só até um estacionamento e trilha de terra em zigue-zague até o mirante (decisão do usuário: sem carro até o topo; K49); prédios andam inteiros com as ruas redesenhadas (K48). Blender 4.5.17 em `ferramentas\blender\`; Viewpoint 0.1.7 já instalado (Workshop 3809306528). Próximo: o usuário gera o Cristo no Tripo (`GUIA_PROMPTS_TRIPO.md`, seção 5); o teste em jogo será com relevo e Viewpoint.
- Estado anterior (02/12/2026, PC potente): 2º teste em jogo do Rio piloto ainda não jogado. Feito: toda conferência do `RSB.bat` desenha os pontos TESTE e monta a página `saida/<mapa>/conferencia/relatorio.html` (`figuras_teste.py`, `pagina_conferencia.py`; D-50, 2ª parte) e o tamanho do T6 (`scripts/t6_tamanho.py`: RJ 0,3–1,5 GB, Sudeste 1,7–12,5 GB; falta o T6b e o desempenho em jogo). No PowerShell, rode `.\RSB.bat` (K46).
- Estado anterior (29/11/2026, PC potente): KnoxMap 1.8.7.2 (D-48), ambiente e dados montados neste PC, Rio piloto refeito, conferido e **instalado** com o teleporte (10 pontos novos no grupo TESTE). O usuário jogou o checklist `TESTE_RIO_PILOTO.md` (jogo 42.22.2); Correções do 1º teste **feitas e conferidas em 29/11/2026 (noite)**: U41 (entrada de asfalto do estacionamento, `scripts/gerador/saidas.py`), U45, U46, U47 (lojas copiadas, 28 de 28), U48 + D-49 (`"reservas"` no kit da cidade), U50. Mapa **instalado em 29/11/2026 (23:41)**; falta o 2º teste em jogo (`TESTE_RIO_PILOTO.md`). Ramo `claude/knoxmap-1872-pc-potente` no GitHub, não juntado ao `main`. Detalhes: `PROMPT_PROXIMA_INSTANCIA.md`.
- Estado anterior (09/11/2026): Etapa 2 (Rio piloto) continua. Instalado no Rio piloto e **sem teste em jogo**: zonas de estrada nas avenidas diagonais (U43), calçadão de Copacabana (D-45, 3 pontos no grupo TESTE do teleporte) e o **Kit Brasil** (404 peças em 11 folhas em `kits/tiles/`, empacotadas por `scripts/gerador/kit_tiles.py` em `rsb_kitbrasil.floor.pack` + `rsb_kitbrasil.pack` + `rsb_kitbrasil.tiles`, `tiledef=rsb_kitbrasil 7391`). Grupo "Morro e favela" feito (só peças, para o usuário construir no BuildingEd): paredes limpas e desgastadas, pisos, lajes (favela tem laje plana, não telha inclinada), muretas, muros de quintal, escadas, objetos da laje, sujeira que sai com limpeza e desgaste fixo (`KIT_BRASIL_LISTA.md`). O BuildingEd das ferramentas foi registrado com o Kit Brasil separado das peças do jogo (`kit_tiles.buildinged`). Assinatura do KnoxMap configurável, falta o usuário escolher o lugar (D-37, K37). Próximos passos: "Etapa 2 → Andamento → Próximos passos (atualizados em 09/11/2026)" no plano e `PROMPT_PROXIMA_INSTANCIA.md`.
- Estado anterior (08/11/2026, fim do dia): Etapa 2 (Rio piloto, Centro + Zona Sul): instalado e testado em parte em jogo. Aprovados: legenda e visão de satélite do mapa (D-41, D-42), ruas internas retas com calçada e avenidas no traçado real (D-43), ruas sem saída resolvidas, túneis ligados, orla sem casas, quartel de Louisville, delegacias copiadas com estacionamento, quadras de vôlei. Instaladas mas ainda sem feedback: praias de Flamengo, Botafogo e Vermelha com ponta de areia afinando (D-44). O usuário faz as casas e comércios brasileiros no BuildingEd (`GUIA_CONSTRUCOES_BRASILEIRAS.md`). Estado detalhado e pendências: `PROMPT_PROXIMA_INSTANCIA.md`. Instalar o mapa só com o jogo fechado (J4).
- **Kit Brasil (09/11/2026, fim da semana; o usuário volta na sexta):** folhas prontas (favela, laje, botequim, casa de laje, manchas, CIEP; tabela em "Etapa 5" no plano) e o CIEP escrito à mão em .tbx (`tbx_mao.py`, `ciep_tbx.py`). Regras novas: D-46 (filtro de estilo do jogo), D-47 (paredes limpas, manchas por cima), prédios sem o desenhador do KnoxMap. Trabalho no ramo `claude/kit-brasil-construcoes-4e4308` (juntado ao `main` em 09/11/2026, junto com o trabalho da favela feito em paralelo). Nada visto em jogo ainda.
- Histórico anterior (08/11/2026, notebook): Etapa 0.2 em andamento. Passaram: T1, T2 (inclusive a célula no extremo do Sudeste, `rsb_t2b_longe`), T4 (células vazias: o jogo gera mata e zumbis, 60 FPS; não compilar o campo entre cidades), T7/T7c (gerador nosso + KnoxMap como montador), U8. T9 não passou (curvas serão nossas, K15). T8 em andamento: catálogo do jogo em `catalogo/`, loot de loja pela etiqueta `shop=` e **D-38 (DECIDIDO): lojas comerciais = cópias inteiras das lojas do jogo original até o Kit Brasil** (`scripts/gerador/copiar_predio_vanilla.py`, `kits/lojas/`). Depois (08/11, noite): regras das histórias do jogo lidas do Java (`catalogo/HISTORIAS.md`, leitor `scripts/ler_classe_java.py`); o KnoxMap não grava as zonas de estrada (`Nav`) nem de história (`ZoneStory`), e `scripts/gerador/zonas_historias.py` as acrescenta (K28). O teste `rsb_t8c_historias` passou em jogo (histórias de casa, estrada e zona; engarrafamento corrigido em trechos curtos, K31). Ativar só um mod RSB por vez (J3). Teste de rodovia T8d (Dutra real, Piraí–Volta Redonda, `rsb_t8d_dutra`) gerado e instalado. T8d jogado: combustível não aperta a 1:15 (P18); corrigidos portas (K33), mercado original, vila com casas e rodovia de pista dupla suavizada (`scripts/gerador/rodovia.py`). P18 respondida: D-35 só como sabor, sandbox decide. T8 concluído; o usuário pausou o T8d. **Etapa 1 em andamento (08/11/2026):** D-02 decidido e `scripts/grade.py` pronto; lista de dados do RJ com tamanhos no plano (Etapa 1). Dados do RJ baixados; mapa-guia v1 (`saida/etapa1_rj/mapa_guia_rj.png`, scripts em `scripts/dados/`, rodar com o Python do `.venv` do KnoxMap) e regras de localidades v1 (`kits/localidades/regras_v1.json`) prontos; P19–P21 respondidas (teto de zumbis = densidade máxima de Louisville; nomes discretos; aldeias e quilombos representados). **Etapa 1 aprovada (08/11/2026)**. **Etapa 2 começou (08/11/2026, notebook):** primeiro pedaço = Centro + Zona Sul inteiros (pedido do usuário); estudo das curvas do jogo original e plano do gerador v1 em "Etapa 2 → Andamento" no plano; download feito; gerador `scripts/gerador/cidade.py` (sessão 2: 372 prédios, lotes em volta dos quarteirões) e mapa `rsb_rio_piloto` montado no KnoxMap, conferido e instalado; faixa amarela centrada (U13, `scripts/gerador/faixas.py`); teto de zumbis medido em Louisville = 7 (P19, `"teto_zumbis"` no kit da cidade). 1º teste em jogo feito (U18–U24); praia em escala de jogo aprovada pelo usuário e feita (`"praias"` no kit), bairro "orla" com prédios até 14 andares, vagas de carro no meio-fio, mata com clareiras (U23), teleporte com contorno do mapa (sem F7, a pedido do usuário). 2º teste: praias e carros aprovados, Copacabana ainda rala; ideia para o Kit Brasil: guarda-sóis e quiosques na praia. Depois: ruas da orla de Copacabana feitas (`"ruas_orla"` no kit; prédios largos e altos na Atlântica) e ruas que "vazavam" para a areia limpas (U25, `scripts/gerador/limpar_orla.py`). Tudo juntado ao `main` em 08/11/2026. Próximo: conferir em jogo; sorteio estável por quarteirão (U26); copiar quartel e delegacia (U22); calçada das diagonais (K15/U20); detalhes em "Etapa 2 → Andamento". D-39 (DECIDIDO): menu de teleporte do modo debug (`kits/marcos/teleporte.json` → `scripts/gerador/teleporte_debug.py`, instalado em todo mod RSB pelo pipeline); falta conferir em jogo. Da Etapa 0 ficam para depois: T5a (Viewpoint, cabe no notebook), confirmar D-13, T6 (e T3, se preciso) no PC potente; T5/T6 esperam o PC potente. D-36: mapa independente (`"standalone": true`). D-37: assinatura do KnoxMap no chão uma vez só (Etapa 2). Perguntas abertas novas: P14–P16 (Workshop e cópias; cópias para todos os lados da rua; loot da farmácia). Ferramentas de edição: o usuário decidiu (08/11/2026) aprender o BuildingEd e fazer à mão as construções brasileiras (antecipa parte do Kit Brasil); guia, lista por prioridade e fotos de referência em `GUIA_CONSTRUCOES_BRASILEIRAS.md`; o BuildingEd já vem com o KnoxMap (`vendor\PZMappingTools\bin`). Prédios dele vão em `kits\lojas\brasil\`.
- **Mapas (D-50):** gere com `RSB.bat gerar <mapa>` e instale com `RSB.bat instalar <mapa>` (jogo fechado; só instala se a conferência automática aprovou o compilado). Todo problema novo corrigido vira regra em `scripts/conferir_mapa.py` (ou mínimo em `kits/conferencia/<mapa>.json`).
- Antes de pedir teste em jogo ao usuário, confira você mesmo o resultado compilado (`tools/render_lots.py` do KnoxMap; tiles com `tools/building_stats.py`) e use como referência o jogo base (`render_lots --world`), não suposições (K22).
- KnoxMap (D-48, 29/11/2026): use o pacote v1.8.7.2 em `ferramentas\knoxmap-1.8.7.2\` (o `.venv` dele é Python 3.12, A10). No notebook ainda pode estar a v1.8.5.2 em `ferramentas\knoxmap-1.8.5.2\`, cujo setup não instala mais (K41). Rode sem janela com `scripts\knoxmap_pipeline.py <pasta do KnoxMap> scripts/testes/<teste>.json` usando o Python do `.venv` dele. Antes de trocar uma função do KnoxMap "por fora", leia o K42. No notebook, `osm_source` fica em `overpass`; no PC potente, o extrato do Sudeste está em `dados\geofabrik\sudeste-latest.osm.pbf`. Como ele funciona: ver "KnoxMap na prática" no plano, seção 3.
- **Subagentes do projeto (`.claude/agents/`, 29/11/2026):** a regra é fazer tudo no agente principal e chamar um subagente só quando ele poupa a leitura de muita coisa. `consultor-docs` (Haiku): perguntas sobre o que o plano, os problemas, os guias ou o catálogo dizem (decisão D-xx, problema K-xx, como rodar um script); use antes de abrir o plano inteiro (180 KB). `conferente-mapa` (Sonnet): conferência de um mapa compilado ou instalado (render_lots, building_stats, console.txt), que devolve só o laudo; use depois de compilar e antes de pedir teste em jogo ao usuário (K22). Para buscas no código do KnoxMap, use o `Explore`. Não crie subagentes novos por assunto; um subagente novo só entra se isolar uma leitura grande que se repete.
- Notas técnicas: em shell novo do PowerShell, se `python`/`git`/`gh` não forem achados, recarregue o PATH (`$env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')`). O `gh` fica em `C:\Program Files\GitHub CLI\gh.exe`. O WebFetch não abre github.com neste ambiente; use `git clone`/`gh` ou o navegador. O `python` do Windows Store é só um atalho: use o Python 3.12 instalado. Não encerre processos por nome com padrão amplo (já fechou o jogo Roblox do usuário sem querer).

## Ambiente de trabalho (07/11/2026)
- Pasta do projeto (desde 07/11/2026, decisão do usuário): `C:\Users\yanbe\Zomboid\RealSudesteBrasil\`, fora do OneDrive e sem acento no caminho (notebook Acer Nitro V15: 7,7 GB de RAM, RTX 3050 de 6 GB, SSD com 355 GB livres). A cópia da Área de Trabalho (`C:\Users\yanbe\OneDrive\Área de Trabalho\RealSudesteBrasil\`) ficou só como cópia antiga; não edite lá.
- **PC potente em uso desde 29/11/2026:** o projeto também está em `C:\Users\yanbe\Zomboid\RealSudesteBrasil\` no PC potente (Windows 11, Python 3.12 + 3.13 da Store, Git, GitHub CLI, Visual C++ 14.51, jogo 42.21, Viewpoint). Internet sem limite: pode baixar o necessário. Confira a máquina pelo processador (`Ryzen 7 5700X3D` = PC potente).
- **O notebook não é o PC potente.** O PC potente (alvo do desenvolvimento) tem Ryzen 7 5700X3D, RTX 5060 Ti 16 GB, 32 GB de RAM e NVMe de 2 TB. Confira em qual máquina você está antes de tarefas pesadas.
- No notebook, adiantar só o leve: ferramentas, dados pequenos, scripts, documentos, modelos 3D pelo Tripo (nuvem) e testes minúsculos (T1/T7 num bairro). No jogo, testar só a visão isométrica por enquanto; o 3D do Viewpoint e o T6 (tamanho e desempenho) esperam o PC potente, a menos que um teste pequeno rode bem.
- Não fazer no notebook: gerar ou compilar o RJ inteiro, rodar mapa grande no jogo, IA 3D local (TRELLIS.2, Hunyuan3D).
- A pasta do projeto já está fora do OneDrive. Dados grandes (`dados`, `saida`) ficam fora do Git (`.gitignore`).
- Internet do notebook (07/11/2026): o usuário está em alto mar, nos dados móveis do celular, conexão lenta e limitada. Não baixe nada grande (KnoxMap, compilador, extrato da Geofabrik) sem ele autorizar. Python 3.12.10, Git 2.56.0 e GitHub CLI 2.103.3 foram instalados (na segunda tentativa); o login no GitHub com a conta `yanbernardo` já foi feito. Repositório privado: `https://github.com/yanbernardo/RealSudesteBrasil`. Faltam KnoxMap, compilador e dados da Geofabrik (downloads grandes, esperam autorização/conexão melhor).
- Versão do jogo: o jogo instalado está na 42.21 (Steam, ramo público). A 42.22 está em pré-lançamento; o usuário disse que pode desenvolver em qualquer uma das duas (07/11/2026).
- Para levar o trabalho ao PC potente, use o repositório Git privado (D-25).

## Como trabalhar com o usuário
- Ele não programa. Explique tudo em português simples, passo a passo, sem jargão.
- Modelo e esforço: confira a tabela do plano (seção 10) no começo de cada tarefa, mas só avise o usuário quando for necessário trocar o modelo ou o esforço. Se o atual serve, trabalhe normalmente. Quando avisar, espere ele trocar ou dizer "continue com o modelo atual" / "continue mesmo assim".
- Qwen local (08/11/2026): o usuário pode fazer tarefas mecânicas com um Qwen no PC dele (tabela "Qwen local" na seção 10 do plano). Ao fim de cada tarefa, se a próxima for boa para o Qwen, avise na conversa com o comando ou passo exato. **Se você for o Qwen:** não mude decisões, não edite o plano nem este arquivo, não apague nada, faça commit antes e trabalhe num ramo próprio.
- Trabalhe em etapas, como no plano, para evitar retrabalho e economizar tokens. Não pule etapas sem combinar.
- Se algo não estiver decidido no plano, pergunte antes de decidir.
- Registre toda decisão nova no plano (tabela de decisões e Registro).
- Antes de mudanças grandes, garanta que o trabalho atual está salvo no GitHub (commit), para poder desfazer.

## Roteiro do arquiteto (agente principal)
O agente principal da conversa é o arquiteto: só ele fala com o usuário, decide o que fazer em seguida, escreve código e atualiza o plano. Os subagentes (`.claude/agents/`) não conversam entre si; cada um recebe uma tarefa fechada e devolve um relatório curto para o arquiteto. Não crie um subagente "coordenador": a passagem de bastão perde contexto.

**1. Começo de cada tarefa**
- Confira a máquina (PC potente ou notebook) e o ramo do Git.
- Pergunte ao `consultor-docs` o que o plano e os problemas dizem sobre a tarefa: etapa, decisões D-xx que valem, problemas K/U/G/J parecidos, perguntas P-xx abertas. Não abra o plano inteiro.
- Confira na tabela de modelos (plano, seção 10) se o modelo e o esforço atuais servem; só avise o usuário se precisar trocar.
- Se algo não estiver decidido, pergunte ao usuário antes de seguir.

**2. Durante**
- Trabalhe em etapas pequenas e faça commit antes de mudanças grandes.
- Busca ampla no código do KnoxMap ou do jogo: `Explore`. Desenho difícil (curvas, relevo, um gerador novo): peça uma segunda opinião ao `Plan`, mas a decisão fica com você e com o usuário.
- Tarefas independentes podem ir para subagentes em paralelo; o que depende do resultado de outra fica com você.

**3. Depois de gerar, compilar ou instalar um mapa**
- Use `RSB.bat gerar <mapa>`: ele compila e roda o conferidor automático (D-50). Só siga com a conferência APROVADA.
- Chame o `conferente-mapa` só para o que o script não vê: figuras dos pontos novos para o usuário, comparação com o jogo base, algo que ainda não virou regra. Só peça teste em jogo ao usuário com tudo APROVADO (K22), e mostre a ele as figuras.
- Depois do teste do usuário, chame o `conferente-mapa` de novo para ler o `console.txt` e junte o resultado ao que o usuário contou.

**4. Fim de cada tarefa**
- Registre: decisão nova no plano (tabela + Registro, e aqui se for regra fixa); erro resolvido em `PROBLEMAS_CONHECIDOS.md`; estado atual aqui no topo e em `PROMPT_PROXIMA_INSTANCIA.md`.
- Commit e push no ramo da tarefa. Juntar ao `main` só com o OK do usuário.
- Diga ao usuário, em português simples, o que mudou, o que ainda não foi conferido e o próximo passo. Se a próxima tarefa servir para o Qwen local, dê o comando exato.

## Decisões fixas
- Versão do jogo (D-12): o mod sempre acompanha a versão mais recente do Project Zomboid. Hoje: Build 42.22. Quando sair versão nova, avise o usuário e verifique a compatibilidade (inclusive a do Viewpoint) antes de seguir.
- Conferência automática e comando único (D-50, DECIDIDO em 29/11/2026): `RSB.bat gerar|conferir|instalar <mapa>`; problema corrigido vira regra do `scripts/conferir_mapa.py`.
- Escopo: só o Sudeste (SP, RJ, MG, ES). Outras regiões estão fora do projeto.
- Mapa independente (D-36): o nosso mapa é o mundo inteiro; o Knox County do jogo base não é carregado junto.
- Um mod só para o jogador (D-11), não um mod por estado. Divisão interna só se o teste de tamanho (T6) exigir.
- Lançamento em fases (D-33): o RJ sai primeiro como beta na Workshop; SP, MG e ES entram depois como atualizações do mesmo mod. Atualizações que mudam o mapa pedem save novo (D-34, PROPOSTO): o jogo só carrega mapa novo em áreas nunca visitadas.
- Grade (D-02, DECIDIDO em 08/11/2026): SIRGAS 2000, policônica centrada em 45° W, origem E0 = −860.000 m, N0 = −1.550.000 m (seção 6 do plano). Toda conversão lat/lon → tile passa por `scripts/grade.py`; nunca usar a EPSG:5880 direto (gira o Rio 4°).
- Escala do mapa 1:15, 1 tile = 15 m (D-01, decidido em 06/11/2026); altura dos morros 1:10 (D-27), com 1:15 testado lado a lado na Etapa 2.7; o usuário escolhe vendo em jogo.
- Lojas comerciais (D-38): cópias inteiras das lojas do jogo original (estrutura, móveis, loot) até existir o Kit Brasil; só então pensar decoração e estrutura brasileiras.
- Cidades genéricas: contorno real + malha de ruas em escala de jogo; marcos famosos feitos à parte (D-03).
- Mapa do jogo (D-41, D-42, DECIDIDOS em 08/11/2026): visão de satélite (`pyramid.zip`) e legenda igual à do mapa original (polícia, bombeiros etc. não aparecem como residencial), até no mapa final.
- Ruas (D-43, DECIDIDO em 08/11/2026): avenidas, túneis e rodovias no traçado real; ruas internas reais entram com o nome, mas moldadas em trechos retos (escada), para terem calçada.
- Praias (D-44, DECIDIDO em 08/11/2026): toda praia do Rio com areia na vida real ganha faixa de areia, com a ponta afinando até a terra. Sem meios-tiles em triângulo nas diagonais (voltou à calçada em degraus).
- Calçadão de Copacabana (D-45, DECIDIDO em 08/11/2026): pedra portuguesa com listras transversais em ondas, 8 direções, 66 peças (`rsb_calcadao_01`, `scripts/gerador/calcadao.py`, folha em `kits/tiles/`). 1ª peça nova do Kit Brasil; falta o teste do Viewpoint.
- Estilo das peças do Kit Brasil (D-46, DECIDIDO em 09/11/2026): toda folha nova passa pelo filtro de estilo do jogo (`scripts/gerador/estilo_pz.py`, já ligado no `kit_favela._gravar` e no `calcadao.py`), para não parecer "HD" perto das peças originais.
- Paredes limpas, manchas por cima (D-47, DECIDIDO em 09/11/2026): parede do Kit Brasil nunca leva mancha; sujeira removível vai em folha com `overlay_grime` no nome (sai com a limpeza do jogo), reboco estragado em folha sem esse nome (permanente). `scripts/gerador/kit_grime.py`.
- Praias em escala de jogo (D-40, DECIDIDO em 08/11/2026): as praias importantes ganham ~20 tiles de areia (o mar recua) e zonas de história de praia; lista no kit da cidade (`"praias"`).
- Dados atuais, não 1993 (D-08).
- Ordem dos estados: RJ → SP → MG → ES (D-24). Cidade piloto: Rio de Janeiro (D-05). Beta pública: só o RJ (D-33).
- Cidades de rodovia com recursos variáveis (D-35, DECIDIDO em 08/11/2026): nível de recursos (completa, parcial ou seca) sorteado por regra na geração do mapa, fixo entre saves, **só como sabor**. Sem trava de distância sem posto (no T8d, combustível não apertou a 1:15); a dificuldade da viagem fica com o sandbox.
- Modelos 3D dos marcos gerados a partir de fotos com o Tripo (D-29). Prompts e ajustes: `GUIA_PROMPTS_TRIPO.md`. Itens do D-32 não entram nesse guia até o usuário aprovar.
- Java só se não houver outro jeito (D-06). A exceção é o addon opcional de relevo (D-26).

## Restrições
- É só um MAPA (D-20): sem veículos novos (só os do jogo base); armas no equilíbrio do jogo base (D-19).
- Compatível com o Viewpoint desde o início (D-07): toda tile nova precisa aparecer em 3D no Viewpoint sem bugar, sem mudar nada no isométrico.
- Casas usam só móveis padrão do jogo; nada de modelos de móveis próprios, para não pesar (D-16).
- Ruas com curvas como no jogo base, sem ficarem pixeladas ou em degraus (D-21).

## Jogabilidade
- "Survival friendly": casas saqueáveis e zumbis para combater (D-15).
- Eventos do jogo base espalhados pelo mapa (D-17).
- Casas no estilo brasileiro, com cômodos e mobília realistas (D-16).
- Cenas características de cada cidade, ex.: engarrafamento na Av. Brasil, no RJ (D-18).

## Destaques do Rio de Janeiro
- Cidade do Rio e Baixada Fluminense.
- Região Serrana (Petrópolis, Teresópolis, Lumiar, Sana), integrada de forma coerente com o resto do mapa.
- Marcos obrigatórios: Cristo Redentor, Pão de Açúcar, Igreja da Candelária (e outros pontos famosos, em ondas).
- Fortes, museus e parques ambientais também são marcos (D-49, DECIDIDO em 29/11/2026): ex.: Forte de Copacabana, Quinta da Boa Vista. Área reservada no gerador, nunca apagada nem trocada por lote comum.

## Casa de "chefe do morro" (D-31)
- Construção especial e rara nas favelas do RJ: visual de ostentação, com riquezas, armas e itens do tráfico, tudo com móveis e itens do jogo base (D-16, D-20).
- Local: sorteada por regra em favelas de porte médio/grande do RJ, sem ligar a casa a nomes de comunidades reais.
- Proposta (D-32, ainda não decidida): tiles e modelos 3D decorativos representando drogas, só nesses ambientes. Não implementar antes de o usuário aprovar.

## Morros e marcos (relevo e vista do alto)
- Relevo real no Viewpoint (D-26/D-27), só visual. A decisão final de usar só sai depois de ver como fica em jogo (Etapa 2.7 do plano).
- Cristo: modelo 3D + tile; primeiro teste em chão plano (T5c). Corcovado: relevo visual com estrada até o topo (D-28).
- Pão de Açúcar (D-30, PROPOSTO, em teste): o usuário quer visitar e ver a vista do alto. Não construir a montanha inteira em andares; fazer só um trajeto (trilha/escadaria com patamares) até um mirante, com a montanha como relevo visual. É o primeiro a ser prototipado na Etapa 2.7. Se falhar (FPS, visual), vale o D-28: rocha esculpida sem escalada.
- Limite de altura da B42: 32 andares. Andares em excesso pesam na memória.
