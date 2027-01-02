# Arquitetura e armadilhas do Palworld Checklist

Referência para o agente. O `AGENTS.md` da raiz fica curto de propósito; leia este arquivo quando a tarefa tocar helper, save, mapa, progresso ou dados gerados.

## Processos e rotas

- Dois processos, uma origem em produção: o helper Python serve `dist/` em **:8765**, então o frontend usa caminhos relativos (`apiBase` é `''`).
- Em dev, o Vite só faz proxy das rotas do helper listadas em `helperRoutes` (`vite.config.ts`) para 8765. `proxy.on('error')` engole falha para o mapa funcionar com o helper offline. **Rota nova do helper entra nessa lista.**
- Única env var: `VITE_HELPER_URL`. Não existe `.env*`.
- O helper valida `Host` e `Origin` contra `ALLOWED_LOCAL_HOSTS` (`server/coord_tooltip.py`) e nunca envia `Access-Control-Allow-Origin: *`. Sem isso qualquer página poderia dirigir a automação ou ler/escrever `/progress`. Origem nova de dev exige editar esse conjunto.

## Companion, save e seta

- Posição live, ovos carregados, câmera e procedimento após update do jogo: `docs/live-player-position.md`.
- Posição live (`server/player_position.py`) é só leitura, exige SHA-256 validado do executável, resolve o mundo Unreal por uma assinatura única e segue a cadeia validada. Não usa Overwolf e não pode virar varredura irrestrita de memória.
- Ovos (`GET /live-eggs/state`, `server/live_eggs.py`) usam a mesma sessão. O Pal vem do slot do ovo carregado e do registro dinâmico, não do save nem do tipo do ovo. Depois da primeira leitura, o helper guarda o ovo em `.cache/live-eggs.json` até a coleta ou até outro ovo ocupar o mesmo ninho. O frontend continua listando e apontando a seta para ovos lembrados fora da área carregada.
- Efígies coletadas vêm do save local (`server/save_progress.py`), só leitura. O `Players/*.sav` mais novo é descomprimido (`PlZ` zlib ou `PlM` via `pyooz`). GUIDs saem de `RelicObtainForInstanceFlag` e `RelicObtainForInstanceFlagByType`. Casamento: `tools/data/effigy-instances.json`. Uma efígie do catálogo não tem marcador. Rota: `GET /save-progress/effigies`. Testes: `py -3 -m unittest tests.test_save_progress`.
- Sync das Lists (`GET /save-progress/lists`) lê o mesmo save e marca ids via `tools/data/list-save-catalog.json`. Com "Read progress from save" marcado, essas categorias seguem o save e substituem marcas manuais. Eye of Cthulhu não entra em `NormalBossDefeatFlag`; a lista marca `eye-of-cthulhu-45` quando `PalCaptureCount` de `YakushimaBoss001` é maior que zero. Dungeons, camps, oil rigs e coletáveis que renascem não são marcados por contagem ou fog-of-war. Rebuild: `py -3 tools/build_list_save_catalog.py <fast-travel-guids.json> <pois.json>`.
- "Guide to nearest" nas Lists aponta a seta 3D para o item não marcado mais próximo do filtro atual e retargeta depois da marcação, inclusive quando o save registra o pickup.
- No mapa, fast travel e watchtowers de Palpagos ficam visíveis com o filtro ligado: descobertos acesos, não descobertos esmaecidos.
- Portais de dungeon (`GET /save-progress/dungeons`) leem `DungeonPointMarkerSaveData` do `Level.sav` ao lado do save de jogador mais novo. Ativo quando `ConnectedDungeonInstanceId` é não-zero; cooldown quando o GUID é zero. Casamento: `tools/data/dungeon-instances.json`. Rebuild: `py -3 tools/build_dungeon_catalog.py <navigation.json>`.
- A seta 3D (`server/direction_arrow.py`) é janela layered click-through alimentada por `PlayerViewReader`. Não injeta nem escreve no jogo. Desenha em thread própria com Win32 cru, não Tk. Testes: `py -3 -m unittest tests.test_direction_arrow`.

## Frontend

