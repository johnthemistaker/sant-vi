# Tracy 0.14.1 (profiler)
- Fonte: https://github.com/wolfpld/tracy/releases/tag/v0.14.1, asset windows-0.14.1.zip, baixado anonimamente em 07/12/2026.
- SHA-256 do zip: f7499d74914aa3ba94a2c1ce72f36477d7b61d9d0f7c9790e05274c258c97fb5, igual ao digest publicado na página.
- Versão escolhida porque o cliente do larp (crate larp-tracy) fixa tracy-client 0.19.0 / tracy-client-sys 0.30.1, que usam o protocolo do Tracy 0.14.1.
- Uso:
  - tracy-capture.exe grava uma captura do larp compilado com `--profile tracy --features tracy`;
  - tracy-csvexport.exe exporta as zonas para análise.
  - O cliente escuta só em 127.0.0.1.
- Motivo: medir o caminho crítico de CPU do quadro, a pedido do João ("Desenvolva os meios necessários para testar e verificar seu próprio trabalho").
