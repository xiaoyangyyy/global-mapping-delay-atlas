from panel import *
import pandas as pd
cols=['grids','wp1_valid_grids','wp2_valid_grids','both_valid_grids','wp1_people','wp2_people','both_wp1_people','both_wp2_people']
tot=np.zeros((256,len(cols)),dtype='f8');count=0
for k in base:
 p=out/'overlap_2015'/f'k{k:03}.parquet'
 d,_=path(2015,k)
 u=pq.ParquetFile(p,page_checksum_verification=True)
 v=pq.ParquetFile(d,page_checksum_verification=True)
 assert u.metadata.num_rows==v.metadata.num_rows
 one=u.iter_batches(batch_size=300000,columns=['grid_id','wp1_grid','wp2_grid'],use_threads=False)
 two=v.iter_batches(batch_size=300000,columns=['grid_id','country_id','population_grid'],use_threads=False)
 for a,b in zip(one,two,strict=True):
  assert a['grid_id'].equals(b['grid_id'])
  assert a['wp2_grid'].equals(b['population_grid'])
  ids=b['country_id'].fill_null(0).to_numpy(zero_copy_only=False)
  x=a['wp1_grid'].to_numpy(zero_copy_only=False);y=a['wp2_grid'].to_numpy(zero_copy_only=False)
  f1=np.isfinite(x);f2=np.isfinite(y);fb=f1&f2
  values=[None,f1,f2,fb,np.nan_to_num(x),np.nan_to_num(y),np.where(fb,x,0),np.where(fb,y,0)]
  for i,t in enumerate(values):tot[:,i]+=np.bincount(ids,weights=t,minlength=len(tot))
 count+=1
 if count%20==0:print(time.ctime(),count)
assert tot[:,0].sum()==276011317
expected=json.loads((out/'reports/checked_2015.json').read_text())['population_grid_sum']
assert abs(tot[:,5].sum()-expected)<.01
df=pd.DataFrame(tot,columns=cols)
df.index.name='country_id'
df=df[df.grids>0].reset_index()
labels=pd.read_csv(out/'boundaries/country.csv',keep_default_na=False)[['country_id','shapeGroup','shapeName']]
df=df.merge(labels,on='country_id',how='left',validate='1:1')
df.loc[df.country_id==0,'shapeName']='Unmatched'
df.loc[len(df)]=dict(country_id=-1,shapeName='All atlas grids',shapeGroup='',**dict(zip(cols,tot.sum(axis=0))))
df['both_wp2_minus_wp1']=df.both_wp2_people-df.both_wp1_people
df['both_change_pct']=100*df.both_wp2_minus_wp1/df.both_wp1_people.replace(0,np.nan)
df.loc[df.both_valid_grids==0,['both_wp1_people','both_wp2_people','both_wp2_minus_wp1']]=np.nan
df.loc[df.wp1_valid_grids==0,'wp1_people']=np.nan
df.loc[df.wp2_valid_grids==0,'wp2_people']=np.nan
df.to_csv(out/'population_2015_comparison.csv',index=False,encoding='utf-8-sig')
print(df.tail(1).to_string(index=False),flush=True)