- `src/domain/` é lógica pura (sem Vue/Pinia). Coverage mede só `src/domain/**` + `src/stores/**`.
- Schemas Zod ficam ao lado dos tipos em `src/types/*.ts` e validam servidor + dados. Exceções: o JSON de marcadores de 3,4 MB só é validado em `import.meta.env.DEV` (`src/stores/opggMap.ts`); POSTs de progresso são caminhos relativos hardcoded que passam por `sendBeacon`/`keepalive` (`src/stores/checklist.ts`), fora de `src/services/api.ts`.
- Stores Pinia são setup-style. Uma store instancia outra dentro de action — padrão existente.
- Rotas: views lazy em `src/router.ts`; links duplicados à mão em `src/components/layout/AppShell.vue`. Rota nova = editar os dois. Dark mode forçado (`app-dark` + `darkModeSelector` do PrimeVue).
- `noUncheckedIndexedAccess` e `exactOptionalPropertyTypes` explicam o uso de `!` e `?? fallback`. Não afrouxe o tsconfig.
- Matemática de coordenada é o `CRS.Simple` reverse-engineered do op.gg em `src/domain/opggCoordinates.ts` e duplicada em `scripts/convert_opgg_points.mjs`. Mudou um, mude o outro.
- `MapZone` está em três lugares (`types/opggMarker.ts`, `domain/opggCoordinates.ts`, `stores/opggMap.ts`). Reexporte a partir de `domain` em vez de criar um quarto.
- Comentários e commits misturam português e inglês. Acompanhe o arquivo ao redor.
- Texto da UI é inglês.

## Dados gerados

Não edite à mão. `public/` tem tiles, ícones e JSON gerado. Cadeia: `py -3 download_opgg_data.py` → `node scripts/rename_opgg_tiles.mjs` / `node scripts/convert_opgg_points.mjs`. Habitat de Pal e humano: `py -3 scripts/download_opgg_spawn_locations.py`.

`convert_opgg_points.mjs` garante ids únicos (`{type}:{lat}:{lng}` e `#n` em colisão). O renderer deduplica por `id`, então colisão some marcador e compartilha o estado "checked". `id` só é parseado via `id.split(':')[0]` (o tipo). O mesmo script grava o nome oficial em `extra.displayName`; `extra.name` continua o id interno do op.gg. Quests não têm fonte de nome oficial. Rebuild de `data.json`/`wt-data.json`: `tools/build_data_from_map.py`. `breed.json`: `tools/build_breed_data.py`.

Arquivos na raiz `index.json`, `points.json`, `resources.json`, `map_data_en_full.js`, `palpagos.html`, `worldtree.html`, `test_*.txt` são sobras. Não ligue código a eles.

Testes importam `public/*.json` direto. Regenerar dados pode quebrar unit tests (`tests/breeding.spec.ts` exige 299 pals / 162 combinações únicas). `public/data.json`, `breed.json`, `wt-data.json` e `map_icons.json` ficam fora do `.cursorignore` por isso, e entram no `.cursorindexingignore` para não poluir a busca. Os marcadores grandes e os tiles estão ignorados; para inspecionar um recorte, use o terminal. Caches PalDB `tools/data/iv_en.json` e `breed_data_extracted.json` também estão no `.cursorignore`.

## Progresso

Duas camadas independentes:

- Arquivo do servidor `.local/progress.json` (gitignored; fallback legado `progress.json`). Cópia do browser: `palworld-progress-v2`. Merge em `src/stores/checklist.ts`: maior `revision` vence, payload v1 mescla por categoria, `breedOwned` ainda une no merge, mas a tela Breeding lê as espécies possuídas em `GET /save-progress/owned-pals`.
- Progresso de marcador (`palworld:map:checked-collectibles`) é só localStorage e nunca sincroniza com `/progress`. Chaves: `storageKeys` em `src/stores/checklist.ts`, `preferences.ts`, `cake.ts`, `opggMap.ts`, `serverHud.ts`. O formato no disco é o do op.gg de propósito — mantenha byte-compatível.

## Caches locais

`.cache/` (gitignored) é estado de runtime do `server/`: calibração de marcador, cache de ícone, crops de OCR, JSONL de timing. Pode apagar; regenera.

`.kilo/` (worktree git em `.kilo/worktrees/vast-character`) e `.freebuff/` são artefatos de outros agentes, fora do vitest e do eslint. Não edite e não deixe isso confundir `git status`/`git branch`.
