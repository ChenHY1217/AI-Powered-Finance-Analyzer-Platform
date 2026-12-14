"""Aggregate nine benchmark trials. Run: python benchmarks/analyze_results.py --results benchmarks/results --output benchmarks/results/comparison (requires matplotlib)."""
import argparse,csv,json,re,statistics as st,math
from pathlib import Path
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ENVS=['local','vmware','aws']; LABELS=['Local Docker','VMware','AWS EC2']

def read_json(p): return json.loads(p.read_text())
def read_csv(p):
    with p.open(newline='') as f: return list(csv.DictReader(f))
def write_csv(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def resource(p):
    rows=read_csv(p); groups=defaultdict(list)
    # Each docker stats invocation emits five adjacent rows; timestamps can differ by milliseconds.
    assert len(rows)%5==0,p
    for j in range(0,len(rows),5):
        batch=rows[j:j+5]; assert len({r['container'] for r in batch})==5,p
        groups['memory'].append(sum(float(r['memory_mib']) for r in batch))
        groups['cpu'].append(sum(float(r['cpu_percent']) for r in batch))
        for r in batch: groups[r['container']].append(float(r['memory_mib']))
    return groups

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--results',type=Path,default=Path('benchmarks/results'));ap.add_argument('--output',type=Path,default=Path('benchmarks/results/comparison'));a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    trials=[]; audit=[]
    for env in ENVS:
        for n in range(1,4):
            p=a.results/env/f'trial_{n}';s=read_json(p/'summary.json');r=s['results'];i=read_json(p/'inference.json');log=(p/'training.log').read_text();idle=resource(p/'idle_resources.csv');
            assert s['status']=='complete' and r['ingestion']['records']==1000 and i['predictions']==1000,p
            d={'environment':env,'trial':n,'startup_s':r['startup']['seconds'],'ingestion_s':r['ingestion']['duration_ms']/1000,'ingestion_rows_s':r['ingestion']['records_per_second'],'inference_median_ms':i['median_ms'],'inference_p95_ms':i['p95_ms'],'inference_predictions_s':i['predictions_per_second'],'training_internal_s':float(re.search(r'Total elapsed time: ([\d.]+)',log)[1]),'training_wall_s':read_json(p/'training_wall_time.json')['wall_seconds'],'training_accuracy':float(re.search(r'Accuracy: ([\d.]+)',log)[1]),'idle_memory_mib':st.mean(idle['memory']),'idle_cpu_pct':st.mean(idle['cpu']),'idle_samples':len(idle['memory'])}
            for c in ['backend','frontend','postgres','redis','nginx']: d[f'idle_{c}_mib']=st.mean(idle['finance_'+c])
            errors=0
            for k in ['transactions_sequential','transactions_concurrent','forecast']:
                raw=read_csv(p/f'{k}_latencies.csv');v=sorted(float(x['latency_ms']) for x in raw if x['http_status']=='200');err=len(raw)-len(v);errors+=err
                assert len(raw)==r[k]['requests'] and err==r[k]['failed_requests'],p
                assert abs(st.median(v)-r[k]['median_ms'])<.0011 and abs(v[math.ceil(.95*len(v))-1]-r[k]['p95_ms'])<.0011,p
                for m in ['median_ms','p95_ms','requests_per_second','error_rate_percent']: d[k+'_'+m]=r[k][m]
            for k in ['ingestion','transactions_concurrent','transactions_sequential','forecast']:
                g=resource(p/f'{k}_resources.csv');d[k+'_max_sampled_memory_mib']=max(g['memory']);d[k+'_mean_sampled_cpu_pct']=st.mean(g['cpu']);d[k+'_samples']=len(g['memory'])
            audit.append({'environment':env,'trial':n,'git_revision':s['git_revision'],'timestamp':s['timestamp'],'request_errors':errors,'uncategorized':i['uncategorized'],'sampling_errors':sum(len(x.get('sampling_errors',[])) for x in r.values()),'post_trial_oom_flags':(p/'container_restarts.txt').read_text().count('OOMKilled=true'),'post_trial_nonzero_restarts':sum(int(x)>0 for x in re.findall(r'RestartCount=(\d+)',(p/'container_restarts.txt').read_text())),'model_path':i['model_path']})
            trials.append(d)
    write_csv(a.output/'trial_metrics.csv',trials);write_csv(a.output/'validation.csv',audit)
    agg=[]
    for e in ENVS:
        rows=[x for x in trials if x['environment']==e]
        for k in list(rows[0])[2:]:
            v=[x[k] for x in rows];agg.append({'environment':e,'metric':k,'n':len(v),'mean':st.mean(v),'sd':st.stdev(v),'min':min(v),'max':max(v)})
    write_csv(a.output/'aggregate_metrics.csv',agg)
    def get(e,k): return next(x for x in agg if x['environment']==e and x['metric']==k)
    def graph(k,title,unit):
        v=[get(e,k) for e in ENVS];fig,ax=plt.subplots(figsize=(6.5,4)); bars=ax.bar(LABELS,[x['mean'] for x in v],yerr=[x['sd'] for x in v],capsize=5);ax.set(title=title,ylabel=unit);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.set_ylim(bottom=0);fig.tight_layout();fig.savefig(a.output/(k+'.png'),dpi=180);plt.close(fig)
    for k,t,u in [('startup_s','Cached deployment startup','Seconds'),('transactions_sequential_p95_ms','Sequential transaction retrieval: p95 latency','Milliseconds'),('transactions_concurrent_requests_per_second','Concurrent transaction retrieval (5 workers)','Successful requests / second'),('ingestion_rows_s','CSV ingestion throughput','Records / second'),('forecast_median_ms','Forecast median latency','Milliseconds'),('inference_predictions_s','Classifier inference throughput','Predictions / second'),('training_internal_s','Internal model training duration','Seconds'),('training_wall_s','Training container wall time','Seconds'),('idle_memory_mib','Mean idle container memory','MiB')]: graph(k,t,u)
    print('Results:',a.output)
if __name__=='__main__':main()
