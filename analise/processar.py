#!/usr/bin/env python3
"""Fechamento auditável: séries horárias, cobertura conjunta e figuras de publicação.

Os pontos originais são preservados. Cobertura é presença de T e UR no minuto,
não uma medida elétrica de funcionamento nem taxa de entrega de pacotes.
"""
import hashlib
import itertools
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import dates as mdates
from matplotlib.colors import to_rgb
import numpy as np
import pandas as pd

from comum import ROOT, FIELDS, carregar, fontes, nome, perfil


def salvar(fig, nome_arquivo, destino):
    fig.savefig(destino/(nome_arquivo+'.pdf'),bbox_inches='tight',pad_inches=.07)
    plt.close(fig)


def eixos_tempo(ax,inicio,fim,tz):
    ax.set_xlim(inicio,fim)
    ax.xaxis.set_major_locator(mdates.DayLocator(tz=tz))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m',tz=tz))
    ax.xaxis.set_minor_locator(mdates.HourLocator(byhour=[6,12,18],tz=tz))
    ax.grid(axis='y',alpha=.9);ax.grid(axis='x',alpha=.6)
    ax.tick_params(axis='both',labelsize=10.5)


def gerar(captura):
    cfg=json.loads((ROOT/'analise/configuracao.json').read_text())
    captura=Path(captura).resolve();meta=json.loads((captura/'manifesto.json').read_text())
    if not meta['janela_completa']:
        print('Janela ainda aberta: fechamento horário não executado.');return
    assert hashlib.sha256((captura/'influx_anotado.csv').read_bytes()).hexdigest()==meta['sha256_csv']
    inicio=pd.Timestamp(meta['inicio_utc']);fim=pd.Timestamp(meta['fim_planejado_utc']);tz=ZoneInfo(cfg['fuso'])
    horas=pd.date_range(inicio,fim,freq='1h',inclusive='left')
    minutos=pd.date_range(inicio,fim,freq='1min',inclusive='left')
    assert len(horas)==120 and len(minutos)==7200
    origem=carregar(captura/'influx_anotado.csv')
    assert ((origem.instante>=inicio)&(origem.instante<fim)).all()
    desconhecidos=origem[~origem.sensor_id.isin(cfg['sensores'])]
    df=origem[origem.sensor_id.isin(cfg['sensores'])].copy()
    ids=[sid for sid in cfg['sensores'] if sid in set(df.sensor_id)]
    out=ROOT/'resultados/final';figuras=out/'figuras';tabelas=out/'tabelas';dados=out/'dados'
    for d in [figuras,tabelas,dados]:d.mkdir(parents=True,exist_ok=True)
    origem.drop(columns='instante').to_csv(dados/'leituras_normalizadas.csv',index=False)
    pares=df.pivot(index=['sensor_id','instante'],columns='campo',values='valor').reset_index()
    sinal=(pares.umidade.eq(0)&pares.temperatura.ge(0)&pares.temperatura.lt(1))
    marcados=pares[sinal];incompletos=pares[pares[list(FIELDS)].isna().any(axis=1)]
    desconhecidos.drop(columns='instante').to_csv(tabelas/'registros_sem_identificacao.csv',index=False)
    for frame,arquivo in [(marcados,'pares_sinalizados'),(incompletos,'pares_incompletos')]:
        frame=frame.copy();frame['timestamp_local']=frame.instante.dt.tz_convert(tz).map(lambda t:t.isoformat())
        frame.rename(columns={'instante':'timestamp_utc'}).to_csv(tabelas/(arquivo+'.csv'),index=False)
    ocupacao={};conjunta={};horario={};resumos=[];extremos=[];horarias=[];janelas=[];sensibilidade=[]
    for sid in ids:
        p=pares[pares.sensor_id.eq(sid)].set_index('instante')
        ambas=p[list(FIELDS)].notna().all(axis=1)
        conjunta[sid]=ambas[ambas].resample('1min').sum().reindex(minutos,fill_value=0).gt(0)
        # A minute may have independent fields at different instants: use complete pairs,
        # so the metric cannot classify those as a joint temperature/humidity reading.
        npares=int(ambas.sum());ninc=int((~ambas).sum());nflag=int((marcados.sensor_id==sid).sum())
        bitmap=conjunta[sid].to_numpy()
        starts=np.r_[0,np.flatnonzero(bitmap[1:]!=bitmap[:-1])+1]
        ends=np.r_[starts[1:],len(bitmap)]
        vazios=[(int(a),int(b)) for a,b in zip(starts,ends) if not bitmap[a]]
        longo=max(vazios,key=lambda q:q[1]-q[0],default=(0,0))
        resumos.append({'sensor_id':sid,'rotulo':perfil(sid,cfg)['rotulo'],
            'pares_completos':npares,'instantes_incompletos':ninc,'pares_sinalizados':nflag,
            'minutos_com_par':int(bitmap.sum()),'minutos_sem_par':int((~bitmap).sum()),
            'cobertura_conjunta_pct':bitmap.mean()*100,'equivalente_horas_com_par':bitmap.sum()/60,
            'maior_lacuna_minutos_sem_par':longo[1]-longo[0],
            'inicio_maior_lacuna_local':(inicio+pd.Timedelta(minutes=longo[0])).tz_convert(tz).isoformat(),
            'fim_maior_lacuna_local':(inicio+pd.Timedelta(minutes=longo[1])).tz_convert(tz).isoformat()})
        for dia in range(5):
            bloco=conjunta[sid].iloc[dia*1440:(dia+1)*1440]
            janelas.append({'sensor_id':sid,'janela_24h':dia+1,
                'inicio_local':bloco.index[0].tz_convert(tz).isoformat(),
                'fim_local':(bloco.index[-1]+pd.Timedelta(minutes=1)).tz_convert(tz).isoformat(),
                'minutos_com_par':int(bloco.sum()),'cobertura_pct':bloco.mean()*100})
        for campo in FIELDS:
            s=df[(df.sensor_id==sid)&(df.campo==campo)].set_index('instante').valor.sort_index()
            agg=s.resample('1h').agg(['count','mean','min','max','std','median']).reindex(horas)
            agg['q25']=s.resample('1h').quantile(.25).reindex(horas)
            agg['q75']=s.resample('1h').quantile(.75).reindex(horas)
            occ=s.resample('1min').count().reindex(minutos,fill_value=0).gt(0)
            ocupacao[(sid,campo)]=occ
            agg['minutos_com_campo']=occ.resample('1h').sum().reindex(horas,fill_value=0)
            agg['cobertura_campo_pct']=agg.minutos_com_campo/60*100
            agg['minutos_com_par']=conjunta[sid].resample('1h').sum().reindex(horas,fill_value=0)
            agg['cobertura_conjunta_pct']=agg.minutos_com_par/60*100
            agg['count']=agg['count'].fillna(0).astype(int)
            horario[(sid,campo)]=agg
            a=agg.reset_index(names='hora_inicio_utc');a['sensor_id']=sid;a['campo']=campo
            a['hora_inicio_local']=a.hora_inicio_utc.dt.tz_convert(tz).map(lambda t:t.isoformat())
            a['hora_fim_local']=(a.hora_inicio_utc+pd.Timedelta(hours=1)).dt.tz_convert(tz).map(lambda t:t.isoformat())
            horarias.append(a)
            for tipo,valor in [('minimo',s.min()),('maximo',s.max())]:
                iguais=s[s==valor]
                extremos.append({'sensor_id':sid,'campo':campo,'tipo':tipo,'valor':valor,
                    'primeira_ocorrencia_local':iguais.index[0].tz_convert(tz).isoformat(),
                    'ultima_ocorrencia_local':iguais.index[-1].tz_convert(tz).isoformat(),'ocorrencias':len(iguais)})
            flag_times=marcados[marcados.sensor_id==sid].instante
            revisada=s[~s.index.isin(flag_times)]
            sensibilidade.append({'sensor_id':sid,'campo':campo,'n_original':len(s),'n_sem_pares_sinalizados':len(revisada),
                'minimo_original':s.min(),'minimo_sem_pares_sinalizados':revisada.min(),
                'maximo_original':s.max(),'maximo_sem_pares_sinalizados':revisada.max(),
                'media_original':s.mean(),'media_sem_pares_sinalizados':revisada.mean()})
    cobertura=pd.DataFrame(resumos).set_index('sensor_id',drop=False)
    cobertura.to_csv(tabelas/'cobertura_conjunta.csv',index=False)
    pd.DataFrame(janelas).to_csv(tabelas/'cobertura_janelas_24h.csv',index=False)
    pd.DataFrame(extremos).to_csv(tabelas/'extremos_e_instantes.csv',index=False)
    pd.DataFrame(sensibilidade).to_csv(tabelas/'analise_sensibilidade.csv',index=False)
    pd.concat(horarias,ignore_index=True).to_csv(dados/'series_horarias.csv',index=False)
    comuns=pd.concat(conjunta,axis=1).all(axis=1)
    cobertura_comum=int(comuns.sum())
    comparacoes=[]
    for sid1,sid2 in itertools.combinations(ids,2):
        for campo in FIELDS:
            a=horario[(sid1,campo)];b=horario[(sid2,campo)]
            valido=a.cobertura_campo_pct.ge(75)&b.cobertura_campo_pct.ge(75)
            delta=a.loc[valido,'mean']-b.loc[valido,'mean']
            comparacoes.append({'sensor_a':sid1,'sensor_b':sid2,'campo':campo,
                'criterio':'Pelo menos 45 minutos com o campo em cada hora para ambos os sensores',
                'n_horas_comuns':len(delta),'diferenca_media_a_menos_b':delta.mean(),
                'mediana_diferenca_a_menos_b':delta.median(),'media_diferenca_absoluta':delta.abs().mean()})
    pd.DataFrame(comparacoes).to_csv(tabelas/'comparacao_horas_comuns.csv',index=False)
    fontes()
    plt.rcParams.update({'font.size':11,'axes.labelsize':11,'xtick.labelsize':10.5,
                         'ytick.labelsize':10.5,'legend.fontsize':10.5})
    x=horas+pd.Timedelta(minutes=30)
    colors=[perfil(s,cfg)['cor'] for s in ids]
    # Shared-hour curves and individual hourly means. Empty hours are NaN gaps.
    for sid_unico in [None,*ids]:
        fig,axes=plt.subplots(2,1,figsize=(6.3,4.35),sharex=True,layout='constrained')
        selecionados=ids if sid_unico is None else [sid_unico]
        for ax,campo in zip(axes,FIELDS):
            for sid in selecionados:
                a=horario[(sid,campo)];cor=perfil(sid,cfg)['cor']
                if sid_unico:
                    ax.fill_between(x,a.q25,a.q75,color=cor,alpha=.16,linewidth=0)
                ax.plot(x,a['mean'],color=cor,lw=1.25,marker='o',markersize=2.3,label=nome(sid,cfg))
                parcial=a.cobertura_campo_pct.between(0,75,inclusive='left')&a['count'].gt(0)
                ax.scatter(x[parcial],a.loc[parcial,'mean'],s=19,facecolors='white',edgecolors=cor,linewidths=.9,zorder=5)
            eixos_tempo(ax,inicio,fim,tz);ax.set_ylabel(FIELDS[campo][0]+' ('+FIELDS[campo][1]+')')
            if campo=='umidade' and sid_unico is None:ax.set_ylim(0,100)
        if sid_unico is None:
            axes[0].legend(loc='lower center',bbox_to_anchor=(.5,1.01),ncols=4,frameon=False,fontsize=11,
                           columnspacing=1.1,handlelength=1.4,handletextpad=.5)
            arquivo='comparacao_horaria'
        else:
            arquivo='horario_'+perfil(sid_unico,cfg)['rotulo']
        axes[-1].set_xlabel('Data (UTC−3)')
        salvar(fig,arquivo,figuras)
    # Coverage heatmap: a row uses the exact colour assigned to that sensor.
    fig,ax=plt.subplots(figsize=(6.3,1.75),layout='constrained')
    rgba=np.ones((len(ids),len(horas),4))
    for i,sid in enumerate(ids):
        fr=conjunta[sid].resample('1h').mean().reindex(horas).to_numpy()
        rgb=np.asarray(to_rgb(perfil(sid,cfg)['cor']))
        rgba[i,:,:3]=1-fr[:,None]*(1-rgb)
    # Narrow bands with white gutters keep the timeline compact and readable.
    for i in range(len(ids)):
        ax.imshow(rgba[i:i+1],aspect='auto',interpolation='nearest',
                  extent=[mdates.date2num(inicio),mdates.date2num(fim),i+.31,i-.31])
    ax.set_ylim(len(ids)-.5,-.5)
    ax.set_yticks(range(len(ids)),[nome(s,cfg) for s in ids]);eixos_tempo(ax,inicio,fim,tz);ax.grid(False)
    ax.set_xlabel('Data (UTC−3)')
    salvar(fig,'cobertura_horaria',figuras)
    resumo={'janela_inicio_local':inicio.tz_convert(tz).isoformat(),'janela_fim_local':fim.tz_convert(tz).isoformat(),
        'horas':len(horas),'dias_completos':5,'n_valores_origem':len(origem),'n_valores_associados':len(df),
        'pares_completos':int(pares[list(FIELDS)].notna().all(axis=1).sum()),'instantes_incompletos':len(incompletos),
        'pares_sinalizados':len(marcados),'valores_sem_identificacao':len(desconhecidos),
        'minutos_simultaneos_quatro_sensores':cobertura_comum,'cobertura_simultanea_pct':cobertura_comum/len(minutos)*100,
        'hash_sha256_csv':meta['sha256_csv'],'resolucao_graficos':'1 hora; médias dos pontos armazenados; vazios sem interpolação',
        'cobertura':'Minutos com ao menos um par completo de temperatura e umidade / 7200. Não mede uptime elétrico nem entrega MQTT.',
        'comparacoes':'Diferenças em horas comuns com >=45 minutos de presença do campo para os dois pontos.',
        'pares_sinalizados_tratamento':'Excluídos das duas tabelas descritivas, com recálculo de N e de todos os indicadores. Preservados nos dados originais, nas séries horárias e na cobertura de recepção.'}
    (out/'resumo_fechamento.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=2)+'\n')
    from estatisticas import gerar as estatisticas
    estatisticas()
    print(json.dumps(resumo,ensure_ascii=False,indent=2))


if __name__=='__main__':
    import gzip
    import tempfile
    import shutil
    with tempfile.TemporaryDirectory() as tmp:
        destino=Path(tmp)
        shutil.copy2(ROOT/'dados/manifesto.json',destino/'manifesto.json')
        with gzip.open(ROOT/'dados/leituras.csv.gz','rb') as src, (destino/'influx_anotado.csv').open('wb') as dst:
            shutil.copyfileobj(src,dst)
        gerar(destino)
