import json, struct, numpy as np
def load(path):
    b=open(path,'rb').read()
    jl=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+jl]); bo=20+jl+8; bin_=b[bo:]
    def acc(i):
        a=j['accessors'][i]; bv=j['bufferViews'][a['bufferView']]
        off=bv.get('byteOffset',0)+a.get('byteOffset',0)
        n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        dt={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]
        return np.frombuffer(bin_,dt,a['count']*n,off).reshape(a['count'],n) if n>1 else np.frombuffer(bin_,dt,a['count'],off)
    out={}
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        m=j['meshes'][nd['mesh']]; p=m['primitives'][0]
        P=acc(p['attributes']['POSITION']).astype(float).copy()
        if 'scale' in nd: P*=np.array(nd['scale'])
        if 'translation' in nd: P+=np.array(nd['translation'])
        if 'rotation' in nd or 'matrix' in nd: print('ROT',nd['name'])
        out[nd['name']]=dict(P=P,I=acc(p['indices']).reshape(-1,3).astype(int),UV=acc(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else None, N=acc(p['attributes']['NORMAL']) if 'NORMAL' in p['attributes'] else None)
    return out,j
if __name__=='__main__':
    o,j=load('/mnt/user-data/uploads/rrc_revamp_kit/stages/elcondor/elcondor_t6.glb')
    print(len(o)); import re,collections
    c=collections.Counter(re.match(r'[A-Za-z]+\d+(_b)?',k).group(0) if re.match(r'[A-Za-z]+\d+',k) else k for k in o); print(c)
    meta=json.load(open('/mnt/user-data/uploads/rrc_revamp_kit/stages/elcondor/meta_t6.json'))
    k='Ground5_0_m1'; print(o[k]['P'].mean(0), (o[k]['P'].min(0)+o[k]['P'].max(0))/2, meta['meshes'][k])
    print([n for n in o if not re.match(r'(Road|RoadPlain|Ground|Steep|Fill|Far)',n)])
