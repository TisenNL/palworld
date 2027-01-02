# Posição live do jogador (leitura de memória, sem Overwolf)

Documento de referência para retomar/refazer o trabalho sem começar do zero.
Nunca registre coordenadas reais em logs/commits; use apenas `status`, `mapZone` e presença.

## Resumo

O helper Python lê, **somente leitura** (`PROCESS_VM_READ`, nunca escreve), a memória de
`Palworld-Win64-Shipping.exe` e expõe `GET /player-position/state`. O frontend faz polling,
desenha um marcador azul no Leaflet e centraliza o mapa (`panTo`, sem animação) no jogador.
Não depende do Overwolf nem de anticheat bypass. Só funciona na build validada.

## Fluxo de dados

1. [server/player_position.py](../server/player_position.py) `read_palworld_position()` → dict de status.
2. [server/coord_tooltip.py](../server/coord_tooltip.py) serve `/player-position/state` (valida Host/Origin como as demais rotas).
3. [vite.config.ts](../vite.config.ts): rota `/player-position` no proxy de dev (rota nova de helper = adicionar lá).
4. [src/services/api.ts](../src/services/api.ts) `getPlayerPositionState()`; schema Zod em [src/types/server.ts](../src/types/server.ts).
5. [src/stores/serverHud.ts](../src/stores/serverHud.ts): `pollPlayerPosition` (250 ms se `ready`, senão 1,5 s; auto-reagenda).
6. [src/views/MapView.vue](../src/views/MapView.vue): mostra status e passa `:player-position`.
7. [src/components/map/LeafletMapView.vue](../src/components/map/LeafletMapView.vue) `syncPlayerPosition()`: converte
   `gameX/gameY` com `toLatLng(getMapWindow(zone), …)`, cria/move o marcador e `panTo`. Observa `[mapZone, playerPosition]`;
   remove o marcador se a zona do jogador ≠ zona exibida.

## Status retornados

`ready`, `not_running`, `access_denied`, `unsupported_build`, `waiting_for_player` (no menu/carregando),
`unsupported` (não-Windows ou Python 32-bit), `probe_error`. Em `ready` há `mapZone` (`palpagos` | `world-tree`),
`gameX`, `gameY`, `gameZ`.

## Algoritmo de leitura (build validada)

Build: Steam `27405241`, SHA-256 do exe
`5b9238f4d504d15d8906fa4834fc33c6347d868013c66de0ac839111370b13d8`
(`SUPPORTED_EXECUTABLE_SHA256`). Hash diferente → `unsupported_build`, sem ler nada.

1. Acha o processo (`Module32*`/toolhelp) e abre com `PROCESS_VM_READ | QUERY_INFORMATION`.
2. Confere o hash do exe em disco (cacheado por path/size/mtime).
3. Procura **no exe em disco**, só em seções executáveis, a assinatura única
   `48 8B 05 ?? ?? ?? ?? EB 05` (`mov rax,[rip+rel32]; jmp +5`). Deve haver exatamente 1 ocorrência.
   O rel32 resolve o RVA do ponteiro `GWorld` (cacheado em `_GWORLD_RVA_CACHE`).
4. Pega a base do módulo no processo e **valida os 9 bytes da assinatura em memória**.
5. Lê `GWorld` e segue a cadeia (cada ponteiro validado: 0x10000..0x7FFF_FFFF_FFFF, alinhado a 8):

| Passo | Offset |
|---|---|
| World → OwningGameInstance | `+0x1B8` |
| GameInstance → `TArray LocalPlayers` (data, count, capacity; exige 1≤count≤capacity≤8) | `+0x38` |
| LocalPlayer[0] → PlayerController | `+0x30` |
| PlayerController → Pawn (actor) | `+0x330` |
| Actor → ponteiro 1 | `+0x30` |
| objeto 1 → ponteiro 2 | `+0x2D0` |
| objeto 2 → `RootComponent` | `+0x198` |
| `RootComponent` → vetor de 3 `double` (x, y, z; unidades UE em cm), translação de `ComponentToWorld` | `+0x260` |

6. Sanidade: valores finitos, `-100_000 ≤ z ≤ 1_000_000`, e (x,y) dentro de uma das caixas:
   - Palpagos `x∈[-1_099_400, 349_400]`, `y∈[-724_400, 724_400]`
   - World Tree `x∈[347_351.5, 689_148.5]`, `y∈[-818_197, -476_400]`

   (World Tree é testada primeiro porque as caixas se sobrepõem em x.)

Constantes ficam no topo de `player_position.py`.

### Câmera (usada pela seta 3D)

