"""Local console helper for the user's manual ISACT kit; standard library only."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import shutil
import struct
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def contained(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Caminho fora do kit: ' + relative)
    return path


def pair_check(folder, job, compressed):
    errors, files = [], []
    for extension, kind in [('icb', b'icbf'), ('isb', b'isbf')]:
        path = folder / f"{job['bank']}.{extension}"
        if not path.is_file():
            errors.append('Falta ' + path.name)
            continue
        raw = path.read_bytes()
        if len(raw) < 12 or raw[:4] != b'RIFF' or raw[8:12] != kind:
            errors.append(path.name + ': cabecalho ISACT inesperado')
            continue
        if struct.unpack_from('<I', raw, 4)[0] + 8 != len(raw):
            errors.append(path.name + ': tamanho RIFF inconsistente')
        if extension == 'icb' and job['event'].encode('utf-16le') not in raw:
            errors.append(path.name + ': nome do evento esperado nao encontrado')
        if extension == 'isb' and compressed and b'OggS' not in raw:
            errors.append(path.name + ': audio Ogg Vorbis nao encontrado')
        files.append({'file': path.name, 'bytes': len(raw), 'sha256': sha(path)})
    return errors, files


def input_check(root, job):
    source = contained(root, job['audio'])
    return source.is_file() and sha(source) == job['wavSha256']


def compile_job(root, manifest, job_id):
    job = next(j for j in manifest['jobs'] if j['id'] == job_id)
    if not input_check(root, job):
        raise ValueError('O WAV de entrada mudou ou esta ausente. Nao compile; avise o assistente.')
    folder = contained(root, job['folder'])
    project = folder / '02_Projeto'
    errors, _ = pair_check(project, job, False)
    if not (project / (job['bank'] + '.sac')).is_file():
        errors.append('Falta o projeto ' + job['bank'] + '.sac')
    if errors:
        raise ValueError('\n'.join(errors) + '\nConclua e salve os bancos no ISACT primeiro.')
    runtime = root / '02_Ferramentas'
    for item in manifest['runtime']:
        if sha(runtime / item['file']) != item['sha256']:
            raise ValueError('Arquivo da ferramenta mudou: ' + item['file'])
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    output = folder / '03_Compilado' / stamp
    output.mkdir(parents=True, exist_ok=False)
    arguments = [str(runtime / 'BankBuilder.exe'), '-i' + str(project),
                 '-o' + str(output), '-f' + job['bank'] + '.*',
                 '-cOGGVORBIS', '-q1', '-v']
    before = {p.name: sha(p) for p in project.iterdir() if p.is_file()}
    print('\nCompilando:', job['bank'], flush=True)
    print('Qualidade esperada: 1.000. Ao fim, pressione uma tecla quando o BankBuilder pedir.', flush=True)
    result = subprocess.run(arguments, cwd=runtime, check=False)
    errors, files = pair_check(output, job, True)
    after = {p.name: sha(p) for p in project.iterdir() if p.is_file()}
    if before != after:
        errors.append('Os arquivos de autoria mudaram durante a compilacao')
    if result.returncode:
        errors.append('BankBuilder retornou codigo ' + str(result.returncode))
    report = {'job': job_id, 'output': str(output.relative_to(root)),
              'arguments': arguments[1:], 'returnCode': result.returncode,
              'basicChecksPassed': not errors, 'errors': errors, 'files': files,
              'sourceHashesUnchanged': before == after,
              'limits': 'Verificacao basica; ligacoes, chance, loop e playback ainda serao analisados.'}
    (output / 'RELATORIO.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (folder / 'ULTIMA_COMPILACAO.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if errors:
        raise ValueError('\n'.join(errors))
    print('\nArquivos compilados encontrados. Execute VERIFICAR_E_PREPARAR_RETORNO.cmd na raiz do kit.')
    print('Saida:', output)


def verify(root, manifest):
    summaries, ready = [], []
    for job in manifest['jobs']:
        folder = contained(root, job['folder'])
        record = folder / 'ULTIMA_COMPILACAO.json'
        errors = []
        if not input_check(root, job):
            errors.append('WAV ausente ou alterado')
        if record.is_file():
            output_record = json.loads(record.read_text(encoding='utf-8'))
            output = contained(root, output_record['output'])
            pair_errors, files = pair_check(output, job, True)
            errors += pair_errors
            if not output_record['basicChecksPassed']:
                errors.append('A ultima compilacao registrou erro')
            if not errors:
                ready.append((job, folder, output, files))
            state = 'basico_ok' if not errors else 'revisar'
        else:
            state = 'ainda_nao_compilado'
        summaries.append({'id': job['id'], 'requiredFirstTest': job['requiredFirstTest'],
                          'state': state, 'errors': errors})
        print(job['bank'] + ': ' + state + (' / ' + '; '.join(errors) if errors else ''))
    delivery = None
    if ready:
        stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        delivery = root / '03_Para_Devolver' / ('Entrega-' + stamp)
        delivery.mkdir(parents=True, exist_ok=False)
        for job, folder, output, _ in ready:
            target = delivery / job['bank']
            for source_dir, label, suffixes in [(output, 'Compilado', ('.icb', '.isb', '.json')),
                                               (folder / '02_Projeto', 'Projeto', ('.icb', '.isb', '.sac'))]:
                dest = target / label
                dest.mkdir(parents=True, exist_ok=True)
                for path in source_dir.iterdir():
                    if path.is_file() and path.suffix.lower() in suffixes:
                        shutil.copyfile(path, dest / path.name)
    report = {'jobs': summaries, 'delivery': str(delivery) if delivery else None,
              'requiredPairReadyForReview': all(s['state'] == 'basico_ok' for s in summaries if s['requiredFirstTest']),
              'limits': 'Isto nao valida ligacoes completas, chance, loops, volume ou reproducao no LE1.'}
    (root / 'RESULTADO_VERIFICACAO.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if delivery:
        (delivery / 'ENTREGA.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print('\nPasta preparada para o assistente analisar:', delivery)
    else:
        print('\nAinda nao ha bancos compilados completos para separar.')
    print('Nao envie os arquivos pela internet: basta avisar o assistente nesta conversa.')


def main():
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / 'MANIFESTO.json').read_text(encoding='utf-8'))
    if sys.argv[1] == 'compilar':
        compile_job(root, manifest, sys.argv[2])
    elif sys.argv[1] == 'verificar':
        verify(root, manifest)
    else:
        raise ValueError('Acao desconhecida')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('\nPAROU: ' + str(error))
        print('Nao apague os arquivos; avise o assistente com a mensagem acima.')
        sys.exit(1)
