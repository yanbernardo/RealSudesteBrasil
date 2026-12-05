# Teste em jogo do Rio piloto (`rsb_rio_piloto`) — 2º teste no PC potente

> **SUBSTITUÍDO (04/12/2026, noite) por `TESTE_COMPLETO_0412.md`**, que junta este checklist com as novidades. Jogue aquele; este fica só como histórico.

Versão gerada em **29/11/2026** no PC potente: KnoxMap 1.8.7.2 (D-48), jogo 42.22.2. **Ainda não jogado** (04/12/2026: os testes de relevo passaram na frente; teleportes refeitos no mapa atual, grupo próprio). Pode ser jogado no mesmo save do `TESTE_RELEVO_10`.
O que mudou desde o 1º teste: correções U41, U45, U46, U47, U48, U50, U14 (04/12/2026) e a decisão D-49 (reservas novas em 04/12/2026).
Marque `[x]` no que der certo e anote o que der errado (o que viu, onde, print se puder).
Ao terminar, **feche o jogo** e avise o Claude: ele lê o `console.txt` com o `conferente-mapa`.

## Antes de começar
- [ ] No menu **Mods**, só o `RSB Etapa 2 - Rio (Centro e Zona Sul)` ativo entre os mapas RSB (J3).
- [ ] **Jogo novo** (save antigo não pega o mapa novo, D-34).
- [ ] Jogo em **modo debug**, para o teleporte: botão direito no chão → menu **RSB Teleporte** → grupo **TESTE Rio piloto 2** (os nomes começam pelo número da parte).
- [ ] **Anote o horário de cada teleporte e quantos segundos o jogo fica travado** depois dele (U29). Ex.: "22:10 Arpoador, 4 s".

## 1. Geral
- [ ] O mapa carrega, você nasce numa casa, há loot, móveis e zumbis.
- [ ] FPS normal andando e de carro.

## 2. Correções do 1º teste
Teleporte: **Casas e calçadas sem redes de vôlei (U45)**
- [ ] Nenhuma rede de vôlei nas calçadas, varandas ou ao lado das portas. No lugar delas devem aparecer **bancos** de praça.
- [ ] Nenhuma faixa de pedestre ou linha branca de parada no meio das ruas (U46). (Saíram todas; faixas certas, só nos cruzamentos, ficam para o Kit Brasil se você quiser.)

Teleporte: **Quadra de vôlei - Copacabana, perto do calçadão** e **- perto do Leme** (U50)
- [ ] Quadra inteira na areia: rede e as 4 linhas brancas, sem calçadão por cima.

Teleporte: **Delegacia - Catete: saída do estacionamento** e **- Leblon** (U41)
- [ ] O estacionamento tem uma entrada de asfalto que vai direto até a pista (sem casa, grama, meio-fio ou poste no caminho).
- [ ] Dá para tirar um carro de lá até a rua.

Teleporte: **Mercado copiado do jogo - Catete** e **- Ipanema** (U47)
- [ ] É o mercado do jogo original: gôndolas com comida, caixa, depósito, porta para a rua.

Teleporte: **Farmácia copiada (Pharmahug) - Flamengo** e **- Copacabana** (U47)
- [ ] É a Pharmahug do jogo original, com remédios; porta para a rua.

Teleporte: **Farmácia do kit (RSB Farmacia S) - Ipanema** e **- Botafogo** (U47)
- [ ] Planta nossa (balcão, prateleiras brancas), porta para a rua, nenhum móvel bloqueando a porta (K33).

Teleporte: **Arpoador: Pedra e Parque Garota de Ipanema** e **Forte de Copacabana - área reservada** (D-49, U48)
- [ ] Na ponta do Arpoador não há mais posto nem prédio na beira do mar: é parque até a água.
- [ ] A área do Forte de Copacabana está livre (parque), esperando o marco.
- [ ] Em geral, nenhum prédio encostado na água do mar ou da Lagoa (sempre sobra um pedaço de chão, praia ou calçada).