`PlayerViewReader` mantém uma única sessão validada aberta e relê a cadeia a cada quadro (~0,1 ms).
A partir do mesmo PlayerController:

| Passo | Offset |
|---|---|
| PlayerController → `PlayerCameraManager` | `+0x348` |
| `PlayerCameraManager` → `CameraCachePrivate` (`+0x22B0`) → `POV` (`+0x10`) | `+0x22C0` |
| `POV.Rotation` (3 `double`: pitch, yaw, roll em graus) | `+0x18` |
| `POV.FOV` (`float`) | `+0x30` |

Offsets obtidos dos metadados de reflexão do Unreal. Validação ao vivo: pitch/yaw iguais ao
`ControlRotation` do controller (`+0x308`) girando a câmera, e FOV coerente. Yaw 0 = +X (norte do
mapa) e cresce em sentido horário, para +Y (leste).

## Ovos carregados

[server/live_eggs.py](../server/live_eggs.py) usa a mesma sessão read-only e a mesma build validada.
`GET /live-eggs/state` lê os ovos selvagens carregados perto do jogador e guarda cada ovo visto
em `.cache/live-eggs.json`. O Pal e a posição ficam no cache até o ovo ser pego ou outro ovo
ocupar o mesmo ninho. Sair da área carregada não apaga o ovo, então a seta ainda consegue
navegar até ele. A coleta é confirmada quando o jogador está perto do ninho e o ovo não está
mais carregado.

Cadeia, nesta build:

| Passo | Offset |
|---|---|
| UWorld → Levels | `+0x170` |
| ULevel → Actors | `+0x98` |
| ator do ovo → MapObjectModel | `+0x3C0` |
| modelo → ConcreteModel | `+0x238` |
| concreto → ModuleRepInfoArray | `+0xC8`, itens em `+0x108` |
| item do módulo → Module | `+0x10`, stride `0x18` |
| módulo → TargetContainer | `+0x78` |
| container → ItemSlotArray | `+0x70` |
| slot → ItemId dinâmico | `+0x134` |
| UWorld → coleção de subsystems | `+0x7E0` |
| coleção → PalDynamicItemWorldSubsystem | `+0x218` |
| subsystem → DynamicItemDataMap_InServer | `+0xB0`, stride `0x30` |
| registro do ovo → CharacterID | `+0x70` |

O prefixo `BOSS_` marca Alpha. O `SaveParameter` do ovo no chão fica vazio. A pool de FName fica no RVA `0x90F4650` e precisa continuar resolvendo `None` no índice 0. Update do jogo exige revalidar estes offsets junto com o hash.

## Live tracking

[server/live_tracking.py](../server/live_tracking.py) percorre os mesmos atores carregados e expõe `GET /live-tracking/state`. Pals selvagens usam `CharacterParameterComponent` em `+0x638`, `SaveParameter` em `IndividualParameter+0x3E0` e o controller em `+0x140`. Só entra `BP_MonsterAIController_Wild_C`: pals de base usam `BP_MonsterAIController_BaseCamp_C` e ficam sem `OwnerPlayerUId`. HP atual (`FFixedPoint64` em `SaveParameter+0x78`) `<= 0` sai da lista e de `GET /live-tracking/present`. Sombras de pesca usam `CharacterSaveParameter` em `+0x2B0`; o nome da blueprint é só a malha da sombra. Baús e junk piles leem o `PalMapObjectItemContainerModule` e o `StackCount` do slot em `+340`. Salvage ativo é o ator `TreasureBox_FishingJunkSpot`; o marcador `FishingJunkSpot` inativo fica de fora. O conteúdo usa o mesmo container dos baús. `VisibleContent` fica de fora da aba Treasures. Track nearest consulta `GET /live-tracking/present` no ator atual e aponta a seta no próximo assim que ele some da memória. Sem escrita de memória.

## Seta 3D no jogo

[server/direction_arrow.py](../server/direction_arrow.py) desenha uma janela transparente própria, sempre
no topo e que ignora mouse e foco (`WS_EX_LAYERED | TRANSPARENT | NOACTIVATE`, `UpdateLayeredWindow`).
Nada é injetado no jogo.

- Rotas: `POST /direction-arrow/start` (`gameX`, `gameY`, `gameZ` opcional, `label`),
  `POST /direction-arrow/stop`, `GET /direction-arrow/state`.
- Ao chegar (até 4 m na horizontal e 6 m na vertical), mostra "Arrived" por 3 s e desliga sozinha.
  `stopOnArrival: false` no `start`, ou `POST /direction-arrow/options` com a seta ativa, desativa isso.
