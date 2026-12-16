param([switch]$CapturarJanela)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework
try {
    . (Join-Path $PSScriptRoot 'procedimento.ps1')
    . (Join-Path $PSScriptRoot 'configuracao.ps1')
    $pt = [Globalization.CultureInfo]::GetCultureInfo('pt-BR')
    [Threading.Thread]::CurrentThread.CurrentCulture = $pt
    [xml]$xaml = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Lancador.xaml') -Raw
    $leitor = [Xml.XmlNodeReader]::new($xaml)
    $janela = [Windows.Markup.XamlReader]::Load($leitor)
    $leitor.Dispose()
    $area = [Windows.SystemParameters]::WorkArea
    $janela.Width = [Math]::Min($janela.Width, $area.Width)
    $janela.Height = [Math]::Min($janela.Height, $area.Height)

    $c = @{}
    foreach ($nome in 'BarraTitulo','JanelaInteira','Fechar','Minimizar','Lista','Catalogo','Atualizar','Titulo','Descricao','EstadoSha',
        'EstadoCalor','Sessao','Notas','Salvar','Disco','Jogo','Fila','TravaPesada','Arquivo',
        'Mestre','HashMestre','Atividade','Operacao','Saida','Backup','Jogar','Aquecer','Conferir','Logs','Abas','AbaGraficos',
        'PaginaIni','FiltroIni','RecarregarIni','ListaIni','OpcaoTitulo','OpcaoChave','OpcaoAjuda','OpcaoQuando',
        'OpcaoAmbiente','OpcaoValor','OpcaoCaminho','IniPendencias','VersaoEditada','ConsoleVersao','BudgetVersao','BudgetOficial',
        'TaxaOficial','CacheVersao','VariaveisVersao','AvisoIdentidade','SalvarVersao','ListaPerfis','DetalhePerfil','NomePerfil','SalvarPerfil','AplicarPerfil') {
        $c[$nome] = $janela.FindName($nome)
        if (!$c[$nome]) { throw "Controle ausente na janela: $nome" }
    }
    $estado = @{Tarefa=$null; Graficos=$null; SHAOk=$false; Quente=$false; Pesado=$false; Jogo=$false; Rascunho=@{}; ExibindoOpcao=$false; CatalogoSHA=$null; Plano=$null}
    $cores = @{Boa='#BCE4CB'; Atencao='#FFD39C'; Erro='#FFADB5'; Normal='#FFF4F4'}
    $rotulos = @{validada='Validada'; experimental='Experimental'; oficial='Oficial'}

    function Mostrar-Saida([string]$Titulo, [string]$Mensagem) {
        $c.Operacao.Text = $Titulo
        $c.Atividade.IsExpanded = $true
        $c.Saida.Text = $Mensagem
        $c.Saida.ScrollToEnd()
    }

    function Exibir-Erro([string]$Mensagem) {
        Mostrar-Saida 'Falha' $Mensagem
    }

    function Atualizar-Botoes {
        $item = $c.Lista.SelectedItem.Item
        $livre = !$estado.Tarefa
        $pcLivre = $livre -and !$estado.Pesado -and !$estado.Jogo
        $c.Jogar.IsEnabled = $livre -and $item -and $estado.SHAOk -and $estado.Quente -and $item.partidaLiberada -ne $false
        $c.Aquecer.IsEnabled = $pcLivre -and $item -and $estado.SHAOk -and !(Test-Path -LiteralPath $pausa)
        $c.Conferir.IsEnabled = $livre -and $null -ne $item
        $c.Backup.IsEnabled = $pcLivre -and $null -ne $item
        $c.Salvar.IsEnabled = $pcLivre -and $null -ne $estado.Graficos -and $estado.Rascunho.Count -gt 0
        $c.Logs.IsEnabled = $null -ne $item
        $c.Atualizar.IsEnabled = $livre
        $c.SalvarVersao.IsEnabled = $pcLivre -and $null -ne $estado.Plano
        $c.SalvarPerfil.IsEnabled = $livre -and $null -ne $estado.Plano -and $null -ne $estado.Graficos
        $c.AplicarPerfil.IsEnabled = $pcLivre -and $null -ne $estado.Graficos -and $null -ne $c.ListaPerfis.SelectedItem
        $c.BudgetVersao.IsEnabled = !$c.BudgetOficial.IsChecked
    }

    function Atualizar-Sistema {
        $c.Disco.Text = '{0:N1} GB livres em C:' -f ([IO.DriveInfo]::new('C:\').AvailableFreeSpace / 1GB)
        $estado.Jogo = [bool](Get-Process -Name larp,leonida,'sant-vi-ng*',game_scarlett_master -ErrorAction SilentlyContinue)
        $estado.Pesado = Test-Path -LiteralPath $trava
        $c.Jogo.Text = if ($estado.Jogo) {'Jogo: runtime aberto'} else {'Jogo: fechado'}
        $c.Fila.Text = if (Test-Path -LiteralPath $pausa) {'Filas: pausadas'} else {'Filas: liberadas'}
        $c.TravaPesada.Text = if ($estado.Pesado) {'Trava pesada: em uso'} else {'Trava pesada: livre'}
        $c.Arquivo.Text = if (Test-Path -LiteralPath $travaArquivo) {'Arquivamento: trava presente'} else {'Arquivamento: sem trava'}
        $original = Ler-Manifesto $mestre
        $c.HashMestre.Text = if ($original) { $original.SHA } else { 'Arquivo mestre ausente' }
        if ($original) {
            $cache = Resolver-Manifestos ([pscustomobject]@{Cache=$cacheComum;Chave='sistema'})
            $mesmo = $cache.Ativo -and (Test-Path -LiteralPath $cache.Ativo -PathType Leaf) -and (Hash-Arquivo $cache.Ativo) -eq $original.SHA
            $c.Mestre.Text = if ($mesmo) {'Manifesto mestre do João · no lugar'} else {'Manifesto mestre do João · cache ativo diferente'}
            $c.Mestre.Foreground = if ($mesmo) {$cores.Boa} else {$cores.Atencao}
        } else {
            $c.Mestre.Text = 'Manifesto mestre do João · ausente'
            $c.Mestre.Foreground = $cores.Erro
        }
        Atualizar-Botoes
    }

    function Atualizar-Versao {
        $item = $c.Lista.SelectedItem.Item
        if (!$item) { Atualizar-Botoes; return }
        $c.Titulo.Text = $item.nome
        $c.Descricao.Text = $item.descricao
        $c.Notas.Text = $item.notas
        $c.Notas.Visibility = if ($item.notas) {'Visible'} else {'Collapsed'}
        $estado.SHAOk = $estado.Quente = $false
        $estado.Plano = $null
        $c.EstadoSha.Text = 'Indisponível'
        $c.EstadoCalor.Text = 'Indisponível'
        $c.Sessao.Text = 'Sem sessão registrada'
        try {
            $plano = Resolver-Versao $item
            $estado.Plano = $plano
            $atual = if (Test-Path -LiteralPath $plano.Exe -PathType Leaf) { Hash-Arquivo $plano.Exe } else { 'Ausente' }
            $estado.SHAOk = $atual -eq $plano.SHA
            $c.EstadoSha.Text = if ($estado.SHAOk) {'SHA-256 conferido'} elseif ($atual -eq 'Ausente') {'Executável ausente'} else {'SHA-256 divergente'}
            $c.EstadoSha.Foreground = if ($estado.SHAOk) {$cores.Boa} else {$cores.Erro}
            $c.EstadoSha.ToolTip = "Esperado: $($plano.SHA) • Atual: $atual"
            $m = Resolver-Manifestos $plano
            $estado.Quente = $estado.SHAOk -and [bool](Ler-Candidato $plano $m)
            $c.EstadoCalor.Text = if ($estado.Quente) {'Manifesto encontrado'} else {'Precisa aquecer'}
            $c.EstadoCalor.Foreground = if ($estado.Quente) {$cores.Boa} else {$cores.Atencao}
            $c.EstadoCalor.ToolTip = $m.Arquivo
            if ($ultima = Ultima-Sessao $item) { $c.Sessao.Text = Resumo-Sessao $ultima }
        } catch { Exibir-Erro $_.Exception.Message }
        Atualizar-Botoes
    }

    function Exibir-PendenciasIni {
        $quantidade = $estado.Rascunho.Count
        $c.IniPendencias.Text = if ($quantidade) { "Alterações pendentes: $quantidade" } else { 'Alterações no INI passam a valer na próxima abertura.' }
        Atualizar-Botoes
    }

    function Listar-OpcoesIni {
        $chave = $c.ListaIni.SelectedItem.Def.chave
        $pagina = $c.PaginaIni.SelectedItem.Tag
        $filtro = $c.FiltroIni.Text.Trim()
        $linhas = @(if ($estado.Graficos) {
            foreach ($def in $esquemaLarp.opcoes) {
                if ($def.pagina -ne $pagina -or ($filtro -and $def.rotulo -inotlike "*$([WildcardPattern]::Escape($filtro))*" -and
                    $def.chave -inotlike "*$([WildcardPattern]::Escape($filtro))*")) { continue }
                $valor = $estado.Graficos.Atuais[$def.chave]
                $raw = $estado.Graficos.Campos[$def.chave]
                $escolha = $def.valores | Where-Object valor -CEQ $valor | Select-Object -First 1
                $atual = if ($escolha) { $escolha.rotulo } elseif ($valor -and $valor -ne 'default') { $valor }
                    elseif (!$valor -and $raw) { 'Inválido' } else { 'Padrão' }
                [pscustomobject]@{Nome=$def.rotulo; Atual=$atual; Padrao=$def.padrao; Def=$def}
            }
        })
        $c.ListaIni.ItemsSource = $linhas
        $c.ListaIni.SelectedItem = $linhas | Where-Object { $_.Def.chave -ceq $chave } | Select-Object -First 1
        if ($c.ListaIni.SelectedIndex -lt 0 -and $linhas.Count) { $c.ListaIni.SelectedIndex = 0 }
        Exibir-OpcaoIni
    }

    function Exibir-OpcaoIni {
        $estado.ExibindoOpcao = $true
        try {
            $def = $c.ListaIni.SelectedItem.Def
            $c.OpcaoValor.Items.Clear()
            $c.OpcaoValor.Visibility = 'Collapsed'
            $c.OpcaoCaminho.Visibility = 'Collapsed'
            $c.OpcaoAmbiente.Text = ''
            if (!$def) {
                $c.OpcaoTitulo.Text = 'Nenhuma opção encontrada'
                $c.OpcaoChave.Text = $c.OpcaoAjuda.Text = $c.OpcaoQuando.Text = ''
                return
            }
            $chave = $def.chave
            $c.OpcaoTitulo.Text = $def.rotulo
            $c.OpcaoChave.Text = if ($def.pagina -eq 'untested') { "$chave · experimental" } else { $chave }
            $c.OpcaoAjuda.Text = $def.ajuda
            $c.OpcaoQuando.Text = "No runtime: $($def.quando)."
            if ($def.ambiente -and $estado.Plano -and $estado.Plano.Ambiente.ContainsKey($def.ambiente)) {
                $c.OpcaoAmbiente.Text = "$($def.ambiente)=$($estado.Plano.Ambiente[$def.ambiente]) prevalece nesta versão."
            }
            $valor = if ($estado.Rascunho.ContainsKey($chave)) { $estado.Rascunho[$chave] }
                elseif ($estado.Graficos.Atuais.ContainsKey($chave)) { $estado.Graficos.Atuais[$chave] } else { 'default' }
            if ($def.tipo -eq 'caminho') {
                $c.OpcaoCaminho.Text = $valor
                $c.OpcaoCaminho.Visibility = 'Visible'
                return
            }
            $escolhas = @(@{valor='default';rotulo='Padrão'}) + @($def.valores)
            foreach ($escolha in $escolhas) {
                $item = [Windows.Controls.ComboBoxItem]::new()
                $item.Content = $escolha.rotulo
                $item.Tag = $escolha.valor
                $null = $c.OpcaoValor.Items.Add($item)
                if ($escolha.valor -ceq $valor) { $c.OpcaoValor.SelectedItem = $item }
            }
            $c.OpcaoValor.Visibility = 'Visible'
        } finally { $estado.ExibindoOpcao = $false }
    }

    function Registrar-EdicaoIni([string]$Valor) {
        if ($estado.ExibindoOpcao -or !$estado.Graficos -or !$c.ListaIni.SelectedItem) { return }
        $chave = $c.ListaIni.SelectedItem.Def.chave
        $atual = if ($estado.Graficos.Atuais.ContainsKey($chave)) { $estado.Graficos.Atuais[$chave] } else { 'default' }
        if ($atual -ceq $Valor) { $estado.Rascunho.Remove($chave) }
        else { $estado.Rascunho[$chave] = $Valor }
        Exibir-PendenciasIni
    }

    function Atualizar-Graficos {
        $estado.Rascunho.Clear()
        $estado.Graficos = $null
        try { $estado.Graficos = Ler-ConfiguracaoIni }
        catch { Exibir-Erro $_.Exception.Message }
        Listar-OpcoesIni
        Exibir-PendenciasIni
    }

    function Atualizar-EditorVersao {
        $item = $c.Lista.SelectedItem.Item
        if (!$item) { return }
        $config = Config-DaVersao $item
        $c.VersaoEditada.Text = $item.nome
        $c.ConsoleVersao.SelectedItem = $c.ConsoleVersao.Items | Where-Object Tag -CEQ $config.console | Select-Object -First 1
        $c.BudgetOficial.IsChecked = $config.budgetDoOptions
        $c.TaxaOficial.IsChecked = $config.taxaDoOptions
        $c.BudgetVersao.Text = [string]$config.streamBudget
        $c.CacheVersao.Text = [string]$config.LARP_CACHE_DIR
        $linhasAmbiente = foreach ($variavel in $config.ambiente.Keys) { "$variavel=$($config.ambiente[$variavel])" }
        $c['VariaveisVersao'].Text = $linhasAmbiente -join [Environment]::NewLine
        $c.AvisoIdentidade.Text = 'Mudar uma LARP_* que entra na identidade do manifesto pode exigir Aquecer. Variáveis exclusivas da execução, como LARP_LOG, preservam a identidade.'
        if ($estado.Plano -and !$estado.Quente) { $c.AvisoIdentidade.Text += ' A configuração atual precisa aquecer.' }
        Exibir-OpcaoIni
        Atualizar-Botoes
    }

    function Ler-EditorVersao {
        $budget = $c.BudgetVersao.Text.Trim()
        [ordered]@{
            console=$c.ConsoleVersao.SelectedItem.Tag
            streamBudget=if ($budget -cmatch '^[1-9]\d{0,6}$') { [int]$budget } else { $budget }
            budgetDoOptions=[bool]$c.BudgetOficial.IsChecked
            taxaDoOptions=[bool]$c.TaxaOficial.IsChecked
            LARP_CACHE_DIR=$c.CacheVersao.Text.Trim()
            ambiente=(Ler-VariaveisDaVersao $c.VariaveisVersao.Text)
        }
    }

    function Atualizar-Perfis([string]$Nome='') {
        $c.ListaPerfis.Items.Clear()
        foreach ($perfil in Ler-Perfis | Sort-Object nome) {
            $item = [Windows.Controls.ComboBoxItem]::new()
            $item.Content = $perfil.nome
            $item.Tag = $perfil
            $null = $c.ListaPerfis.Items.Add($item)
            if ($Nome -and $perfil.nome -ieq $Nome) { $c.ListaPerfis.SelectedItem = $item }
        }
        if ($c.ListaPerfis.Items.Count -and $c.ListaPerfis.SelectedIndex -lt 0) { $c.ListaPerfis.SelectedIndex = 0 }
        if (!$c.ListaPerfis.Items.Count) { $c.DetalhePerfil.Text = 'Nenhum perfil salvo.' }
        Atualizar-Botoes
    }

    function Atualizar-Catalogo([string]$Selecionar) {
        $id = if ($Selecionar) { $Selecionar } else { $c.Lista.SelectedItem.Item.id }
        $estado.CatalogoSHA = Hash-Arquivo $caminhoCatalogo
        $lista = @(Ler-Catalogo | ForEach-Object {
            [pscustomobject]@{Nome=$_.nome; Rotulo=('{0}  ·  {1}' -f $rotulos[$_.estado], ([DateTime]::ParseExact($_.data,'yyyy-MM-dd',$pt).ToString('dd/MM/yyyy'))); Item=$_}
        })
        $c.Lista.ItemsSource = $lista
        $c.Lista.SelectedItem = $lista | Where-Object { $_.Item.id -ceq $id } | Select-Object -First 1
        if ($c.Lista.SelectedIndex -lt 0) { $c.Lista.SelectedIndex = 0 }
    }

    function Iniciar-Acao([string]$Modo, [string]$Nome) {
        try {
            if ($estado.Tarefa) { return }
            $id = $c.Lista.SelectedItem.Item.id
            if (!$id) { throw 'Escolha uma versão.' }
            $pasta = Join-Path $PSScriptRoot 'atividade'
            Confirmar-Caminho $pasta
            $null = [IO.Directory]::CreateDirectory($pasta)
            $base = Join-Path $pasta ("{0}-{1}-{2}" -f (Get-Date -Format yyyyMMdd-HHmmss-fff), $id, $Modo)
            $saida = "$base.log"
            $erros = "$base.err"
            $cli = Join-Path $PSScriptRoot 'jogar-versao.ps1'
            $params = @{FilePath=(Join-Path $PSHOME 'pwsh.exe'); ArgumentList=@('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $cli + '"'),'-Versao',$id,'-Modo',$Modo)
                WorkingDirectory=$PSScriptRoot; WindowStyle='Hidden'; PassThru=$true; RedirectStandardOutput=$saida; RedirectStandardError=$erros}
            $processo = Start-Process @params
            $null = $processo.Handle
            $estado.Tarefa = @{Processo=$processo; Saida=$saida; Erros=$erros; Nome=$Nome; Modo=$Modo}
            Mostrar-Saida "$Nome em andamento" 'Aguardando o procedimento…'
            Atualizar-Botoes
        } catch { Exibir-Erro $_.Exception.Message }
    }

    $c.Lista.Add_SelectionChanged({ try { Atualizar-Versao; Atualizar-EditorVersao } catch { Exibir-Erro $_.Exception.Message } })
    $c.Catalogo.Add_Click({
        try { Start-Process explorer.exe ('"' + (Join-Path $PSScriptRoot 'README.md') + '"') }
        catch { Exibir-Erro $_.Exception.Message }
    })
    $c.Atualizar.Add_Click({
        try { Atualizar-Catalogo; Atualizar-Sistema }
        catch { Exibir-Erro $_.Exception.Message }
    })
    $c.PaginaIni.Add_SelectionChanged({ Listar-OpcoesIni })
    $c.FiltroIni.Add_TextChanged({ Listar-OpcoesIni })
    $c.ListaIni.Add_SelectionChanged({ Exibir-OpcaoIni })
    $c.OpcaoValor.Add_SelectionChanged({
        if ($c.OpcaoValor.SelectedItem) { Registrar-EdicaoIni $c.OpcaoValor.SelectedItem.Tag }
    })
    $c.OpcaoCaminho.Add_TextChanged({ Registrar-EdicaoIni $c.OpcaoCaminho.Text.Trim() })
    $c.RecarregarIni.Add_Click({ Atualizar-Graficos })
    $c.BudgetOficial.Add_Checked({ Atualizar-Botoes })
    $c.BudgetOficial.Add_Unchecked({ Atualizar-Botoes })
    $c.Salvar.Add_Click({
        try {
            $resultado = Salvar-Configuracao $estado.Rascunho $estado.Graficos.SHA
            Atualizar-Graficos
            Mostrar-Saida 'Configuração gráfica salva' "Backup: $($resultado.Backup)"
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $c.SalvarVersao.Add_Click({
        try {
            $id = $c.Lista.SelectedItem.Item.id
            $resultado = Salvar-Configuracao -IdVersao $id -ConfigVersao (Ler-EditorVersao) -ShaCatalogo $estado.CatalogoSHA
            Atualizar-Catalogo $id
            $msg = if ($resultado.IdentidadeMudou -and !$estado.Quente) { 'A identidade mudou. Use Aquecer antes de jogar.' }
                elseif ($resultado.IdentidadeMudou) { 'A identidade mudou e já existe um manifesto para a nova combinação.' } else { 'A identidade do manifesto foi mantida.' }
            Mostrar-Saida 'Versão salva' "$msg$([Environment]::NewLine)Backup: $($resultado.Backup)"
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $c.ListaPerfis.Add_SelectionChanged({
        $perfil = $c.ListaPerfis.SelectedItem.Tag
        if ($perfil) {
            $c.DetalhePerfil.Text = "Versão: $($perfil.versao) · console: $($perfil.runtime.console) · orçamento: $($perfil.runtime.streamBudget) MiB"
        }
        Atualizar-Botoes
    })
    $c.SalvarPerfil.Add_Click({
        try {
            $item = $c.Lista.SelectedItem.Item
            $nova = Aplicar-ConfigDaVersao $item (Ler-EditorVersao)
            $nome = Guardar-Perfil $c.NomePerfil.Text $nova.Item $estado.Rascunho
            Atualizar-Perfis $nome
            Mostrar-Saida 'Perfil guardado' "Perfil: $nome"
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $c.AplicarPerfil.Add_Click({
        try {
            $perfil = $c.ListaPerfis.SelectedItem.Tag
            if (!$perfil -or $perfil.ini -isnot [Collections.IDictionary] -or !$perfil.runtime) { throw 'Perfil inválido.' }
            $resultado = Salvar-Configuracao $perfil.ini $estado.Graficos.SHA $perfil.versao $perfil.runtime $estado.CatalogoSHA
            Atualizar-Catalogo $perfil.versao
            Atualizar-Graficos
            $msg = if ($resultado.IdentidadeMudou -and !$estado.Quente) { ' Use Aquecer antes de jogar.' } else { '' }
            Mostrar-Saida 'Perfil aplicado' "Perfil: $($perfil.nome).$msg$([Environment]::NewLine)Backup: $($resultado.Backup)"
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $c.Jogar.Add_Click({ Iniciar-Acao 'partida' 'Partida' })
    $c.Aquecer.Add_Click({ Iniciar-Acao 'preload' 'Aquecimento' })
    $c.Conferir.Add_Click({ Iniciar-Acao 'seco' 'Conferência em modo seco' })
    $c.Backup.Add_Click({ Iniciar-Acao 'backup' 'Backup do save' })
    $c.Logs.Add_Click({
        try {
            $item = $c.Lista.SelectedItem.Item
            $ultima = Ultima-Sessao $item
            $pasta = if ($ultima) { $ultima.FullName } else { Join-Path $instancia 'logs' }
            Start-Process explorer.exe ('"' + $pasta + '"')
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $c.Fechar.Add_Click({ $janela.Close() })
    $c.Minimizar.Add_Click({ $janela.WindowState = 'Minimized' })
    $c.BarraTitulo.Add_MouseLeftButtonDown({ if ($_.ButtonState -eq 'Pressed') { $janela.DragMove() } })
    $janela.Add_Closing({
        if ($estado.Tarefa) {
            $_.Cancel = $true
            [void][Windows.MessageBox]::Show($janela, 'Aguarde a operação terminar. Durante a partida, feche a janela do jogo para concluir a sessão.', 'Operação em andamento')
        }
    })

    $relogio = [Windows.Threading.DispatcherTimer]::new()
    $relogio.Interval = [TimeSpan]::FromSeconds(2)
    $relogio.Add_Tick({
        try {
            Atualizar-Sistema
            $tarefa = $estado.Tarefa
            if (!$tarefa) { return }
            $finalizou = $tarefa.Processo.HasExited
            $linhas = @(
                if (Test-Path -LiteralPath $tarefa.Saida) { Get-Content -LiteralPath $tarefa.Saida -Encoding utf8 -Tail 100 }
                if (Test-Path -LiteralPath $tarefa.Erros) { Get-Content -LiteralPath $tarefa.Erros -Encoding utf8 -Tail 50 }
            )
            $titulo = "$($tarefa.Nome) em andamento"
            if ($finalizou) {
                $codigo = $tarefa.Processo.ExitCode
                $titulo = if ($codigo -eq 0) { "$($tarefa.Nome) concluído" } else { "$($tarefa.Nome) · falha (código $codigo)" }
                $tarefa.Processo.Dispose()
                $estado.Tarefa = $null
            }
            $texto = $linhas -join [Environment]::NewLine
            if ($texto -and ($texto -cne $c.Saida.Text -or $titulo -cne $c.Operacao.Text)) { Mostrar-Saida $titulo $texto }
            if ($finalizou) {
                if (!$texto) { Mostrar-Saida $titulo "Saída registrada em $($tarefa.Saida)" }
                Atualizar-Versao
                if ($tarefa.Modo -in 'partida','preload') { Atualizar-Graficos }
            }
        } catch { Exibir-Erro $_.Exception.Message }
    })
    $janela.Add_Closed({ $relogio.Stop() })
    Atualizar-Catalogo
    Atualizar-Graficos
    Atualizar-Sistema
    Atualizar-Perfis
    $relogio.Start()
    if ($CapturarJanela) {
        $c.Abas.SelectedItem = $c.AbaGraficos
        $c.ListaIni.SelectedItem = $c.ListaIni.Items | Where-Object { $_.Def.chave -eq 'resolution' } | Select-Object -First 1
        $janela.Add_ContentRendered({
            try {
                $alvo = $c.JanelaInteira
                $dpi = [Windows.Media.VisualTreeHelper]::GetDpi($alvo)
                $largura = [int][Math]::Ceiling($alvo.ActualWidth * $dpi.DpiScaleX)
                $altura = [int][Math]::Ceiling($alvo.ActualHeight * $dpi.DpiScaleY)
                $imagem = [Windows.Media.Imaging.RenderTargetBitmap]::new($largura,$altura,$dpi.PixelsPerInchX,$dpi.PixelsPerInchY,[Windows.Media.PixelFormats]::Pbgra32)
                $imagem.Render($alvo)
                $png = [Windows.Media.Imaging.PngBitmapEncoder]::new()
                $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($imagem))
                $arquivo = [IO.File]::Create((Join-Path $PSScriptRoot 'captura.png'))
                try { $png.Save($arquivo) } finally { $arquivo.Dispose() }
            } catch {
                [Console]::Error.WriteLine($_.Exception.Message)
                $estado.FalhaCaptura = $true
            } finally { $janela.Close() }
        })
    }
    [void]$janela.ShowDialog()
    if ($estado.FalhaCaptura) { exit 1 }
} catch {
    [Console]::Error.WriteLine("Falha ao abrir o lançador: $($_.Exception.Message) $($_.ScriptStackTrace)")
    if (!$CapturarJanela) { [void][Windows.MessageBox]::Show($_.Exception.Message,'Falha ao abrir o lançador') }
    exit 1
}
