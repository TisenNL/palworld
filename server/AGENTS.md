# server

- Helper em `:8765`. Valida `Host` e `Origin`. Nunca `Access-Control-Allow-Origin: *`.
- Rota nova também entra em `helperRoutes` (`vite.config.ts`).
- Posição, ovos e câmera: `docs/live-player-position.md`. Só leitura, SHA-256 validado, sem varredura irrestrita.
- Não logar coordenada real do jogador.
- Save / listas / dungeons: `server/save_progress.py` e `docs/agent-architecture.md`.
- Testes: `py -3 -m unittest tests.test_*` na raiz. Sem pytest.
