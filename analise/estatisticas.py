#!/usr/bin/env python3
"""Recalcula as duas tabelas descritivas, sem modificar dados ou séries horárias."""
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def numero(valor, casas=2):
    return f'{valor:,.{casas}f}'.replace(',', '@').replace('.', ',').replace('@', '.')


def gerar():
    origem = ROOT / 'compilacao/analise/final/dados/leituras_normalizadas.csv'
    tabelas = ROOT / 'compilacao/analise/final/tabelas'
    cfg = json.loads((ROOT / 'analise/configuracao.json').read_text())
    df = pd.read_csv(origem)
    df['instante'] = pd.to_datetime(df.timestamp_utc, utc=True, format='mixed')
    pares = df.pivot(index=['sensor_id', 'instante'], columns='campo', values='valor')
    excluir = pares.umidade.eq(0) & pares.temperatura.ge(0) & pares.temperatura.lt(1)
    chaves = pares.index[excluir]
    indice = pd.MultiIndex.from_frame(df[['sensor_id', 'instante']])
    removidos = df[indice.isin(chaves)]
    validos = df[~indice.isin(chaves)]
    assert len(chaves) == 7 and len(removidos) == 14, 'Revisar critério: janela ou ocorrências mudaram.'
    linhas = []
    for sid, perfil in cfg['sensores'].items():
        for campo in ['temperatura', 'umidade']:
            s = validos.loc[validos.sensor_id.eq(sid) & validos.campo.eq(campo), 'valor'].dropna()
            anterior = df.loc[df.sensor_id.eq(sid) & df.campo.eq(campo), 'valor'].dropna()
            linhas.append(dict(sensor_id=sid, rotulo=perfil['rotulo'], campo=campo,
                               n_original=len(anterior), n=len(s), excluidos=len(anterior)-len(s),
                               minimo=s.min(), media=s.mean(), mediana=s.median(),
                               maximo=s.max(), desvio=s.std(ddof=1)))
    estatisticas = pd.DataFrame(linhas)
    estatisticas.to_csv(tabelas / 'estatisticas_descritivas_filtradas.csv', index=False)
    for campo in ['temperatura', 'umidade']:
        arquivo = tabelas / f'estatisticas_{campo}.tex'
        texto = (ROOT / 'documentacao/tabelas' / arquivo.name).read_text().replace('nos pontos armazenados.', 'após triagem.')
        for item in estatisticas[estatisticas.campo.eq(campo)].itertuples():
            nova = item.rotulo + ' & ' + ' & '.join([
                numero(item.n, 0), numero(item.minimo), numero(item.media),
                numero(item.mediana), numero(item.maximo), numero(item.desvio)]) + r' \\'
            texto = '\n'.join(nova if linha.startswith(item.rotulo + ' & ') else linha
                              for linha in texto.split('\n'))
        arquivo.write_text(texto)
    auditoria = {
        'criterio': 'Excluir somente pares com UR = 0 e 0 <= temperatura < 1 °C.',
        'escopo': 'Duas tabelas descritivas de temperatura e umidade; N, mínimo, média, mediana, máximo e desvio amostral recalculados.',
        'pares_excluidos': len(chaves), 'valores_excluidos': len(removidos),
        'causa': 'Não determinada pelos dados; inicialização é uma hipótese não confirmada.',
        'dados_originais': 'Preservados integralmente.',
        'series_horarias_e_cobertura': 'Mantidas sobre o conjunto recebido; não recalculadas por esta rotina.',
        'sha256_csv_normalizado': hashlib.sha256(origem.read_bytes()).hexdigest(),
    }
    (tabelas / 'triagem_estatisticas.json').write_text(json.dumps(auditoria, ensure_ascii=False, indent=2)+'\n')
    print(estatisticas[['rotulo', 'campo', 'n', 'minimo', 'media', 'desvio']].to_string(index=False))


if __name__ == '__main__':
    gerar()
