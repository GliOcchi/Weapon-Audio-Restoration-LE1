"""Build a fresh personal manual-authoring handoff; never overwrite user work."""
from pathlib import Path
import hashlib
import html
import json
import shutil
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'work/Conversao_Manual_ISACT'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def write(path, text, batch=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace('\r\n', '\n').replace('\n', '\r\n').encode('ascii')
                     if batch else text.encode('utf-8'))


def main():
    if DEST.exists():
        raise FileExistsError('Kit already exists; preserve manual work and choose a new destination.')
    inputs = json.loads((ROOT / 'work/reports/isact-input-validation.json').read_text())['inputs']
    plan = [('01_Avenger', 'avenger', '2213992659', 'war_avenger', True),
            ('02_Mattock', 'mattock', '2213992659', 'war_mattock', True),
            ('03_Avenger_Caso_2262722485', 'avenger', '2262722485', 'war_avenger_s2', False),
            ('04_Avenger_Caso_2652468637', 'avenger', '2652468637', 'war_avenger_s3', False),
            ('05_Mattock_Caso_2262722485', 'mattock', '2262722485', 'war_mattock_s2', False),
            ('06_Mattock_Caso_2652468637', 'mattock', '2652468637', 'war_mattock_s3', False)]
    DEST.mkdir(parents=True, exist_ok=False)
    tools = DEST / '02_Ferramentas'
    tools.mkdir()
    runtime = []
    for name in ['BankBuilder.exe', 'AudioDrv.dll', 'isactwin.dll', 'ogg.dll',
                 'vorbis.dll', 'vorbisfile.dll', 'XiphLicense.txt']:
        source = ROOT / 'work/tools/isact-runtime' / name
        shutil.copyfile(source, tools / name)
        runtime.append({'file': name, 'sha256': sha(source)})
    shutil.copyfile(ROOT / 'tools/manual_isact_helper.py', tools / 'assistente.py')
    shutil.copyfile(Path('C:/Program Files (x86)/ISACT/ISACT SDK/Win/Bin/bankbuilder.txt'),
                    tools / 'BankBuilder_Instrucoes_Originais.txt')
    write(tools / 'EXECUTAR_PYTHON.cmd', r'''@echo off
setlocal
if exist "C:\Python315\python.exe" (
  "C:\Python315\python.exe" "%~dp0assistente.py" "%~1" "%~2"
  exit /b
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0assistente.py" "%~1" "%~2"
  exit /b
)
echo Python nao localizado. Avise o assistente; nao precisa instalar nada agora.
exit /b 1
''', True)
    jobs = []
    for folder_name, weapon, state, bank, required in plan:
        item = next(x for x in inputs if x['weapon'] == weapon and x['switchValue'] == state)
        source = ROOT / item['wav']
        assert sha(source) == item['sha256']
        relative = Path('01_Converter') / folder_name
        folder = DEST / relative
        for sub in ['01_Audio', '02_Projeto', '03_Compilado']:
            (folder / sub).mkdir(parents=True, exist_ok=False)
        audio = folder / '01_Audio' / (bank + '.wav')
        shutil.copyfile(source, audio)
        with wave.open(str(audio), 'rb') as clip:
            assert (clip.getnchannels(), clip.getsampwidth(), clip.getframerate(), clip.getnframes()) == (
                2, 2, 48000, item['frames'])
        event = 'c_' + bank + '_fire'
        job = {'id': bank, 'weapon': weapon, 'switchValue': state,
               'requiredFirstTest': required, 'bank': bank, 'event': event,
               'folder': relative.as_posix(), 'audio': str(audio.relative_to(DEST)).replace('\\', '/'),
               'wavSha256': sha(audio), 'channels': 2, 'sampleRate': 48000,
               'bits': 16, 'frames': item['frames'], 'durationSeconds': item['durationSeconds']}
        jobs.append(job)
        write(folder / 'COMPILAR.cmd', rf'''@echo off
setlocal
call "%~dp0..\..\02_Ferramentas\EXECUTAR_PYTHON.cmd" compilar {bank}
echo.
echo Leia o resultado acima antes de fechar esta janela.
pause
''', True)
        text = rf'''TAREFA: {folder_name}
Prioridade: {'primeiro teste' if required else 'alternativa opcional'}

WAV: 01_Audio\{bank}.wav
Sample bank: 02_Projeto\{bank}.isb
Content bank: 02_Projeto\{bank}.icb
Projeto: 02_Projeto\{bank}.sac
Evento: {event}

Entrada validada: 48000 Hz, 16 bits, stereo, {item['durationSeconds']:.6f} segundos.
Use apenas o WAV desta tarefa no evento; ele ja contem as camadas do disparo.
No evento: Total Tracks 1, Total Chance 100%, gain 0, sem loop ou silencio alternado.
Conserve o banco como nao-streaming. Salve os tres arquivos em 02_Projeto.

Depois de salvar no ISACT, execute COMPILAR.cmd.
Quando o BankBuilder pedir uma tecla para sair, pressione Enter.
Procure 0 Errors and 0 Warnings e Quality 1.000 no console.
O script cria uma nova subpasta em 03_Compilado; tentativas antigas sao preservadas.

Ao terminar as tarefas escolhidas, execute VERIFICAR_E_PREPARAR_RETORNO.cmd na raiz.
O assistente analisara a pasta 03_Para_Devolver; nao e necessario enviar arquivos.

Tutorial completo: volte duas pastas e abra COMECE_AQUI.html.
'''
        write(folder / 'LEIA_ESTA_TAREFA.txt', text)
        paths = '\n'.join([str(audio), str(folder / '02_Projeto' / (bank + '.isb')),
                           str(folder / '02_Projeto' / (bank + '.icb')),
                           str(folder / '02_Projeto' / (bank + '.sac')), event])
        write(folder / 'CAMINHOS_PARA_COPIAR.txt',
              'WAV, ISB, ICB, SAC e nome do evento, nesta ordem.\n'
              'Caminhos abaixo valem na localizacao original; o tutorial HTML se adapta se mover o kit.\n\n' + paths + '\n')
    (DEST / '03_Para_Devolver').mkdir()
    references = DEST / '04_Referencias'
    references.mkdir()
    for name in ['IPS.Tutorial.pdf', 'ISACT.Programmers.Reference.pdf']:
        shutil.copyfile(ROOT / 'work/tools/isact-source' / name, references / name)
    manifest = {'purpose': 'Personal local manual ISACT authoring; not a Mod Manager installer',
                'jobs': jobs, 'runtime': runtime,
                'compileOptions': ['-cOGGVORBIS', '-q1', '-v'],
                'scope': 'Six prepared switch-case references for two weapon models, not the full roster',
                'limits': 'Live source RTPC/random/switch semantics and LE1 playback remain unverified.'}
    write(DEST / 'MANIFESTO.json', json.dumps(manifest, indent=2, ensure_ascii=False))
    write(DEST / 'VERIFICAR_E_PREPARAR_RETORNO.cmd', r'''@echo off
setlocal
call "%~dp002_Ferramentas\EXECUTAR_PYTHON.cmd" verificar
echo.
pause
''', True)
    write(DEST / 'ABRIR_ISACT.cmd', r'''@echo off
if exist "%ProgramFiles(x86)%\ISACT\ips.exe" (
  start "" "%ProgramFiles(x86)%\ISACT\ips.exe"
) else (
  echo ISACT nao localizado no caminho padrao. Abra pelo menu Iniciar.
  pause
)
''', True)
    write(DEST / 'LEIA_PRIMEIRO.txt', r'''CONVERSAO MANUAL ISACT - LE1 Weapon Audio Restoration

1. Abra COMECE_AQUI.html. O tutorial funciona offline.
2. Faca primeiro 01_Converter\01_Avenger e 02_Mattock.
3. Cada tarefa tem seu WAV, pastas vazias de projeto/compilacao e COMPILAR.cmd.
4. Depois use VERIFICAR_E_PREPARAR_RETORNO.cmd e avise o assistente.

Existem seis tarefas para dois modelos de arma: dois casos padrao e quatro alternativas.
Os WAVs sao disparos ja combinados em camadas, nao amostras individuais para juntar.
As alternativas nao foram identificadas como interior/exterior; mantenha os nomes fornecidos.

Crie os bancos manualmente no ISACT. Os scripts apenas compilam o projeto que voce salvou
e organizam uma entrega local. Eles nao alteram o jogo, saves ou instalacoes.
As checagens automaticas sao basicas; o assistente ainda verificara ligacoes e playback.

Este kit e material de trabalho local, nao um mod para importar no ME3Tweaks.
Use pastas novas para os projetos. O projeto parcial antigo da Avenger foi preservado fora do kit.
''')
    cards = []
    for j in jobs:
        f = j['folder']
        links = [('WAV para importar', j['audio']),
                 ('Salvar ISB em', f + '/02_Projeto/' + j['bank'] + '.isb'),
                 ('Salvar ICB em', f + '/02_Projeto/' + j['bank'] + '.icb'),
                 ('Salvar SAC em', f + '/02_Projeto/' + j['bank'] + '.sac')]
        rows = ''.join(f'<div class="path"><strong>{label}</strong><code data-path="{html.escape(path)}">{html.escape(path)}</code><button data-copy-path="{html.escape(path)}">Copiar caminho</button></div>' for label, path in links)
        cards.append(f'''<article class="job"><h3>{html.escape(Path(f).name)}</h3>
<span class="tag">{'Faça primeiro' if j['requiredFirstTest'] else 'Alternativa opcional'}</span>
<p>48 kHz · PCM16 · estéreo · {j['durationSeconds']:.3f} s · caso {j['switchValue']}</p>
<div class="path"><strong>Nome exato do evento</strong><code>{j['event']}</code><button data-copy="{j['event']}">Copiar nome</button></div>{rows}</article>''')
    document = r'''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conversão manual ISACT — Avenger e Mattock</title><style>
:root{font-family:Segoe UI,Arial,sans-serif;color:#172337;background:#eef2f7;line-height:1.65}body{margin:0}main{max-width:1020px;margin:auto;padding:36px 24px 70px}header,section{background:white;border:1px solid #dce3ed;border-radius:14px;padding:26px 30px;margin:0 0 20px}h1{font-size:32px;line-height:1.2;margin:0 0 18px}h2{font-size:23px;margin:0 0 14px;color:#123e69}h3{margin:0 0 10px}p{margin:10px 0}li{margin:9px 0}nav{display:flex;flex-wrap:wrap;gap:8px 20px}a{color:#135eac}code,kbd{font-family:Consolas,monospace;background:#edf2f8;border-radius:4px;padding:2px 5px;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse}td,th{text-align:left;border-bottom:1px solid #dde4ee;padding:10px}button{border:1px solid #b7c9db;border-radius:5px;background:#f0f6fc;color:#154775;padding:6px 9px;cursor:pointer}.note{border-left:4px solid #2485ba;padding:9px 16px;background:#eff7fc}.check{background:#eef8f2;border-left:4px solid #32885a;padding:12px 16px}.job{border:1px solid #dce3ed;border-radius:10px;margin:18px 0;padding:20px}.tag{background:#e4effc;color:#154775;font-size:13px;border-radius:20px;padding:3px 10px}.path{display:grid;grid-template-columns:155px 1fr auto;gap:10px;align-items:start;margin:13px 0}.path code{display:block;font-size:12px}footer{font-size:13px;color:#4c5c71}#copy-state{position:fixed;bottom:16px;right:16px;background:#173c61;color:white;padding:10px 16px;border-radius:8px;display:none}@media(max-width:720px){main{padding:16px 12px}header,section{padding:20px}.path{grid-template-columns:1fr}.path button{justify-self:start}h1{font-size:27px}}@media print{body{background:white}main{max-width:none;padding:0}header,section{border:0;padding:10px 0;break-inside:avoid}button,nav,#copy-state{display:none}.job{break-inside:avoid}.path{grid-template-columns:130px 1fr}.path code{font-size:9px}}
</style><main><header><h1>Conversão manual ISACT</h1><p>Seis tarefas organizadas para os disparos da <b>Avenger</b> e da <b>Mattock</b> — usada pela Crossfire no AWM Full.</p><p>Você cria os bancos no editor. Os atalhos compilam e organizam os arquivos para eu verificar e integrar ao mod.</p><nav><a href="#ordem">1. Ordem</a><a href="#tutorial">2. Tutorial</a><a href="#tarefas">3. Nomes e caminhos</a><a href="#compilar">4. Compilar</a><a href="#retorno">5. Devolver</a><a href="#problemas">Problemas comuns</a></nav></header>
<section id="ordem"><h2>1. O que fazer primeiro</h2><p>Comece pelas pastas <b>01_Avenger</b> e <b>02_Mattock</b>, dentro de <code>01_Converter</code>. Esses dois bancos bastam para a primeira prova de áudio. As tarefas 03 a 06 são alternativas opcionais, já preparadas com nomes diferentes.</p><p>Os seis WAVs já contêm camadas e caudas do disparo. Importe <b>um WAV por tarefa</b>. Não precisa juntar as 19 amostras originais.</p><div class="note">Os números de caso são identificadores do banco original. O significado interior/exterior ainda não foi confirmado. Mantenha os nomes fornecidos.</div><p>O kit é uma pasta de trabalho local. A conversão não instala nada no jogo. O projeto parcial antigo da Avenger ficou preservado fora desta pasta; use os projetos novos abaixo.</p></section>
<section id="tutorial"><h2>2. Tutorial — repita para cada tarefa</h2><p>Use a ficha da tarefa, na seção 3, para copiar todos os caminhos e o nome do evento.</p><ol>
<li><b>Abra o ISACT.</b> Use <code>ABRIR_ISACT.cmd</code> ou o atalho instalado. Se aparecer <i>Select Audio Device</i>, selecione <b>Generic Software</b> e confirme em <b>OK</b>. Para começar outra tarefa, salve a atual e feche/reabra o editor; isso evita misturar os bancos dos projetos.</li>
<li><b>Crie o banco de amostras.</b> Abra a aba <b>Sample Banks</b>. Clique com o botão direito no título <b>SampleBanks</b> da árvore e escolha <b>New Bank...</b>. Na janela de salvar, cole o caminho <b>Salvar ISB em</b> da ficha. O arquivo precisa terminar em <code>.isb</code>.</li>
<li><b>Importe o WAV.</b> Na janela <i>Sample Bank Editor</i>, clique com o botão direito na linha vazia de índice <b>0</b> e escolha <b>Load...</b>. Selecione o caminho <b>WAV para importar</b>. No aviso estéreo, escolha <b>Open it as a stereo audio clip.</b> A lista deve mostrar uma amostra, <b>48000</b>, <b>16</b>, <b>Stereo</b> e <b>PCM</b>.</li>
<li><b>Confira o banco em memória.</b> Na árvore, botão direito no banco → <b>Properties...</b>. Mantenha <b>Streaming Sample Bank</b> desmarcado. Preserve os índices escolhidos pelo ISACT e o perfil <b>-Default-</b>; não é necessário criar uma plataforma personalizada.</li>
<li><b>Crie o banco de conteúdo.</b> Abra <b>Content Banks</b>. Botão direito no título <b>Content Banks</b> → <b>New Bank...</b>. Salve usando <b>Salvar ICB em</b>. O nome base deve ser o mesmo do ISB, com extensão <code>.icb</code>.</li>
<li><b>Crie o evento.</b> Botão direito no banco de conteúdo recém-criado → <b>New...</b>. Selecione <b>Sound Event</b> e confirme. Em <b>Title</b>, cole o <b>Nome exato do evento</b> da ficha. Mantenha <b>Gain (mB) = 0</b> e confirme. A janela <i>Sound Event Editor</i> abre vazia: isso ainda não toca áudio.</li>
<li><b>Vincule a amostra ao evento.</b> Volte à aba <b>Sample Banks</b> e expanda o banco, se necessário. Arraste o nome da amostra da árvore para a área vazia do <b>Sound Event Editor</b>. Deve aparecer uma faixa. Se as janelas se sobrepõem, mova a janela do evento pela barra de título para deixar a árvore e a área de destino visíveis.</li>
<li><b>Garanta um disparo a cada acionamento.</b> No evento, use <b>Use Chance</b> e <b>Equalize Chance</b>. Com uma faixa, confira <b>Total Tracks = 1</b> e <b>Total Chance = 100%</b>. Mantenha <b>Silent Tracks = 0</b>, <b>Alternate silence and sound</b> desligado e <b>Prevent Repeat</b> desligado. A chance padrão de uma faixa pode ser 50%; não deixe o total abaixo de 100%.</li>
<li><b>Confira a faixa.</b> Use volume mínimo/máximo de <b>100%</b>, pitch mínimo/máximo de <b>100%</b> e reprodução <b>sem loop</b>. Não normalize, aumente o ganho, corte as caudas ou converta para mono. A opção <i>Re-select track on loop</i> não liga loop por si só; o que deve ficar desligado é a repetição da faixa/amostra.</li>
<li><b>Ouça uma vez no editor.</b> Com a janela do evento ativa, use <b>Play</b> no transporte. Um acionamento deve tocar o disparo e terminar sozinho após a cauda. O volume será conferido no jogo depois. Se ficar mudo ou repetir sem parar, revise a ligação, a chance e o loop antes de compilar.</li>
<li><b>Salve o projeto.</b> Use <b>Ctrl+S</b>. Na primeira vez, salve como o caminho <b>Salvar SAC em</b>. Esse é o projeto <code>.sac</code>; mantenha-o na mesma pasta <code>02_Projeto</code> dos dois bancos. Salve novamente depois de qualquer ajuste.</li>
</ol><div class="check"><b>Antes de compilar:</b> <code>02_Projeto</code> deve conter os três arquivos com o mesmo nome base: <code>.sac</code>, <code>.icb</code> e <code>.isb</code>. O evento tem uma faixa vinculada, chance total 100%, ganho zero e sem loop.</div></section>
<section id="tarefas"><h2>3. Nomes e caminhos de cada tarefa</h2><p>Os botões copiam caminhos completos da localização atual deste tutorial. Se preferir, cada pasta também contém <code>LEIA_ESTA_TAREFA.txt</code> e <code>CAMINHOS_PARA_COPIAR.txt</code>.</p>__CARDS__</section>
<section id="compilar"><h2>4. Compilar sem digitar comandos</h2><ol><li>Salve no ISACT e abra a pasta da tarefa no Explorador de Arquivos.</li><li>Dê dois cliques em <code>COMPILAR.cmd</code>. O atalho confere os arquivos de entrada e executa o BankBuilder.</li><li>Confira no console <code>Quality 1.000</code> e <code>0 Errors and 0 Warnings</code>. Quando aparecer <code>Press a key to quit</code>, pressione Enter.</li><li>Leia o resultado do atalho. A saída fica numa subpasta nova, com data e hora, dentro de <code>03_Compilado</code>. Tentativas anteriores são preservadas. O arquivo <code>ULTIMA_COMPILACAO.json</code> aponta para a última tentativa.</li></ol><p>O atalho usa Ogg Vorbis, qualidade máxima <code>-q1</code> e o perfil padrão do projeto. O teste desta instalação interpretou <code>-q0.8</code> como qualidade zero; por isso o atalho usa o valor inteiro confirmado. As DLLs necessárias já estão em <code>02_Ferramentas</code>.</p><p>O programa faz uma pausa própria antes de terminar. Aguarde a mensagem e pressione uma tecla; fechar a janela antes disso pode impedir o registro do resultado.</p><div class="note">As checagens do atalho são básicas: nomes, cabeçalhos, tamanho RIFF e presença do áudio Ogg. Elas não certificam chance, ligações completas ou funcionamento no LE1. Essa análise fica comigo.</div></section>
<section id="retorno"><h2>5. O que me devolver</h2><ol><li>Termine pelo menos as tarefas <b>01_Avenger</b> e <b>02_Mattock</b>. As quatro alternativas podem ser feitas depois, ou agora se você quiser adiantar.</li><li>Na raiz do kit, dê dois cliques em <code>VERIFICAR_E_PREPARAR_RETORNO.cmd</code>.</li><li>O script copia as tarefas com checagens básicas aprovadas para uma nova pasta <code>03_Para_Devolver/Entrega-...</code>. Cada banco terá <b>Compilado</b> com o par ICB/ISB e <b>Projeto</b> com SAC/ICB/ISB editáveis.</li><li>Volte à conversa e diga <b>“conversão concluída”</b>. Eu leio a pasta diretamente. Não precisa enviar arquivos pela internet nem instalar os bancos no jogo.</li></ol><p>Se o verificador indicar <code>ainda_nao_compilado</code> nas alternativas que você deixou para depois, isso é esperado. Se apontar erro num dos dois bancos principais, mantenha os arquivos e me diga a mensagem.</p></section>
<section id="problemas"><h2>Problemas comuns</h2><table><tr><th>Sintoma</th><th>O que conferir</th></tr><tr><td>Evento mudo ou falha em alguns acionamentos</td><td>Faixa arrastada para dentro do evento; Total Tracks 1; Total Chance 100%; Silent Tracks 0; sem silêncio alternado.</td></tr><tr><td>Projeto salvo, mas o atalho reclama do nome</td><td>Use os caminhos da ficha. O nome do evento também precisa corresponder exatamente, inclusive o prefixo <code>c_</code>.</td></tr><tr><td>Sample Bank parece vazio</td><td>Importe o WAV pela linha 0 → Load. Ao retornar, confira Sample Count 001.</td></tr><tr><td>O compilador parece parado no final</td><td>Leia a mensagem Press a key to quit e pressione Enter.</td></tr><tr><td>Erro de DLL</td><td>Mantenha a pasta 02_Ferramentas completa e me informe o erro. O kit não precisa de outro instalador.</td></tr><tr><td>Bancos compilados não abrem no editor</td><td>Para editar, use os bancos originais de 02_Projeto. A saída compilada foi preparada para o runtime.</td></tr><tr><td>Travamento ou erro diferente</td><td>Preserve a tarefa e avise nesta conversa. Os arquivos do jogo não precisam ser alterados para esta conversão.</td></tr></table></section>
<section><h2>Referências e limites</h2><p>Os manuais originais em inglês estão em <a href="04_Referencias/IPS.Tutorial.pdf">IPS Tutorial</a> e <a href="04_Referencias/ISACT.Programmers.Reference.pdf">Programmer Reference</a>. O tutorial original explica a chance de silêncio na página 31 e o streaming nas páginas 49–50. <a href="https://github.com/ME3Tweaks/LegendaryExplorer/wiki/Editing-LE1-Audio">Guia do Legendary Explorer</a>.</p><p>Este kit cobre seis referências preparadas de dois modelos, ainda sem certificação de equivalência completa ao áudio ao vivo do LE3. O mod Full completo e o restante das armas são etapas posteriores à prova com esses dois modelos.</p></section>
<footer>LE1 Weapon Audio Restoration · preparação local de 07/11/2026 · sem alterações no jogo ou nos saves.</footer></main><div id="copy-state" role="status"></div><script>
function localPath(relative){let value=decodeURIComponent(new URL(relative,location.href).pathname);if(/^\/[A-Za-z]:/.test(value))value=value.slice(1);return value.replaceAll('/','\\');}
document.querySelectorAll('[data-path]').forEach(e=>e.textContent=localPath(e.dataset.path));
async function copyText(value){try{await navigator.clipboard.writeText(value);}catch(e){let box=document.createElement('textarea');box.value=value;document.body.appendChild(box);box.select();document.execCommand('copy');box.remove();}let status=document.getElementById('copy-state');status.textContent='Copiado';status.style.display='block';setTimeout(()=>status.style.display='none',1800);}
document.querySelectorAll('[data-copy-path]').forEach(e=>e.onclick=()=>copyText(localPath(e.dataset.copyPath)));
document.querySelectorAll('[data-copy]').forEach(e=>e.onclick=()=>copyText(e.dataset.copy));
</script></html>'''.replace('__CARDS__', ''.join(cards))
    write(DEST / 'COMECE_AQUI.html', document)
    report = {'kit': str(DEST), 'jobs': len(jobs), 'requiredFirstTest': 2,
              'inputHashesVerified': all(sha(DEST / j['audio']) == j['wavSha256'] for j in jobs),
              'runtimeHashesVerified': all(sha(tools / x['file']) == x['sha256'] for x in runtime),
              'freshProjects': all(not list((DEST / j['folder'] / '02_Projeto').iterdir()) for j in jobs),
              'gameOrSaveFilesWritten': False,
              'bankBuilderSmoke': 'quality-one/war_avenger.isb: Ogg Vorbis, 48000 Hz, stereo, 262306 frames, zero errors/warnings',
              'limits': 'Manual Sound Event authoring and final paired-bank playback not performed by this build.'}
    write(ROOT / 'work/reports/manual-isact-kit-build.json', json.dumps(report, indent=2))
    print('MANUAL_ISACT_KIT_READY:', DEST)
    print('6 verified WAV jobs; 2 priority jobs; runtime DLLs; offline tutorial; return helper.')


if __name__ == '__main__':
    main()
