from common import *
f=g/'pipeline/host.rs'
sub(f,'''            if shader.hash == "f0c91b4d2578f5bf" {
                tracing::info!(hash = %shader.hash, replacement = translated.replaced, fallback, lean, quad,
                    "planar material mask: pipeline candidate");
            }
''','')
sub(f,'        Self::build(shaders, g, quad, false, lean.is_some())','''        let pipeline = Self::build(shaders, g, quad, false, lean.is_some());
        if let [cs] = shaders && cs.hash == "f0c91b4d2578f5bf" {
            let stage = pipeline.as_ref().and_then(|p| p.stages.first());
            tracing::info!(hash = %cs.hash, created = pipeline.is_some(),
                replacement = ?stage.map(|s| s.translated().replaced),
                fallback = ?stage.map(|s| s.fallback), lean = ?stage.map(|s| s.lean),
                "planar material mask: compute pipeline");
        }
        pipeline''')

