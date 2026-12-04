# Guia de prompts do Tripo (modelos 3D do Real Sudeste Brasil)

Criado em 06/11/2026. Complementa a decisão D-29 do plano (Tripo gera o modelo base; o Claude limpa, reduz e registra no Viewpoint).
Os nomes dos botões do Tripo podem mudar com o tempo. Se algo não bater com a tela, vale o que a tela mostra.

---

## 1. Qual caminho usar no Tripo

| Quando | Caminho | Por quê |
|---|---|---|
| Marco famoso com fotos boas (Cristo, Arcos da Lapa, Candelária) | **Foto → 3D** (uma imagem) | Fica mais fiel ao real que descrever por texto |
| Marco importante que será visto de todos os lados | **Multi-vista** (4 imagens: frente, esquerda, costas, direita) | O Tripo 3.1 Multi View aceita as 4 vistas e erra menos na parte de trás. **Só nos planos pagos** (a partir do Professional) |
| Objeto comum (orelhão, quiosque, caixa d'água, banca) | **Texto → 3D** | Rápido, sem precisar de foto |

Regra de ouro: **gerar custa crédito e baixar tem limite no plano grátis** (plano, seção 10). Prepare bem a foto ou o texto antes de gerar, e gire o modelo no visualizador do site antes de baixar.

---

## 2. Como preparar a foto (Foto → 3D)

- Um objeto só, **inteiro** na foto, sem cortar nenhuma parte.
- Fundo simples (céu limpo, parede lisa). Sem pessoas, carros ou cabos na frente.
- Luz suave e pareja, sem sombra forte. Foto de frente ou de 3/4, de altura parecida com a do objeto.
- Boa resolução, sem filtro.
- Para multi-vista: as 4 fotos na mesma distância e luz, com o objeto do mesmo tamanho em todas.
- Licença: fotos suas ou livres (Wikimedia Commons). Crédito ao Tripo na descrição da Workshop (plano, seção 10).

---

## 3. Prompt base (Texto → 3D)

Escreva em **inglês** (costuma funcionar melhor). Troque só o que está entre colchetes.

```
[OBJECT, with its key shapes and proportions], [MATERIALS AND COLORS],
single object, centered, full object visible,
realistic low-poly game asset, clean simple shapes, matte materials,
even neutral lighting, plain white background,
no ground, no shadow, no text, no logos, no people
```

Dicas:
- Descreva **forma, material e cor**, não a história do objeto.
- Diga o que é simétrico ("symmetrical") quando for o caso.
- Evite pedir letras, placas com texto e logos: saem borrados e ainda criam problema de marca.
- Detalhe muito fino (fios, grades finas) some ou vira massa. Peça formas simples.
- Mudou algo? Gere de novo trocando **uma coisa por vez**, para saber o que ajudou.

---

## 4. Ajustes recomendados (na tela do Tripo)

- **Low poly inteligente (Smart Low Poly):** ligado, se o seu plano tiver (no plano grátis não tem).
- **Limite de faces:** comece com cerca de 8.000 para monumentos e 2.000 a 3.000 para objetos pequenos. O Claude simplifica mais no Blender se precisar.
- **Textura:** a padrão basta. O jogo provavelmente só usa a cor, então PBR e qualidade extra não compensam o crédito.
- **Quad mesh:** deixe desligado (só serve para animação).

---

## 5. Exemplos prontos

**Cristo Redentor (foto ou texto; revisado em 03/12/2026)**
```
Christ the Redeemer statue of Rio de Janeiro, Art Deco style, carved from pale grey-white soapstone,
standing upright with both arms stretched perfectly straight out to the sides at shoulder height, forming a cross,
arm span almost as wide as the statue is tall, open hands,
long straight robe with simple vertical folds falling to the feet, cord sash at the waist,
calm face, head slightly bowed forward, short hair,
symmetrical front and back,
standing on a tall square pedestal of light grey stone, pedestal about one quarter of the statue's height,
single object, centered, full object visible from head to the bottom of the pedestal,
realistic low-poly game asset, clean simple shapes, matte stone material, even neutral lighting,
plain white background, no ground, no mountain, no clouds, no shadow, no text, no people
```
- Proporções reais (para o Claude ajustar a escala): estátua 30 m, pedestal 8 m (38 m no total), braços abertos 28 m.
- Se os braços saírem caídos ou tortos: gere de novo trocando só `arms stretched perfectly straight out to the sides at shoulder height` por `arms raised exactly horizontal, like the letter T`.
- Se o pedestal sumir ou sair baixo: troque a linha do pedestal por `on a tall plain square stone block base, clearly visible`.
- Foto ideal (Foto → 3D): de frente e um pouco de baixo, com céu limpo ao fundo, estátua inteira com o pedestal. Se a base aparecer, tudo bem: o Claude corta no Blender. O tamanho no jogo sai do teste T5c.
- Ajustes: limite de ~10.000 faces, textura padrão, quad mesh desligado; baixar em **GLB**.

**Igreja da Candelária (foto ou texto; 04/12/2026)**

> **Não usar (04/12/2026, D-52):** o usuário decidiu que a Candelária é um prédio entrável feito como os do jogo (`candelaria_tbx.py`); só a cúpula e o alto das torres são 3D, feitos em código (`candelaria_cupula.py`). O prompt fica só como referência.
```
Candelaria Church of Rio de Janeiro, large late-baroque and neoclassical Catholic basilica,
long rectangular nave with a tall central dome over the crossing near the back,
dome of pale grey stone with ribs, small round windows and a lantern with a cross on top,
main facade facing forward with two tall square bell towers, one on each side of the entrance,
each tower with arched belfry openings and a small bulb-shaped cap with a cross,
three arched entrance doors, triangular pediment and scroll details between the towers,
walls of light grey and cream stone with white trim, dark grey roofs,
symmetrical left and right, whole building visible from the front steps to the top of the dome,
single object, centered, full object visible,
realistic low-poly game asset, clean simple shapes, matte stone materials, even neutral lighting,
plain white background, no ground, no street, no trees, no cars, no shadow, no text, no people
```
- Medidas reais (para o Claude ajustar a escala): cúpula com cerca de 62 m de altura e 17 m de diâmetro por fora; duas torres na fachada. O tamanho no jogo depende da decisão sobre o marco (D-51).
- Foto ideal (Foto → 3D): a fachada vista de frente e um pouco de lado (3/4), com as duas torres e a cúpula aparecendo atrás. Evite fotos de baixo, muito perto: a cúpula some atrás da fachada.
- Se a cúpula sair no meio da nave ou baixa demais: acrescente `the dome is the tallest part of the building, clearly higher than the two towers`.
- Ajustes: limite de ~10.000 faces, textura padrão, quad mesh desligado; baixar em **GLB**.

**Arcos da Lapa (foto/multi-vista, ou texto)**
```
white colonial stone aqueduct viaduct, two tiers of round arches,
six large arches on the lower tier and eleven smaller arches on the upper tier,
flat top with a railing, weathered cream-white plaster, dark openings,
single object, centered, full object visible,
realistic low-poly game asset, matte materials, even neutral lighting, plain white background,
no ground, no shadow, no text, no people
```

**Orelhão (texto)**
```
Brazilian public payphone booth called orelhão, large half-egg-shaped fiberglass hood
mounted on a short grey metal post, painted orange-yellow, small dark opening in front,
single object, centered, full object visible,
realistic low-poly game asset, clean simple shapes, matte materials,
even neutral lighting, plain white background, no ground, no shadow, no text, no logos, no people
```

**Quiosque de praia (texto)**
```
small Brazilian beach kiosk, rectangular snack bar with brick walls,
open front with a wooden counter, thatched palm-leaf roof, wooden posts,
single object, centered, full object visible,
realistic low-poly game asset, clean simple shapes, matte materials,
even neutral lighting, plain white background, no ground, no shadow, no text, no logos, no people
```

**Caixa d'água (texto)**
```
round blue plastic water tank with a small grey lid, short cylinder shape,
sitting on a flat concrete slab, single object, centered, full object visible,
realistic low-poly game asset, clean simple shapes, matte materials,
even neutral lighting, plain white background, no ground, no shadow, no text, no logos
```

Outros bons candidatos no mesmo molde: banca de jornal, ponto de ônibus, carrinho de pipoca, banco do calçadão, poste de luz brasileiro, container de lixo, placa de rua (sem texto).

---

## 6. Como pedir ao Claude (em português)

Se não quiser montar o prompt sozinho, mande algo assim:

> Claude, preciso de um modelo no Tripo de **[objeto]**. Tenho **[uma foto / 4 fotos / nenhuma foto]**. Me dê o prompt em inglês, a configuração recomendada e como devo escolher as fotos.

Depois de gerar e baixar (de preferência em **GLB**; OBJ ou FBX também servem), mande:
1. O arquivo.
2. O nome do objeto.
3. A **altura real em metros** (ex.: orelhão ≈ 2 m). O Claude ajusta a escala.

O Claude confere o modelo nas 4 direções (frente, direita, costas, esquerda), simplifica no Blender, ajusta a escala e registra no Viewpoint. Primeiro mostra o resultado; só refaz se você pedir.

---

## 7. Cuidados

- **Itens do D-32 (tiles e modelos decorativos de drogas):** ainda é só proposta. Não gerar nada disso antes da sua aprovação. Antes, conferir as regras de conteúdo da Workshop e as do Tripo, porque no plano grátis os modelos ficam públicos na galeria do Tripo.
- **Sem marcas e sem texto** nos modelos (logos, placas, nomes de empresas).
- **Sem veículos** (D-20: o mapa não traz veículos novos).
- Todo objeto precisa aparecer bem em 3D no Viewpoint e sem mudar nada no isométrico (D-07).
- Cada modelo novo entra no Registro do plano (nome, fonte da foto ou do prompt, data).

---

## 8. Fontes consultadas (06/11/2026)

- Guia da família Tripo (Scenario): https://help.scenario.com/articles/4692888910-tripo-family-the-complete-guide
- Tripo 3.1 e Multi View (Scenario): https://www.scenario.com/blog/tripo-image-to-3d-model-ai-2026
- Tripo P1 (ComfyUI): https://docs.comfy.org/tutorials/partner-nodes/tripo/tripo-p1