Teleporte: **Jardim Botânico - área reservada** e **Parque Lage - área reservada** (D-49, novas em 04/12/2026; também ficaram reservados o Forte de São João, na Urca, e o Aterro do Flamengo)
- [ ] O Jardim Botânico é um parque grande com árvores, sem casas nem lojas dentro, esperando o marco.
- [ ] O Parque Lage está livre (parque), com os prédios só do outro lado da rua.
- [ ] Casas e prédios de apartamento sem porão (U14); se achar um porão, não tem fileira de máquinas de lavar.

## 3. Histórias do jogo (eventos) — ficaram do 1º teste
Os eventos só são sorteados na primeira vez que a área carrega; nem toda zona ganha um.
- [ ] **Avenida diagonal com zona de histórias de estrada** (U43): carro batido, bloqueio, pneu furado etc. em avenida inclinada.
- [ ] **Zona de história de praia - Copacabana** (D-40): guarda-sol, churrasco, toalha etc. na areia.
- [ ] Casas com bagunça/sobrevivente morto aparecem de vez em quando.

## 4. Prédio de apartamento brasileiro (U4, novo em 04/12/2026)

Teleporte: **Predio brasileiro (portaria e apartamento de 1 quarto)**. Há uns 48 iguais pelo mapa (5, 8, 11 ou 14 andares, fachada de grafiato amarela, pêssego, verde ou branca).
- [ ] A portaria tem a mesa do porteiro, sofá e plantas; a porta da rua abre para a calçada.
- [ ] A escada sobe até o último andar sem travar (as escadas alternam de coluna a cada andar).
- [ ] Cada andar tem um apartamento com sala, quarto com cama de casal, banheiro com chuveiro, cozinha e área de serviço com máquina e tanque.
- [ ] O chuveiro, as pias e o tanque dão água; a luz acende pelos interruptores.
- [ ] Parece um prédio brasileiro (anote o que falta: interfone, caixas de correio, varal, grade na frente...).

## 5. Casa brasileira com muro e portão (D-16, novo em 04/12/2026)
Teleporte: grupo `TESTE Rio piloto 2`, ponto "5. Casa brasileira (muro e portao)". Há 4 cores de casa e muro.
- [ ] A casa tem muro em volta do quintal, portão de garagem e portãozinho de grade; os dois abrem e fecham.
- [ ] No muro, do lado da rua, aparecem o interfone com número e o relógio de luz (só nas casas com a frente para o sul ou o leste).
- [ ] Por dentro: sala, cozinha com botijão do lado do fogão, área de serviço com tanque e máquina, banheiro com chuveiro, quarto de casal e quarto com duas camas de solteiro.
- [ ] O tanque, a pia e o chuveiro dão água; a luz acende pelos interruptores.
- [ ] Na frente: garagem de bloquete onde cabe um carro, quintal com cadeiras de fio e espadas-de-são-jorge; grade nas janelas da frente.
- [ ] Na laje: caixa d'água, antena e varal.
- [ ] Parece casa brasileira de subúrbio (anote o que falta).
- [ ] (Viewpoint) Tanque, botijão, cadeiras, caixa d'água, antena e varal aparecem em 3D.
- [ ] As janelas são de correr (abrem para o lado, como as daqui): alumínio na sala e na cozinha, veneziana branca nos quartos. Abrem, fecham, quebram e dá para tirar o vidro.
- [ ] Na frente da casa **não** aparecem caixa de correio americana, canteiro de flores nem cobertura de carro (K74).
- [ ] (Viewpoint) As janelas de correr aparecem em 3D, abertas e fechadas.

