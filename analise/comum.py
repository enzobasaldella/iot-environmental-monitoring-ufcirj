"""Leitura dos dados e estilo das figuras do relatório."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
INK='#00407A'
TEAL='#0085A1'
FIELDS={'temperatura':('Temperatura','°C'),'umidade':('Umidade relativa','%')}

def fontes():
    root=Path('/usr/share/texmf/fonts/opentype/public/lm')
    for file,weight in [('lmroman10-regular.otf','normal'),('lmroman10-bold.otf','bold')]:
        if (root/file).exists():
            font_manager.fontManager.ttflist.insert(0,font_manager.FontEntry(
                fname=str(root/file),name='Relatorio Series',weight=weight))
    plt.rcParams.update({'font.family':'serif','font.serif':['Relatorio Series','DejaVu Serif'],
        'font.size':10,'text.color':INK,'axes.labelcolor':INK,'axes.edgecolor':'#91AAB9',
        'xtick.color':INK,'ytick.color':INK,'axes.spines.top':False,'axes.spines.right':False,
        'axes.titleweight':'bold','axes.titlesize':11,'pdf.fonttype':3,'svg.fonttype':'path',
        'grid.color':'#DDE5EA','grid.linewidth':.5,'savefig.facecolor':'white'})

def carregar(path):
    rows=[];header=None
    with path.open(newline='') as f:
        for row in csv.reader(f):
            if not row or not any(row) or row[0].startswith('#'):continue
            if '_time' in row and '_value' in row:header=row;continue
            if row[0]=='error' or 'error' in row[:2]:raise ValueError('Erro no CSV do InfluxDB: '+','.join(row))
            if header is None:raise ValueError('CSV sem cabeçalho de dados reconhecível.')
            value=dict(zip(header,row))
            rows.append({'timestamp_utc':value['_time'],'sensor_id':value['sensor_id'],
                         'campo':value['_field'],'valor':value['_value'],
                         'measurement':value.get('_measurement','leituras')})
    if not rows:raise ValueError('A captura não contém leituras.')
    df=pd.DataFrame(rows)
    df['instante']=pd.to_datetime(df['timestamp_utc'],format='ISO8601',utc=True)
    df['valor']=pd.to_numeric(df['valor'],errors='raise')
    if df.duplicated(['sensor_id','campo','instante']).any():
        raise ValueError('Há chaves repetidas (sensor/campo/tempo); conferir antes de agregar.')
    return df.sort_values(['sensor_id','campo','instante'])

def perfil(sensor,cfg):
    return cfg['sensores'].get(sensor,{'rotulo':sensor,'cor':TEAL})

def nome(sensor,cfg):
    p=perfil(sensor,cfg)
    return p['rotulo']
