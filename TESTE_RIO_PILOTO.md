# Teste em jogo do Rio piloto (`rsb_rio_piloto`)

Versão instalada em **29/11/2026** no PC potente: KnoxMap 1.8.7.2 (D-48), jogo 42.21.
Marque `[x]` no que der certo e anote o que der errado (o que viu, onde, print se puder).
Ao terminar, **feche o jogo** e avise o Claude: ele lê o `console.txt` com o `conferente-mapa`.

## Antes de começar
- [ ] No menu **Mods**, só o `RSB Etapa 2 - Rio (Centro e Zona Sul)` ativo entre os mapas RSB (J3).
- [ ] **Jogo novo** (save antigo não pega o mapa novo, D-34).
- [ ] Jogo em **modo debug**, para o teleporte: botão direito no chão → menu **RSB Teleporte** → grupo **TESTE**.

## 1. Geral
- [ ] O mapa carrega, você nasce numa casa, há loot, móveis e zumbis.
- [ ] Mapa do jogo (tecla M): visão de satélite e legenda como a do mapa original (polícia e bombeiros sem cor de casa).
- [ ] FPS normal andando e de carro; anote se trava ao teleportar (U29) e quanto tempo.

## 2. O que a versão nova do KnoxMap mudou (D-48)
Teleporte: **Casas maiores - garagem/varanda/cerca do KnoxMap 1.8.7.2**
- [ ] Casas: apareceu garagem colada na casa, carport (cobertura de carro com postes), varanda na frente, deck nos fundos ou ar-condicionado na parede? Se sim, fica feio ou destoa do Rio?
- [ ] Hall de entrada e porão das casas: os cômodos fazem sentido? Algum móvel estranho (ex.: piano, academia no porão)?
- [ ] Calçadas: postes, lixeiras, hidrantes, caixas de correio, canteiros. Estão demais ou atrapalham?
- [ ] Ruas: avenidas e ruas internas com a mesma largura de antes, com calçada.

## 3. Prédios copiados do jogo original (D-38, U22, U41)
- [ ] **Quartel copiado A - portões para a rua**: prédio inteiro, portões da garagem abrindo para a rua.
- [ ] **Quartel copiado B - perto da orla**: idem.
- [ ] **Delegacia com estacionamento - Catete** e **- Leblon**: prédio inteiro; a cerca de arame nova em volta do estacionamento; dá para tirar um carro de lá (U41)?
- [ ] **Mercado copiado do jogo**: prateleiras com comida, caixa, porta para a rua.
- [ ] **Farmácia copiada (Pharmahug) - norte** e **- centro**: loot de farmácia (remédios).
- [ ] **Farmácia do kit (RSB Farmacia N) - centro** e **- perto da orla**: planta nossa, porta para a rua, nenhum móvel bloqueando a porta (K33).

## 4. Rio: orla, praias e ruas
- [ ] **Calçadão de Copacabana - meio**, **- troca de direção** e **- perto do Leme** (D-45): pedra portuguesa em ondas, sem emenda feia, encostado no asfalto.
- [ ] **Praia do Flamengo**, **Praia de Botafogo** e **Praia Vermelha** (D-44): faixa de areia, com a ponta afinando até a terra.
- [ ] **Quadra de vôlei na areia - Copacabana** (U44): rede e linhas brancas em volta.
- [ ] **Orla sem casas** (Leblon, Ipanema, Copacabana) e **Orla do Leblon emendada no Jardim de Alah** (U30): avenida contínua, sem casas na areia.
- [ ] **Rua Santa Clara moldada em trechos retos** (D-43) e **Túnel Zuzu Angel ligado** (U28).
- [ ] Copacabana tem prédios altos o bastante? Ainda parece vazia (U19, U36)?
- [ ] Corcovado (grupo dos marcos: **Cristo Redentor**): mata com clareiras, sem ser fechada demais (U23).

## 5. Histórias do jogo (eventos)
Os eventos só são sorteados na primeira vez que a área carrega; nem toda zona ganha um.
- [ ] **Avenida diagonal com zona de histórias de estrada** (U43): carro batido, bloqueio, pneu furado etc. em avenida inclinada.
- [ ] **Zona de história de praia - Copacabana** (D-40): guarda-sol, churrasco, toalha etc. na areia.
- [ ] Casas com bagunça/sobrevivente morto aparecem de vez em quando.

## Fora deste mapa (BuildingEd, outro dia)
As peças do Kit Brasil estão dentro do mod, mas não há prédios com elas no mapa. Para testar, é preciso montar no BuildingEd (`ferramentas\knoxmap-1.8.7.2\vendor\PZMappingTools\bin\BuildingEd.exe`):
- CIEP (`kits\lojas\brasil\ciep_01_S.tbx`): janela larga quebra sem vidro, arcos passáveis, loot das salas.
- Casa de laje: portões social e de garagem abrem; tanque dá água.
- Sujeira `overlay_grime` sai com a limpeza; desgaste (`rsb_desgaste_parede_*`) não sai (K40).
- Botequim "Bar Ponto Certo": cadeiras, balcão e cervejeira.
- Viewpoint (T5a): só com a sua autorização.
