# Teste em jogo: Cristo (T5c) e relevo do Corcovado (Etapa 2.7) — 03/12/2026

Mapa `rsb_rio_piloto` reinstalado na madrugada de 03/12/2026 com:
- o Cristo com o pedestal de pedra cinza-clara (como o real);
- o **relevo visual** da Zona Sul no Viewpoint: Corcovado, Pão de Açúcar, Urca, Dois Irmãos e o resto
  dos morros com a altura real em 1:10 (D-27). Só visual: o jogo continua plano; no isométrico nada muda.

O relevo vem num **addon opcional** novo, `Real Sudeste Brasil - Relevo (Viewpoint)` (pasta
`Zomboid\mods\rsb_relevo`), em Java pelo ZombieBuddy (D-26). O mapa continua funcionando sem ele.

Marque `[x]` no que der certo e anote o que der errado (o que viu, onde, print se puder).
Ao terminar, **feche o jogo** e avise o Claude: ele lê o `console.txt` (linhas `[RSB Relevo]`).

## Antes de começar
- [ ] No menu **Mods**, ativos: `Viewpoint`, `ZombieBuddy`, `RSB Etapa 2 - Rio (Centro e Zona Sul)` e
      `Real Sudeste Brasil - Relevo (Viewpoint)`. Só um mapa RSB ativo (J3).
- [ ] Ao abrir o jogo, o **ZombieBuddy pergunta se pode carregar o `RSB_Relevo.jar`** (não é assinado):
      aceite. (Se não perguntar e o relevo não aparecer, me avise.) O addon foi corrigido às 13h15 de
      03/12/2026 (K56, o Viewpoint parava no carregamento): como o arquivo mudou, ele pergunta de novo.
- [ ] **Jogo novo**, em modo debug (teleporte: botão direito no chão → **RSB Teleporte** → **TESTE**).
- [ ] No Viewpoint (tecla Delete) → **World** → aba **Detail**: **Terrain relief** marcado e
      **Far world up to (blocks)** maior que 0 (o seu está em 32). Já estavam assim nas suas configurações.

## 1. Cristo (T5c, 2ª parte)
Teleporte: **Cristo Redentor - mirante no topo do Corcovado**
- [ ] Isométrico: o Cristo inteiro, sem emendas, frente para o leste (para o mar/Botafogo).
- [ ] Isométrico: não dá para atravessar o pedestal andando.
- [ ] Viewpoint: o pedestal agora é **cinza-claro**, com placas de pedra (não mais branco estourado).

## 2. Relevo do Corcovado (Viewpoint ligado)
Ainda no **mirante do Cristo**:
- [ ] Olhando para fora do mirante, a cidade fica **lá embaixo** (o chão sob a câmera é sempre a
      referência: do alto do Corcovado, tudo desce).
- [ ] Ao longe, o **Pão de Açúcar** e a Urca aparecem como morros; a Lagoa e Copacabana embaixo.
- [ ] O Cristo e o mirante ficam no **topo**, sem afundar nem flutuar.
- [ ] Teleportes **Trilha do Corcovado - meio da subida** e **Estacionamento das Paineiras**: o personagem acompanha a encosta
      (sem "voar" nem entrar no chão).

Teleporte: **um lugar plano da cidade** (ex.: Copacabana ou Botafogo)
- [ ] O Corcovado aparece **como morro alto** no horizonte, com o Cristo em cima.
- [ ] Ruas e prédios da parte plana continuam normais (sem degraus, rampas ou prédios tortos).
- [ ] O mar continua normal (sem buracos ou paredes de água).

## 3. Altura (1:10 ou 1:15, D-27)
- [ ] Com o **Height (times its own)** no padrão (**0,5**), o morro está em **1:10**
      (Corcovado ≈ 70 quadrados de altura). Para ver **1:15**, ponha em **0,33**. Fica em Delete →
      **Debug** → aba **Relief**. Nessa aba, não clique em **Rebake** nem em **Back to shipped**.
      Qual ficou melhor? ______
- [ ] FPS com o relevo ligado: ______ (e desligado: ______)

## 4. Sem o addon
- [ ] Desative `Real Sudeste Brasil - Relevo` e entre de novo: tudo plano como antes, nada quebrado.

## Se der problema
- Jogo fechou sozinho: veja se não foi o J5 (DLSS do Viewpoint; já está desligado).
- Relevo não aparece: me mande o `console.txt` (procuro `[RSB Relevo]` e `ZombieBuddy`).