## 6. Sobrado de classe alta (D-53, novo em 04/12/2026)
Teleporte: grupo `TESTE Rio piloto 2`, pontos "6. Sobrado de classe alta (Gavea)" e "(Laranjeiras)".
- [ ] Sobrado de 2 andares com telhado de telha (quatro águas), muro, portão de garagem largo (2 carros) e portão social.
- [ ] Térreo: sala de estar, sala de jantar com mesa e cadeiras, lavabo, cozinha, área de serviço com tanque, **quarto e banheiro de empregada**, sala de TV; a escada sobe pelo hall.
- [ ] 1º andar: suíte com banheiro, mais 3 quartos e banheiro social; dá para andar no andar de cima sem buracos.
- [ ] Jardim da frente com churrasqueira de tijolo, mesa e cadeiras de fio.
- [ ] Parece casa de bairro nobre do Rio (anote o que falta).

## 7. Favela no morro (D-53, novo em 04/12/2026)
Teleporte: grupo `TESTE Rio piloto 2`, ponto "7. Favela no morro (Botafogo)". O mapa não tem nomes de favela.
- [ ] Casas coladas de 1 a 3 andares, cada uma de uma cor (reboco, tijolo, bloco), com becos de 1 tile entre elas.
- [ ] Barracos de madeira de 1 cômodo aqui e ali.
- [ ] Toda casa tem porta para o beco ou para a rua; as escadas por dentro levam ao andar de cima.
- [ ] Por dentro: cozinha com fogão, botijão, pia e geladeira; banheiro; quartos com cama.
- [ ] Nas lajes: caixa d'água, varal, antena, churrasqueira, pilha de tijolos e ferro de espera.
- [ ] Nenhuma parede solta, nenhuma casa com parede faltando (K75).
- [ ] O morro em volta continua com mata; as favelas aparecem também na Rocinha, Vidigal, Cantagalo, Providência e outros morros.

## 8. Bairro pobre (D-53, novo em 04/12/2026)
Teleporte: grupo `TESTE Rio piloto 2`, ponto "8. Bairro pobre: casas simples e casinhas coladas" (Catumbi e Rio Comprido).
- [ ] As casas são simples (casa térrea de tijolo, janela de madeira) e algumas quadras são de casinhas coladas, como em favela.
- [ ] Dá para ver a diferença de classe entre um bairro rico (parte 6), um médio (parte 5) e este.

## Resultado do 1º teste (29/11/2026, resumo)
Aprovados e fora do grupo TESTE: quartéis copiados, calçadão de Copacabana, praias de Flamengo, Botafogo e Vermelha, orla sem casas, Leblon emendado no Jardim de Alah, Rua Santa Clara e Túnel Zuzu Angel, prédios de Copacabana, mata do Corcovado. Problemas achados e corrigidos neste 2º teste: redes de vôlei nas calçadas (U45), faixas de pedestre fora do lugar (U46), lojas copiadas que não apareciam (U47), delegacias sem saída (U41), posto e prédio na beira do mar no Arpoador (U48), quadras cortadas pelo calçadão (U50). Opinião registrada: as casas do KnoxMap 1.8.7.2 parecem americanas e coladas; o estilo brasileiro vem do Kit Brasil e do BuildingEd.

## Fora deste mapa (BuildingEd, outro dia)
As peças do Kit Brasil estão dentro do mod, mas não há prédios com elas no mapa. Para testar, é preciso montar no BuildingEd (`ferramentas\knoxmap-1.8.7.2\vendor\PZMappingTools\bin\BuildingEd.exe`):
- CIEP (`kits\lojas\brasil\ciep_01_S.tbx`): janela larga quebra sem vidro, arcos passáveis, loot das salas.
- Casa de laje: portões social e de garagem abrem; tanque dá água.
- Sujeira `overlay_grime` sai com a limpeza; desgaste (`rsb_desgaste_parede_*`) não sai (K40).
- Botequim "Bar Ponto Certo": cadeiras, balcão e cervejeira.
- Viewpoint (T5a): só com a sua autorização.
