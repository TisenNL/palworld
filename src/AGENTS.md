# src

- `src/domain/` é lógica pura, sem Vue/Pinia.
- Schemas Zod ficam ao lado dos tipos em `src/types/*.ts`.
- Stores Pinia são setup-style.
- Rota nova: `src/router.ts` e os links em `src/components/layout/AppShell.vue`.
- Coordenadas: `src/domain/opggCoordinates.ts` e `scripts/convert_opgg_points.mjs`. Mudou um, mude o outro.
- Progresso do checklist e progresso de marcador no mapa são camadas diferentes.
- Texto da UI em inglês.
