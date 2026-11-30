# Teste em jogo do Rio piloto (`rsb_rio_piloto`)

Versão instalada em **29/11/2026** no PC potente: KnoxMap 1.8.7.2 (D-48), jogo 42.21.
Marque `[x]` no que der certo e anote o que der errado (o que viu, onde, print se puder).
Ao terminar, **feche o jogo** e avise o Claude: ele lê o `console.txt` com o `conferente-mapa`.

## Antes de começar
- [x] No menu **Mods**, só o `RSB Etapa 2 - Rio (Centro e Zona Sul)` ativo entre os mapas RSB (J3).
- [x] **Jogo novo** (save antigo não pega o mapa novo, D-34).
- [x] Jogo em **modo debug**, para o teleporte: botão direito no chão → menu **RSB Teleporte** → grupo **TESTE**.

## 1. Geral
- [x] O mapa carrega, você nasce numa casa, há loot, móveis e zumbis.
- [x] Mapa do jogo (tecla M): visão de satélite e legenda como a do mapa original (polícia e bombeiros sem cor de casa).
- [~] FPS normal andando e de carro; anote se trava ao teleportar (U29) e quanto tempo. 
Testei o teleporte. Ele trava mas não por muito tempo, aparentemente alguns segundos até que carregue tudo.

## 2. O que a versão nova do KnoxMap mudou (D-48)
Teleporte: **Casas maiores - garagem/varanda/cerca do KnoxMap 1.8.7.2**
- [~] Casas: apareceu garagem colada na casa, carport (cobertura de carro com postes), varanda na frente, deck nos fundos ou ar-condicionado na parede? Se sim, fica feio ou destoa do Rio?
Não vi garagens coladas nem esse carport. Varanda da frente até tem mas tem redes de vôlei cortadas. Tem ar condicionado mas não acho q teve espaços para gerar deck nos fundos. Fica um pouco feio pq é bem colado e americanizado. O estilo de construção distoa muito do Rio de Janeiro.
- [x] Hall de entrada e porão das casas: os cômodos fazem sentido? Algum móvel estranho (ex.: piano, academia no porão)?
- [x] Calçadas: postes, lixeiras, hidrantes, caixas de correio, canteiros. Estão demais ou atrapalham?
Fazem sentido mas tem a questão das redes de vôlei 
- [x] Ruas: avenidas e ruas internas com a mesma largura de antes, com calçada.
Até que sim, porém o meio fio está esquisito em alguns lugares. Muitas copias como se fosse uma faixa de pedestre ou algo do tipo. Coloquei uma foto no prompt que mandei.

## 3. Prédios copiados do jogo original (D-38, U22, U41)
- [x] **Quartel copiado A - portões para a rua**: prédio inteiro, portões da garagem abrindo para a rua.
- [x] **Quartel copiado B - perto da orla**: idem.
- [~] **Delegacia com estacionamento - Catete** e **- Leblon**: prédio inteiro; a cerca de arame nova em volta do estacionamento; dá para tirar um carro de lá (U41)?
Tem cerca na do catete só na parte de trás. até da pra tirar o carro porém a driveway não vai até a rua. Tem uma casa na frente que a impede.
A do Leblon tem a mesma situ.
- [ ] **Mercado copiado do jogo**: prateleiras com comida, caixa, porta para a rua.
Acho que o mercado acabou sendo gerado pelo Knox map. Não parece com nada com vi no jogo. Só tinham estantes de revistas e uma geladeira dupla e balcões, sem gandolas para comidas ou algo do tipo.
- [ ] **Farmácia copiada (Pharmahug) - norte** e **- centro**: loot de farmácia (remédios).
A situação do mercado se repete aqui
- [ ] **Farmácia do kit (RSB Farmacia N) - centro** e **- perto da orla**: planta nossa, porta para a rua, nenhum móvel bloqueando a porta (K33).
Não existe ou a situação do mercado se repete.

## 4. Rio: orla, praias e ruas
- [X] **Calçadão de Copacabana - meio**, **- troca de direção** e **- perto do Leme** (D-45): pedra portuguesa em ondas, sem emenda feia, encostado no asfalto.
- [X] **Praia do Flamengo**, **Praia de Botafogo** e **Praia Vermelha** (D-44): faixa de areia, com a ponta afinando até a terra.
- [~] **Quadra de vôlei na areia - Copacabana** (U44): rede e linhas brancas em volta.
Elas até aparecem mas as vezes estão cortadas por calçadas
- [X] **Orla sem casas** (Leblon, Ipanema, Copacabana) e **Orla do Leblon emendada no Jardim de Alah** (U30): avenida contínua, sem casas na areia.
- [Xmm] **Rua Santa Clara moldada em trechos retos** (D-43) e **Túnel Zuzu Angel ligado** (U28).
- [X] Copacabana tem prédios altos o bastante? Ainda parece vazia (U19, U36)?
- [X] Corcovado (grupo dos marcos: **Cristo Redentor**): mata com clareiras, sem ser fechada demais (U23).

## 5. Histórias do jogo (eventos)
Os eventos só são sorteados na primeira vez que a área carrega; nem toda zona ganha um.
- [ ] **Avenida diagonal com zona de histórias de estrada** (U43): carro batido, bloqueio, pneu furado etc. em avenida inclinada.
- [ ] **Zona de história de praia - Copacabana** (D-40): guarda-sol, churrasco, toalha etc. na areia.
- [ ] Casas com bagunça/sobrevivente morto aparecem de vez em quando.

Não deu para testar os eventos. Deixaremos para outra hora.

## Fora deste mapa (BuildingEd, outro dia)
As peças do Kit Brasil estão dentro do mod, mas não há prédios com elas no mapa. Para testar, é preciso montar no BuildingEd (`ferramentas\knoxmap-1.8.7.2\vendor\PZMappingTools\bin\BuildingEd.exe`):
- CIEP (`kits\lojas\brasil\ciep_01_S.tbx`): janela larga quebra sem vidro, arcos passáveis, loot das salas.
- Casa de laje: portões social e de garagem abrem; tanque dá água.
- Sujeira `overlay_grime` sai com a limpeza; desgaste (`rsb_desgaste_parede_*`) não sai (K40).
- Botequim "Bar Ponto Certo": cadeiras, balcão e cervejeira.
- Viewpoint (T5a): só com a sua autorização.
