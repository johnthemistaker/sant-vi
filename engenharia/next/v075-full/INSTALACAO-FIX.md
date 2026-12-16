# Sant-VI Next — instalação de 15/12/2026

A branch `sant/v075-full` recebeu as correções de compactação BLAS, câmera DS4 e Frame Warp, os diagnósticos HUD-less e o menu F10 no estilo do F9.

- Commit anterior `05cb7953e258c3d22bae8370c31145a79117e7b8`
- Commit instalado `130a87718083f1a615871d0cd813f4a846a5d854`
- SHA-256 de `bin/SantVi.exe` confirmado na release e na instalação — `8a137a5f639e5df81dc4ee7500744ce8fb58cbd4cce0580dccbe0db1c351f5c6`
- Identificador embutido confirmado — `VODKA-BUILD-ID:sant-next-130a87718083f1a615871d0cd813f4a846a5d854;`
- SHA-256 de `settings.ini` antes e depois — `cf02dd412db1497437968a8445c2dfee8de2f1b9d8ca5af8c7d2986cd40b3e76`

## Verificação

- `git diff --check` passou. Nos filtros solicitados, GPU teve 121 aprovados e 5 ignorados. HLE teve 34 aprovados. Zero falhas nos dois filtros. Logs em [GPU](fix-gpu.log) e [HLE](fix-hle.log).
- [Release](fix-release.log) offline em S com prioridade abaixo do normal, 4 jobs, CPU nativa, otimização 3, LTO fat e uma unidade de geração de código. Duração de 6 min 40 s.
- Conferidos os processos antes da troca. [Backup verificado](backup-05cb7953/index.sha256) com os quatro arquivos anteriores e o hash do INI. Substituição atômica por arquivo, sem necessidade de reversão.
- A comparação com o backup confirmou apenas as alterações autorizadas nos três JSONs. Permaneceram iguais as 29 chaves de ambiente, o epoch, shaderCacheCommit, o perfil e as 196 entradas de shaders do manifesto.
- [Launcher](fix-launcher-dry.json) e [rota direta](fix-direct-dry.json) retornaram código 0 e planos idênticos para o novo commit. O plano indica geração 2×, Frame Warp desligado, `manifestoAnteriorEncontrado=true` e `cacheShadersPreparado=false`. Cache preservado.
- O jogo permaneceu fechado. Sem avaliação visual ou de desempenho em jogo. A suíte completa anterior tem duas falhas registradas em [FIX-SHADOWS-CAMERA.md](FIX-SHADOWS-CAMERA.md) e não foi repetida nesta etapa.
- `temp/target-fix1` removido após verificação. Espaço livre após a limpeza de 49,42 GiB em C e 39,51 GiB em S.