# AGENTS.md

Vue 3 + TS (Leaflet, Pinia) + helper Python (OCR / HUD / mouse). Windows-first.

Índice, não manual. Detalhe só quando a tarefa pedir:
- helper / save / mapa / dados: `docs/agent-architecture.md`
- memória / posição / ovos: `docs/live-player-position.md`
- pasta: `src/AGENTS.md`, `server/AGENTS.md`, `tests/AGENTS.md`

Não releia JSON gerado, tiles nem dumps. `.cursorignore` bloqueia o que quase nunca se edita. `public/data.json`, `breed.json`, `wt-data.json` e `map_icons.json` ficam legíveis e fora do índice.

Regras de Quarkus/TCO, SISGCORP, Celepar ou OpenShift não se aplicam aqui.

## Commands

```bash
npm run dev          # 127.0.0.1:5173, strictPort
py -3 run.py         # ou start.bat — helper em 8765
npm run validate     # typecheck -> lint -> test -> test:server -> build:only
```

No ajuste, rode só o teste da área (`tests/AGENTS.md`). `validate` fica para o fechamento. `npm run test:e2e` só se a mudança for de fluxo de UI ou o usuário pedir. `npm run build` = `typecheck` + `build:only`.

**`vue-tsc --noEmit` sozinho é no-op**: `tsconfig.json` é solution-style com `files: []`. Use `npm run typecheck` (passa `-p`).

- Unit: `npx vitest run tests/<arquivo>`. Python: `py -3 -m unittest tests.test_*` na raiz. Sem pytest.
- ESLint type-aware. `import type` em import só de tipo; promise com `.catch()` / `void`. `scripts/**` fora do lint.
- Prettier só cobre `src tests *.config.ts package.json tsconfig*.json`.

## Limites

- Rota nova do helper também entra em `helperRoutes` (`vite.config.ts`).
- Helper valida `Host` e `Origin`; nunca `Access-Control-Allow-Origin: *`.
- Memória do jogo: só leitura, SHA-256 validado, sem varredura irrestrita.
- Não logar coordenada real do jogador.
- `src/domain/` sem Vue/Pinia.
- Não afrouxe `noUncheckedIndexedAccess` / `exactOptionalPropertyTypes`.
- Não edite à mão JSON/tiles gerados em `public/`.
- Evite screenshot, JSON inteiro e log longo, salvo se a tarefa pedir.
- UI em inglês. Comentários/commits: acompanhe o arquivo.
