# tests

- Vitest: `npx vitest run tests/<arquivo>` (happy-dom). Há `.spec.ts` e `.test.ts`. `tests/e2e/**` sai do vitest e entra no typecheck.
- Python: `py -3 -m unittest tests.test_*` na raiz.
- E2E: `npm run test:e2e` só se a mudança for de fluxo de UI ou o usuário pedir.

Por área:
- Breeding / dados: `tests/breeding.spec.ts` `tests/domain.spec.ts`
- Mapa / marcadores: `tests/opggSelection.spec.ts` `tests/markerNames.spec.ts`
- Save / listas / dungeons: `tests.test_save_progress`
- Posição / ovos / seta: `tests.test_player_position` `tests.test_live_eggs` `tests.test_live_tracking` `tests.test_direction_arrow`
- Helper HTTP: `tests.test_http_access_log` `tests.test_progress_persistence`

Testes importam `public/data.json`, `breed.json`, `wt-data.json` e `map_icons.json`. `markerNames.spec.ts` importa os JSON grandes de marcador, que o `.cursorignore` bloqueia; para um recorte, use o terminal.
