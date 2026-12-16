//! Menu copy only. Keep the game's setting keys and bindings file vocabulary intact.

pub(super) fn binding(key: &str, fallback: &'static str) -> &'static str {
    match key {
        "MoveUp" => "Avança a pé e acelera nos veículos quando a direção pelo teclado está ativa.",
        "MoveDown" => "Recua a pé. Nos veículos, freia ou dá ré com a direção pelo teclado ativa.",
        "MoveLeft" => "Move o analógico esquerdo para a esquerda.",
        "MoveRight" => "Move o analógico esquerdo para a direita.",
        "Sprint" => {
            "Tecla opcional para correr em movimento. Segue o modo de corrida. Por padrão, Shift e Enter já acionam o botão A."
        }
        "RT" => "Aciona o gatilho direito. Em aeronaves, aumenta a potência.",
        "LT" => "Aciona o gatilho esquerdo. Em aeronaves, reduz a potência.",
        "A" => "O botão A permite correr, nadar mais rápido e confirmar escolhas nos menus.",
        "B" => "O botão B permite recarregar, cancelar ou voltar.",
        "X" => {
            "O botão X permite pular, escalar e usar funções de veículo, como o salto em barcos e a direção automática."
        }
        "Y" => "Aciona o botão Y para entrar ou sair do veículo.",
        "LB" => "Aciona o botão superior esquerdo do controle.",
        "RB" => "Aciona o botão superior direito do controle.",
        "LS" => {
            "Pressiona o analógico esquerdo para agachar a pé, buzinar no carro ou acionar o trem de pouso."
        }
        "RS" => "Pressiona o analógico direito.",
        "Focus" => "Pressiona os dois analógicos ao mesmo tempo com uma única tecla.",
        "Menu" => "Abre o menu de pausa.",
        "View" => "Alterna a distância da câmera ou abre o mapa em aeronaves.",
        "DpadUp" => "Aciona o direcional para cima para usar o celular.",
        "DpadDown" => "Aciona o direcional para baixo para a navegação rápida.",
        "DpadLeft" => "Aciona o direcional para a esquerda para abrir o menu do veículo.",
        "DpadRight" => {
            "Aciona o direcional para a direita para interagir ou abrir o menu de parceiros."
        }
        "Handbrake" => {
            "Aciona o freio de mão em veículos terrestres com direção pelo teclado. Em barcos, Espaço mantém a função de salto."
        }
        "AircraftYawLeft" => "Controla a guinada para a esquerda com a direção pelo teclado ativa.",
        "AircraftYawRight" => {
            "Controla a guinada para a direita com a direção pelo teclado ativa. Delete remove o vínculo."
        }
        "Headlights" => {
            "Alterna os faróis do carro sem abaixar a personagem. Requer ações nativas de PC."
        }
        "QuickThrow" => "Atalho de arremesso rápido e detonação. Requer ações nativas de PC.",
        "SwitchShoulder" => {
            "Troca o lado da câmera ao mirar a pé, sem pular. Requer ações nativas de PC."
        }
        "Dive" => "Permite mergulhar enquanto nada. Requer ações nativas de PC.",
        "VehicleAim" => "Atalho de mira em carros e barcos. Requer ações nativas de PC.",
        "RightStickMouse" => {
            "Com NativeAim ativo, mantenha a tecla pressionada para controlar o analógico direito com o mouse nos minijogos."
        }
        "LookUp" | "LookDown" | "LookLeft" | "LookRight" => {
            "Emula o movimento do analógico direito pelo teclado nos minijogos."
        }
        _ => fallback,
    }
}

pub(super) fn experimental(key: &str) -> Option<(&'static str, &'static str)> {
    Some(match key {
        "desired_fps" => (
            "FPS desejados",
            "O jogo guarda esta taxa junto ao limite de FPS. Ainda não foi identificado onde ele a usa.",
        ),
        "directional_shadow_quality" => (
            "Sombras do sol",
            "Ajusta a qualidade das sombras projetadas pela luz do sol.",
        ),
        "global_illumination_quality" => (
            "Iluminação global",
            "Ajusta a qualidade da iluminação global.",
        ),
        "graphics_quality_preset" => (
            "Perfil gráfico",
            "Número do perfil gráfico do jogo. Ainda não foi identificado onde ele é usado.",
        ),
        "lighting_quality" => ("Iluminação", "Ajusta a qualidade da iluminação."),
        "local_shadow_quality" => (
            "Sombras locais",
            "Ajusta a qualidade das sombras de fontes de luz locais.",
        ),
        "mirror_quality" => ("Espelhos", "Ajusta a qualidade dos reflexos nos espelhos."),
        "particle_quality" => ("Partículas", "Ajusta a qualidade das partículas."),
        "reflection_quality" => ("Reflexos", "Ajusta a qualidade dos reflexos."),
        "subsurface_scatter_quality" => (
            "Dispersão subsuperficial",
            "Controla como a luz se espalha sob a superfície de materiais como a pele.",
        ),
        "tessellation" => ("Tesselação", "Ajusta o nível de subdivisão da geometria."),
        "texture_quality" => (
            "Qualidade das texturas",
            "Define a qualidade das texturas. Ainda não foi identificado onde o jogo usa este valor.",
        ),
        "volumetrics_quality" => (
            "Efeitos volumétricos",
            "Ajusta efeitos como neblina e feixes de luz.",
        ),
        "water_quality" => ("Água", "Ajusta a qualidade da água."),
        "async_compute_enabled" => (
            "Computação assíncrona",
            "Permite ao jogo usar a fila de computação assíncrona.",
        ),
        "alpha_transmission" => (
            "Luz em superfícies finas",
            "Controla a qualidade da luz que atravessa folhas e tecidos.",
        ),
        "bvh_quality" => (
            "Estruturas de ray tracing",
            "Ajusta a qualidade das estruturas de aceleração do traçado de raios.",
        ),
        "damage_models_enabled" => (
            "Modelos de danos",
            "Controla os modelos de danos em veículos e objetos.",
        ),
        "decal_quality" => (
            "Marcas de superfície",
            "Ajusta a qualidade de detalhes aplicados sobre as superfícies, como marcas e adesivos.",
        ),
        "decoration_resolution_shift" => (
            "Texturas decorativas",
            "Reduz a resolução das texturas decorativas em potências de dois.",
        ),
        "deepsurface_quality" => (
            "Superfícies deformáveis",
            "Ajusta a qualidade de superfícies como neve, lama e areia.",
        ),
        "directional_screen_space_shadow_quality" => (
            "Sombras do sol na tela",
            "Ajusta as sombras solares calculadas no espaço da tela.",
        ),
        "fur_display_quality" => ("Pelagem", "Ajusta a qualidade da pelagem."),
        "grass_lod" => (
            "Distância da grama",
            "Define a escala da distância de detalhe da grama.",
        ),
        "hair_gpu_memory_budget" => (
            "Memória para cabelos",
            "Define a memória da placa de vídeo reservada aos cabelos.",
        ),
        "hair_simulation_quality" => (
            "Simulação de cabelos",
            "Ajusta a qualidade da simulação dos cabelos.",
        ),
        "lod_scale" => (
            "Distância dos objetos",
            "Ajusta a distância de detalhe dos objetos.",
        ),
        "tex_lod_scale_global" => (
            "Distância das texturas",
            "Aplica uma escala de distância de detalhe a todas as texturas.",
        ),
        "tex_lod_scale_mat_high" => (
            "Texturas · detalhe alto",
            "Escala a distância das texturas de materiais com alto nível de detalhe.",
        ),
        "tex_lod_scale_mat_med" => (
            "Texturas · detalhe médio",
            "Escala a distância das texturas de materiais com nível médio de detalhe.",
        ),
        "tex_lod_scale_mat_low" => (
            "Texturas · detalhe baixo",
            "Escala a distância das texturas de materiais com baixo nível de detalhe.",
        ),
        "tex_lod_scale_buildings" => (
            "Texturas · edifícios",
            "Ajusta a distância de detalhe das texturas dos edifícios.",
        ),
        "tex_lod_scale_objects" => (
            "Texturas · objetos",
            "Ajusta a distância de detalhe das texturas dos objetos.",
        ),
        "tex_lod_scale_hd" => (
            "Texturas · modelos HD",
            "Ajusta a distância das texturas de modelos de alta definição.",
        ),
        "tex_lod_scale_orphan_hd" => (
            "Texturas · HD isolado",
            "Ajusta a distância das texturas de modelos HD sem um modelo pai.",
        ),
        "tex_lod_scale_lod" => (
            "Texturas · modelos distantes",
            "Ajusta a distância das texturas dos modelos distantes.",
        ),
        "tex_lod_scale_slod1" => (
            "Texturas · distância 1",
            "Escala a distância das texturas de modelos distantes de nível 1.",
        ),
        "tex_lod_scale_slod2" => (
            "Texturas · distância 2",
            "Escala a distância das texturas de modelos distantes de nível 2.",
        ),
        "tex_lod_scale_slod3" => (
            "Texturas · distância 3",
            "Escala a distância das texturas de modelos distantes de nível 3.",
        ),
        "tex_lod_scale_slod4" => (
            "Texturas · distância 4",
            "Escala a distância das texturas de modelos distantes de nível 4.",
        ),
        "small_cull_threshold" => (
            "Tamanho mínimo dos objetos",
            "Oculta objetos menores que este tamanho.",
        ),
        "max_tex_upgrades_per_frame" => (
            "Texturas por quadro",
            "Limita quantas texturas recebem mais detalhes a cada quadro.",
        ),
        "texture_streaming_quality" => (
            "Carregamento de texturas",
            "Ajusta a qualidade do carregamento progressivo das texturas.",
        ),
        "lens_flares_screen_res_div_exponent" => (
            "Resolução dos brilhos de lente",
            "Divide a resolução da tela por uma potência de dois para desenhar os brilhos de lente.",
        ),
        "ped_max_texture_quality" => (
            "Texturas de personagens",
            "Limita a qualidade das texturas dos personagens.",
        ),
        "ped_prop_max_texture_quality" => (
            "Texturas de acessórios",
            "Limita a qualidade das texturas de acessórios dos personagens.",
        ),
        "pom_quality" => (
            "Oclusão por paralaxe",
            "Ajusta a qualidade do relevo simulado por oclusão de paralaxe.",
        ),
        "rt_directional_shadows" => (
            "Ray tracing · sol",
            "Ajusta as sombras solares por traçado de raios.",
        ),
        "rt_local_shadows" => (
            "Ray tracing · luzes locais",
            "Ajusta as sombras de luzes locais por traçado de raios.",
        ),
        "rt_lod_light_shadows" => (
            "Ray tracing · luzes distantes",
            "Controla as sombras de luzes distantes por traçado de raios.",
        ),
        "rt_dynamic_shadows" => (
            "Ray tracing · objetos móveis",
            "Controla as sombras de objetos móveis por traçado de raios.",
        ),
        "shadow_alpha_shadow_quality" => (
            "Sombras de transparências",
            "Ajusta as sombras de superfícies transparentes.",
        ),
        "shadow_alpha_tinted_shadows" => (
            "Sombras coloridas",
            "Permite que superfícies transparentes projetem sombras coloridas.",
        ),
        "shadow_grass_shadows" => (
            "Sombras da grama",
            "Ajusta a qualidade das sombras da grama.",
        ),
        "shadow_long_shadows" => ("Sombras longas", "Controla a projeção de sombras longas."),
        "shadow_particle_shadows" => (
            "Sombras de partículas",
            "Controla as sombras projetadas por partículas.",
        ),
        "shadow_soft_shadows" => ("Sombras suaves", "Ajusta a suavidade das sombras."),
        "sharpen_intensity" => (
            "Nitidez avançada",
            "Segundo controle de nitidez. Ainda não foi identificado onde o jogo usa este valor.",
        ),
        "ssro_sample_count" => (
            "Amostras no espaço da tela",
            "Define as amostras de reflexão e oclusão calculadas no espaço da tela.",
        ),
        "transfer_queues_enabled" => (
            "Filas de transferência",
            "Permite que o jogo use suas filas de transferência.",
        ),
        "tree_quality" => ("Árvores", "Ajusta a qualidade das árvores."),
        "tree_tessellation_enabled" => (
            "Tesselação das árvores",
            "Controla a subdivisão da geometria das árvores.",
        ),
        "imposter_quality" => (
            "Modelos planos distantes",
            "Ajusta a qualidade das imagens planas que representam objetos distantes.",
        ),
        "vehicle_lod_bias" => (
            "Detalhe dos veículos",
            "Desloca o nível de detalhe dos veículos.",
        ),
        "vehicle_max_texture_quality" => (
            "Texturas de veículos",
            "Limita a qualidade das texturas dos veículos.",
        ),
        "vehicle_hd_count" => (
            "Veículos em alta definição",
            "Limita quantos veículos aparecem ao mesmo tempo em alta definição.",
        ),
        "volumetrics_lighting_quality" => (
            "Iluminação volumétrica",
            "Ajusta a iluminação dos efeitos volumétricos.",
        ),
        "volumetrics_raymarch_resolution_unclamped" => (
            "Resolução volumétrica integral",
            "Remove o limite de resolução da amostragem dos efeitos volumétricos.",
        ),
        "water_lighting_quality" => (
            "Iluminação da água",
            "Ajusta a qualidade da iluminação da água.",
        ),
        "water_reflection_res_x" => (
            "Largura do reflexo na água",
            "Define a resolução horizontal do reflexo na água.",
        ),
        "water_reflection_res_y" => (
            "Altura do reflexo na água",
            "Define a resolução vertical do reflexo na água.",
        ),
        "water_reflection_ssr" => (
            "Reflexos na água",
            "Controla os reflexos da água calculados no espaço da tela.",
        ),
        "water_simulation_quality" => (
            "Simulação da água",
            "Ajusta a qualidade da simulação da água.",
        ),
        "water_surface_wave_sim_quality" => (
            "Simulação de ondas",
            "Ajusta a qualidade das ondas na superfície da água.",
        ),
        "water_tessellation_quality" => (
            "Tesselação da água",
            "Ajusta a subdivisão da geometria da água.",
        ),
        "weapon_max_texture_quality" => (
            "Texturas de armas",
            "Limita a qualidade das texturas das armas.",
        ),
        "world_height_shadow_quality" => (
            "Sombras do relevo",
            "Ajusta as sombras geradas pelo mapa de altura do mundo.",
        ),
        "map_msaa" => (
            "MSAA do mapa",
            "Aplica antisserrilhamento por múltiplas amostras ao mapa.",
        ),
        "vrs_enabled" => (
            "Sombreamento variável",
            "Permite usar taxas de sombreamento diferentes em partes da imagem.",
        ),
        "timecycle_quality" => (
            "Efeitos do horário",
            "Ajusta os efeitos visuais que variam ao longo do dia.",
        ),
        "manual_mip_bias" => (
            "Nível de textura manual",
            "Valores negativos aumentam a nitidez. Valores positivos deixam a imagem mais suave.",
        ),
        _ => return None,
    })
}