- Direção = `atan2(dy, dx) - yaw da câmera`. O prisma 3D é projetado com perspectiva em Python/Pillow.
- Some quando o Palworld perde o foco, quando o cursor do mouse está visível (menus, mapa e
  inventário) ou quando o alvo está no outro mapa.
- Pontos de spawn não têm altitude nos dados: a seta mostra só a distância horizontal.
- Requer o jogo em janela ou tela cheia sem borda; tela cheia exclusiva cobre qualquer overlay.

## Como foi descoberto (metodologia, para repetir após update do jogo)

1. Havia só uma coordenada antiga no log do Overwolf; o acesso read-only ao processo foi confirmado.
2. Calibração incremental com o usuário parado/andando em locais conhecidos ("pronto" a cada passo), lendo
   um ator de referência (via Overwolf app) e achando o vetor de 3 doubles em `+0xA18` (cadeia `+0x30 → +0x2D0 → +0xA18`).
3. Validação de movimento: coordenada muda ao andar e fica estável parado; valores dentro das caixas dos mapas.
4. Remoção do Overwolf: achar `GWorld` por assinatura estática no exe (em vez de endereço do ator), seguir a
   cadeia UE padrão até o pawn local e **comparar com o ator de referência anterior no processo ativo**; bateu.
5. Só então o hash da build foi fixado como guarda.

### Após atualização do Palworld (build nova → `unsupported_build`)

1. Calcular o novo SHA-256 do exe (nunca ler memória antes de validar).
2. Reencontrar a assinatura `GWorld` (as constantes `GWORLD_SIGNATURE_*`); se não for única, achar outra
   instrução `mov reg,[rip+rel32]` que referencia o ponteiro global do `UWorld` (ex.: via dump de UE4SS/offset dumper).
3. Revalidar cada offset da tabela com o jogo parado e depois andando (coordenada coerente com o mapa).
   Revalidar também os offsets da câmera.
4. Atualizar hash + constantes, rodar `py -3 -m unittest tests.test_player_position` e o E2E.
   Não usar varredura indiscriminada da memória.

## Bugs já corrigidos (não repetir)

- Na build Steam `27405241`, o antigo vetor do objeto 2 em `+0xA18` deixou de representar a posição
  do jogador, embora ainda passasse nas verificações de limites do mapa. A cadeia até o personagem
  continuou válida. A leitura agora usa a transformação mundial do `RootComponent`, confirmada pelos
  metadados de reflexão do Unreal e comparada com outros campos de posição do personagem.

- `L.Marker` não tem `bringToFront` → usar `setZIndexOffset`.
- Marcador não sumia ao trocar de zona → watcher precisa observar `mapZone` **e** `playerPosition`.
- Polling parava após a 1ª consulta: `pollPlayerPosition` chamava `stopPlayerPositionPolling()` (desliga o polling). Não chamar.
  Teste de regressão em `tests/batchMark.spec.ts`.
- ESLint `vue/return-in-computed-property`: switch de computed precisa de `default`.

## Efígies coletadas

O companion lê a memória do processo. Aqui o progresso vem do save local, só leitura:
`%LOCALAPPDATA%\Pal\Saved\SaveGames\<conta>\<mundo>\Players\*.sav`.
O campo `RelicObtainForInstanceFlag` guarda as efígies Lifmunk. Os outros tipos, inclusive Relaxaurus,
ficam em `RelicObtainForInstanceFlagByType`. Os dois mapas entram na leitura.
`tools/data/effigy-instances.json` liga 406 desses GUIDs à posição do marcador; 1 efígie do mapa
não tem par no catálogo e continua visível. `GET /save-progress/effigies` devolve os ids.
O mapa marca essas efígies e, por padrão, esconde. O save só grava no autosave, então uma
efígie pega agora pode levar alguns minutos para sumir.

## Testes

- `py -3 -m unittest tests.test_player_position` (também em `npm run test:server`) — assinatura, cadeia de ponteiros, zonas, guardas.
- `npx vitest run tests/batchMark.spec.ts` — polling contínuo do store.
- `npx playwright test tests/e2e/map-locations.spec.ts` — marcador só na zona certa e centralizado (<3 px do centro).
- Verificação manual: com o jogo aberto em mundo, `curl http://127.0.0.1:8765/player-position/state` deve dar `ready`
  (imprimir só `status`/`mapZone`).

## Requisitos e limites

- Windows, Python **64-bit**, helper rodando (`py -3 run.py`), jogo em um mundo carregado.
- Se o jogo rodar elevado e o helper não, pode retornar `access_denied`.
- Sem escrita em memória, sem injeção; mantenha assim.
