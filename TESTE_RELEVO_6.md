# Teste em jogo: Cristo de longe, grade do mirante, túnel e "cidade na altura real" — 6ª rodada (03/12/2026)

O que mudou desde o 5º teste:
- **Cristo de longe (K61):** achamos a causa de verdade. De longe, o Viewpoint sobe as "caixas" por um
  relevo simplificado (um ponto a cada 32 quadrados), que no topo do Corcovado fica bem abaixo do morro:
  a coluna do Cristo ficava enterrada. Agora a coluna sobe o que falta.
- **Mirante (K64):** a grade virou o limite: logo depois dela há um degrau e o morro já começa a cair
  (menos do lado da trilha). O addon agora é a versão **0.3.2**.
- **Túnel Zuzu Angel (K66):** o jogo não tem teto no relevo, então o túnel virou um corte no morro
  (uma vala com paredes), com a rua reta de uma boca à outra.
- **Teste separado "cidade na altura real" (K65):** a cidade fica a 1:15 (mais plana, ruas e casas
  menos tortas) e os morros continuam como estão. Você começa com a versão **normal**; para trocar,
  com o jogo fechado, rode no PowerShell, na pasta do projeto:
  - `.\RSB.bat relevo rio_piloto cidade` (liga o teste)
  - `.\RSB.bat relevo rio_piloto normal` (volta ao normal)

Antes:
- O **ZombieBuddy pergunta de novo** sobre o `RSB_Relevo.jar` (o arquivo mudou): aceite.
- Height do relevo em **0,5**; "Model packs' models within (chunks)" em **16**.

Ao terminar, clique em **Copiar resultado** e cole na conversa.

## 1. Cristo de longe (versão normal)
- [ ] Da praia de Copacabana ou de Botafogo: o Cristo (ou a coluna clara no lugar dele) aparece no alto do Corcovado.
- [ ] Andando para longe, ele continua visível.
- [ ] A coluna não fica flutuando nem grande demais em cima do morro.
- [ ] Ao se aproximar, a troca da coluna pelo Cristo 3D não dá um salto feio.

## 2. Mirante (versão normal)
- [ ] O morro cai logo depois da grade, sem platô (a grade é o limite).
- [ ] O degrau junto da grade não fica feio (sem buraco, sem parede estranha).
- [ ] O chão do mirante continua reto.
- [ ] A trilha continua chegando ao mirante sem paredão novo.

## 3. Túnel Zuzu Angel (versão normal)
- [ ] A rua do túnel não sobe mais a parede: passa reta por um corte no morro.
- [ ] As duas bocas do túnel ligam bem com a rua de fora.

## 4. Teste "cidade na altura real" (rode `.\RSB.bat relevo rio_piloto cidade` com o jogo fechado)
- [ ] A rua torta de Copacabana (69723,65781) ficou menos inclinada de lado.
- [ ] Casas e ruas da cidade, no geral: melhores, iguais ou piores que na versão normal? ______
- [ ] Os morros (Corcovado, Pão de Açúcar, Dois Irmãos) continuam altos e bonitos.
- [ ] A passagem da cidade para o morro não ficou estranha (subida brusca no pé do morro).
- [ ] Qual você prefere para o mapa: normal ou cidade? ______

## 5. Desempenho
- [ ] FPS com o relevo ligado: ______
