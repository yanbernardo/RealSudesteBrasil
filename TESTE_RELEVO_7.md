# Teste em jogo: mirante, mãos do Cristo, túnel, Pão de Açúcar e Cristo de longe — 7ª rodada (03/12/2026)

O que mudou desde o 6º teste:
- **Mirante (K64):** os degraus foram tirados (deixavam o buraco). A grade fica na borda do piso, e o
  morro estava começando a cair um pouco antes dela. Agora o chão fica plano até a grade, e o Cristo
  andou **1 tile para o leste**, para a grade cair bem nos pontos do relevo: o morro cai junto da grade
  (sobra no máximo 1 tile em dois lados).
- **Dedos do Cristo:** você tinha razão, não era o modelo. O Viewpoint levanta cada peça pela altura do
  chão embaixo dela, e as mãos (que passam da grade) ficavam em cima do morro que caía. Agora o chão
  embaixo das mãos fica na altura do mirante.
- **Túnel Zuzu Angel (K66):** o corte agora segue a rua de verdade (não só o traçado), com o fundo
  plano e as paredes inclinadas (45°), sem serrote.
- **Pão de Açúcar (K67):** o morro mais alto ficou mais encorpado (mesma altura, encostas menos
  íngremes). A rua que subia entre ele e o Morro da Urca foi tirada (era uma ligação inventada pelo
  gerador).
- **Teste "cidade":** a passagem da cidade para o morro ficou mais gradual.
- **Cristo de longe (K61):** achamos que, até uns 640 quadrados, o Viewpoint não desenha as "caixas"
  de longe, só a figura das peças. O addon (versão **0.3.3**) agora escreve no console se as peças do
  Cristo chegam a ser desenhadas de longe. **Pode ser que ele ainda não apareça**: este teste é para
  descobrir onde ele se perde.

Antes:
- O **ZombieBuddy pergunta de novo** sobre o `RSB_Relevo.jar` (o arquivo mudou): aceite.
- O jogo começa na versão **normal** do relevo. Para o teste da cidade, com o jogo fechado:
  `.\RSB.bat relevo rio_piloto cidade` (e `normal` para voltar).
- O Cristo andou 1 tile: use o teleporte "Cristo Redentor" de novo.

Ao terminar, clique em **Copiar resultado** e cole na conversa.

## 1. Mirante e Cristo
- [ ] O chão do mirante fica reto até a grade, sem buraco e sem o personagem afundar.
- [ ] O morro cai junto da grade (sem platô).
- [ ] As mãos e os dedos do Cristo ficam inteiros, na altura dos braços.
- [ ] A trilha continua chegando ao mirante sem paredão.

## 2. Túnel Zuzu Angel
- [ ] A rua passa por um corte no morro, com chão reto e sem subir parede.
- [ ] As duas bocas ligam bem com a rua de fora.

## 3. Pão de Açúcar
- [ ] O morro mais alto ficou mais encorpado (e ainda bonito).
- [ ] A rua que passava entre o Pão de Açúcar e o Morro da Urca sumiu.
- [ ] A Praia Vermelha e a Urca continuam com as ruas certas.

## 4. Cristo de longe
- [ ] Da praia de Copacabana ou de Botafogo, aparece alguma coisa do Cristo no alto do Corcovado? ______
- [ ] Andando para bem longe (mais de 640 quadrados), aparece uma coluna clara no lugar do Cristo? ______

## 5. Teste "cidade" (opcional, com `.\RSB.bat relevo rio_piloto cidade`)
- [ ] A passagem da cidade para o morro ficou mais suave (inclusive perto do Zuzu Angel).
- [ ] Qual você prefere agora: normal ou cidade? ______

## 6. Desempenho
- [ ] FPS com o relevo ligado: ______
